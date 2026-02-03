from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import DbServerCreateForm
from .models import DbServer, Table
from .background import start_embeddings_job
from .pg_introspect import introspect_tables

def home(request):
    return redirect("servers")


@login_required(login_url="/login/")
def servers(request):
    if request.method == "POST":
        form = DbServerCreateForm(request.POST)
        if form.is_valid():
            server = form.save(user=request.user)
            return redirect("server_detail", server_name=server.server_name)
    else:
        form = DbServerCreateForm()

    servers_qs = DbServer.objects.filter(user=request.user).order_by("server_name")
    return render(request, "core/servers.html", {"servers": servers_qs, "form": form})


@login_required(login_url="/login/")
def server_detail(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    schema_info = None
    error = None
    saved_count = 0

    if request.method == "POST":
        password = (request.POST.get("db_password") or "").strip()
        if not password:
            error = "DB password is required to connect (password is not stored because it is hashed)."
        else:
            try:
                schema_info = introspect_tables(
                    host=server.host,
                    port=server.port,
                    dbname=server.dbname,
                    user=server.db_user,
                    password=password,
                    schema=server.schema or "public",
                )
                # Persist to DB: upsert Table rows for this server
                table_names = list(schema_info["tables"].keys())
                for table_name, t in schema_info["tables"].items():
                    columns = {
                        c["name"]: {
                            "type": c["type"],
                            "nullable": c["nullable"],
                            "default": c["default"],
                        }
                        for c in t["columns"]
                    }
                    indexes = t["indexes"]
                    Table.objects.update_or_create(
                        server=server,
                        name=table_name,
                        defaults={"columns_datatype": columns, "indexes": indexes},
                    )
                # Remove stale tables that no longer exist in the DB
                Table.objects.filter(server=server).exclude(name__in=table_names).delete()
                saved_count = len(table_names)

                # Kick off embeddings in background
                started = start_embeddings_job(server.id, request.user.id)
                if not started and server.embedding_status == "idle":
                    # keep idle if no job started (e.g. no server/user match)
                    pass

                print(
                    f"[pg-800] Introspected & saved schema for server={server.server_name}: "
                    f"{saved_count} tables"
                )
            except Exception as exc:
                error = str(exc)

    return render(
        request,
        "core/server_detail.html",
        {"server": server, "schema_info": schema_info, "error": error, "saved_count": saved_count},
    )


@login_required(login_url="/login/")
def embeddings_status(request, server_name: str):
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    return JsonResponse(
        {
            "status": server.embedding_status,
            "progress": server.embedding_progress,
            "error": server.embedding_error,
        }
    )


@login_required(login_url="/login/")
def embeddings_start(request, server_name: str):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    server = get_object_or_404(DbServer, user=request.user, server_name=server_name)
    started = start_embeddings_job(server.id, request.user.id)
    return JsonResponse({"started": started})
