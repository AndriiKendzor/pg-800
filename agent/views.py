from __future__ import annotations

import uuid

import psycopg
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db.models import Max, Min
from django.views.decorators.http import require_GET, require_POST

from core.models import Chat
from core.models import DbServer, SqlQuery
from .chat_agent import generate_db_agent_reply


def _split_statements(sql: str) -> list[str]:
    # Simple splitter for now (good enough for basic use).
    return [s.strip() for s in sql.split(";") if s.strip()]


def _need_rows(stmt: str) -> bool:
    s = stmt.lstrip().lower()
    return s.startswith("select") or s.startswith("with")


def _connect(server: DbServer, password: str):
    conninfo = (
        f"host={server.host} port={server.port} dbname={server.dbname} "
        f"user={server.db_user} password={password}"
    )
    return psycopg.connect(conninfo, autocommit=True)


def _wrapped_select(stmt: str) -> str:
    # Works for SELECT/WITH statements.
    return f"SELECT * FROM ({stmt}) AS _q LIMIT %s OFFSET %s"


@login_required(login_url="/login/")
def agent_home(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    if server.embedding_status != "ready":
        return redirect("server_detail", server_name=server.server_name)

    initial = list(
        SqlQuery.objects.filter(server=server).order_by("-created_at", "-id").values("id", "name", "created_at")[:20]
    )
    return render(request, "agent/agent.html", {"server": server, "initial_queries": initial})


@login_required(login_url="/login/")
@require_GET
def queries_list(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    cursor = request.GET.get("cursor")
    qs = SqlQuery.objects.filter(server=server).order_by("-created_at", "-id")
    if cursor:
        qs = qs.filter(id__lt=int(cursor))
    items = list(qs.values("id", "name", "created_at")[:20])
    next_cursor = items[-1]["id"] if items else None
    return JsonResponse({"items": items, "next_cursor": next_cursor})


@login_required(login_url="/login/")
@require_GET
def query_detail(request, server_name: str, query_id: int):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    q = get_object_or_404(SqlQuery, id=query_id, server=server)
    return JsonResponse({"id": q.id, "name": q.name, "sql_script": q.sql_script})


@login_required(login_url="/login/")
@require_POST
def query_delete(request, server_name: str, query_id: int):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    q = get_object_or_404(SqlQuery, id=query_id, server=server)
    q.delete()
    return JsonResponse({"deleted": True, "id": query_id})


@login_required(login_url="/login/")
@require_POST
def save_query(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    name = (request.POST.get("name") or "").strip()
    sql = (request.POST.get("sql_script") or "").strip()
    if not sql:
        return JsonResponse({"error": "sql_script is required"}, status=400)
    q = SqlQuery.objects.create(server=server, name=name, sql_script=sql, created_at=timezone.now())
    return JsonResponse({"id": q.id, "name": q.name, "created_at": q.created_at.isoformat()})


@login_required(login_url="/login/")
@require_POST
def run_sql(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    if server.embedding_status != "ready":
        return JsonResponse({"error": "Embeddings not ready for this server."}, status=400)

    sql = (request.POST.get("sql_script") or "").strip()
    if not sql:
        return JsonResponse({"error": "sql_script is required"}, status=400)

    # Password: accept from request, optionally remember in session
    password = (request.POST.get("db_password") or "").strip()
    remember = (request.POST.get("remember_password") or "") == "1"
    if not password:
        password = request.session.get(f"dbpass:{server.id}", "")
    if not password:
        return JsonResponse({"error": "DB password required."}, status=400)
    if remember and password:
        request.session[f"dbpass:{server.id}"] = password

    statements = _split_statements(sql)
    run_id = str(uuid.uuid4())
    request.session[f"agent_run:{server.id}:{run_id}"] = statements

    results = []
    try:
        with _connect(server, password) as conn:
            with conn.cursor() as cur:
                cur.execute("SET statement_timeout = 15000")

        # Execute per statement to support multi-select results
        with _connect(server, password) as conn:
            with conn.cursor() as cur:
                cur.execute("SET statement_timeout = 15000")
                for stmt in statements:
                    if _need_rows(stmt):
                        wrapped = _wrapped_select(stmt)
                        cur.execute(wrapped, (50, 0))
                        cols = [d.name for d in (cur.description or [])]
                        rows = cur.fetchall()
                        results.append(
                            {
                                "type": "table",
                                "statement": stmt,
                                "columns": cols,
                                "rows": rows,
                                "offset": 0,
                                "has_more": len(rows) == 50,
                            }
                        )
                    else:
                        cur.execute(stmt)
                        results.append({"type": "message", "statement": stmt, "rowcount": cur.rowcount})
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({"run_id": run_id, "results": results})


@login_required(login_url="/login/")
@require_GET
def fetch_more(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    run_id = request.GET.get("run_id") or ""
    idx = int(request.GET.get("idx") or "0")
    offset = int(request.GET.get("offset") or "0")
    limit = int(request.GET.get("limit") or "50")

    password = request.session.get(f"dbpass:{server.id}", "")
    if not password:
        return JsonResponse({"error": "DB password required (run a query with remember enabled)."}, status=400)

    statements = request.session.get(f"agent_run:{server.id}:{run_id}")
    if not statements or idx < 0 or idx >= len(statements):
        return JsonResponse({"error": "Invalid run_id/idx"}, status=400)

    stmt = statements[idx]
    if not _need_rows(stmt):
        return JsonResponse({"error": "Statement has no rows"}, status=400)

    try:
        with _connect(server, password) as conn:
            with conn.cursor() as cur:
                cur.execute("SET statement_timeout = 15000")
                cur.execute(_wrapped_select(stmt), (limit, offset))
                cols = [d.name for d in (cur.description or [])]
                rows = cur.fetchall()
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse(
        {
            "columns": cols,
            "rows": rows,
            "offset": offset,
            "has_more": len(rows) == limit,
        }
    )


@login_required(login_url="/login/")
@require_GET
def chat_sessions(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    # Distinct sessions ordered by last activity
    qs = (
        Chat.objects.filter(user=request.user, server=server)
        .values("session_id")
        .annotate(first_date=Min("date"), last_date=Max("date"))
        .order_by("-last_date")
    )
    items = []
    for r in qs[:200]:
        created = r.get("first_date")
        created_local = timezone.localtime(created) if created else None
        title = created_local.strftime("%Y-%m-%d %H:%M") if created_local else "Chat"
        items.append({"session_id": str(r["session_id"]), "title": title})
    return JsonResponse({"items": items})


@login_required(login_url="/login/")
@require_POST
def chat_new(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    sid = uuid.uuid4()
    # Create an initial empty row so the session has a creation timestamp for the tab title.
    Chat.objects.create(
        server=server,
        user=request.user,
        session_id=sid,
        user_message="",
        bot_message="",
    )
    return JsonResponse({"session_id": str(sid)})


@login_required(login_url="/login/")
@require_GET
def chat_messages(request, server_name: str, session_id):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    msgs = (
        Chat.objects.filter(user=request.user, server=server, session_id=session_id)
        .order_by("date", "id")
        .values("id", "date", "user_message", "bot_message")
    )
    items = [
        {"role": "user", "text": m["user_message"], "date": m["date"].isoformat()}
        for m in msgs
        if m["user_message"]
    ]
    # Interleave bot messages
    out = []
    for m in msgs:
        if m["user_message"]:
            out.append({"role": "user", "text": m["user_message"], "date": m["date"].isoformat()})
        if m["bot_message"]:
            out.append({"role": "assistant", "text": m["bot_message"], "date": m["date"].isoformat()})
    return JsonResponse({"items": out})


@login_required(login_url="/login/")
@require_POST
def chat_send(request, server_name: str, session_id):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    if server.embedding_status != "ready":
        return JsonResponse({"error": "Embeddings not ready for this server."}, status=400)

    text = (request.POST.get("message") or "").strip()
    if not text:
        return JsonResponse({"error": "message is required"}, status=400)

    try:
        reply = generate_db_agent_reply(request.user, server, str(session_id), text)
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    # Store in DB
    bot_text = reply.get("answer", "")
    sql = reply.get("sql", "")
    if sql:
        bot_text = f"{bot_text}\n\nSQL:\n{sql}"

    Chat.objects.create(
        server=server,
        user=request.user,
        session_id=session_id,
        user_message=text,
        bot_message=bot_text,
    )

    return JsonResponse({"answer": reply.get("answer", ""), "sql": reply.get("sql", ""), "did_generate_sql": reply.get("did_generate_sql", False)})


@login_required(login_url="/login/")
@require_POST
def chat_delete(request, server_name: str, session_id):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    deleted, _ = Chat.objects.filter(user=request.user, server=server, session_id=session_id).delete()
    return JsonResponse({"deleted": deleted})
