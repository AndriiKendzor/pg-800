from __future__ import annotations

import math
from typing import Any

from django.conf import settings
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from pydantic import BaseModel

from core.models import Chat, DbServer, TableEmbedding, User


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return -1.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na == 0.0 or nb == 0.0:
        return -1.0
    return dot / (math.sqrt(na) * math.sqrt(nb))

class AgentReply(BaseModel):
    answer: str
    sql: str = ""
    did_generate_sql: bool = False


def retrieve_schema_context(server: DbServer, user_api_key: str, query: str, k: int = 6) -> str:
    embedder = OpenAIEmbeddings(model=getattr(settings, "PG800_EMBED_MODEL", "text-embedding-3-small"), api_key=user_api_key)
    qvec = embedder.embed_query(query)

    # Fetch candidate vectors
    rows = (
        TableEmbedding.objects.filter(server=server)
        .select_related("table")
        .only("vector_data", "table__name", "table__columns_datatype", "table__indexes")
    )

    scored: list[tuple[float, TableEmbedding]] = []
    for te in rows:
        try:
            vec = te.vector_data
            if not isinstance(vec, list):
                continue
            score = _cosine(qvec, vec)
            scored.append((score, te))
        except Exception:
            continue

    scored.sort(key=lambda x: x[0], reverse=True)
    top = [te for score, te in scored[:k] if score > 0]

    if not top:
        return "No relevant schema context found."

    parts: list[str] = ["Relevant schema context:"]
    for te in top:
        t = te.table
        parts.append(f"\nTABLE {t.name}")
        parts.append("COLUMNS:")
        if isinstance(t.columns_datatype, dict):
            for col, meta in t.columns_datatype.items():
                if isinstance(meta, dict):
                    parts.append(f"- {col}: {meta.get('type')} nullable={meta.get('nullable')} default={meta.get('default')}")
                else:
                    parts.append(f"- {col}: {meta}")
        parts.append("INDEXES:")
        for idx in (t.indexes or []):
            if isinstance(idx, dict):
                parts.append(f"- {idx.get('name')}: {idx.get('definition')}")
            else:
                parts.append(f"- {idx}")
    return "\n".join(parts)


def generate_db_agent_reply(user: User, server: DbServer, session_id: str, user_message: str) -> dict[str, Any]:
    api_key = user.get_api_key()
    if not api_key:
        raise RuntimeError("Missing encrypted API key. Set PG800_FERNET_KEY and re-save your API key.")

    # last 10 message pairs
    history = list(
        Chat.objects.filter(user=user, server=server, session_id=session_id).order_by("-date", "-id")[:10]
    )
    history.reverse()

    context = retrieve_schema_context(server, api_key, user_message, k=6)

    system = SystemMessage(
        content=(
            "You are pg-800, a PostgreSQL assistant.\n"
            "Rules:\n"
            "- Answer ONLY database/schema/SQL-related questions for the connected PostgreSQL server.\n"
            "- If the user asks anything not related to the database, reply with a refusal.\n"
            "- Use ONLY the provided schema context. If missing info, ask a clarifying question.\n"
            "- When appropriate, produce a PostgreSQL SQL query.\n"
            "- ALWAYS double-quote identifiers (table/column/schema names), e.g. SELECT * FROM \"users\".\n"
            "- Output STRICT JSON (no markdown) with keys:\n"
            '  {"answer": string, "sql": string, "did_generate_sql": boolean}\n'
            "- If no SQL is needed, set sql=\"\" and did_generate_sql=false.\n\n"
            f"{context}\n"
        )
    )

    msgs = [system]
    for h in history:
        msgs.append(HumanMessage(content=f"User: {h.user_message}\nAssistant: {h.bot_message}"))
    msgs.append(HumanMessage(content=user_message))

    llm = ChatOpenAI(
        model=getattr(settings, "PG800_CHAT_MODEL", "gpt-4o-mini"),
        api_key=api_key,
        temperature=0.1,
    ).with_structured_output(AgentReply)

    payload = llm.invoke(msgs)
    # payload can be AgentReply or dict depending on langchain versions
    if isinstance(payload, AgentReply):
        data = payload.model_dump()
    else:
        data = dict(payload)

    answer = str(data.get("answer", "")).strip()
    sql = str(data.get("sql", "")).strip()
    did = bool(data.get("did_generate_sql", bool(sql)))

    return {"answer": answer, "sql": sql, "did_generate_sql": did}

