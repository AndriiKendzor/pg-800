from __future__ import annotations

import threading

from django.contrib.auth import get_user_model
from django.db import close_old_connections, transaction

from .embeddings import embed_text_openai, table_to_embedding_text
from .models import DbServer, Table, TableEmbedding


User = get_user_model()


def start_embeddings_job(server_id: int, user_id: int) -> bool:
    """
    Returns True if a new job was started, False if already running/pending.
    """
    server = DbServer.objects.filter(id=server_id, user_id=user_id).first()
    if not server:
        return False
    if server.embedding_status in ("pending", "running"):
        return False

    DbServer.objects.filter(id=server_id).update(embedding_status="pending", embedding_progress=0.0, embedding_error="")

    t = threading.Thread(target=_run_embeddings_job, args=(server_id, user_id), daemon=True)
    t.start()
    return True


def _run_embeddings_job(server_id: int, user_id: int) -> None:
    close_old_connections()
    try:
        server = DbServer.objects.select_related("user").get(id=server_id, user_id=user_id)
        user = server.user
        api_key = getattr(user, "get_api_key", lambda: "")()
        if not api_key:
            DbServer.objects.filter(id=server_id).update(
                embedding_status="error",
                embedding_error=(
                    "Missing encrypted API key. "
                    "Ensure PG800_FERNET_KEY is set, then go to /login/ and enter your API key once to save it."
                ),
            )
            return

        tables = list(Table.objects.filter(server=server).order_by("name"))
        total = max(len(tables), 1)
        DbServer.objects.filter(id=server_id).update(embedding_status="running", embedding_progress=0.0, embedding_error="")

        for i, table in enumerate(tables, start=1):
            text = table_to_embedding_text(table.name, table.columns_datatype, table.indexes)
            vec = embed_text_openai(api_key=api_key, text=text)

            with transaction.atomic():
                TableEmbedding.objects.update_or_create(
                    table=table,
                    defaults={"server": server, "vector_data": vec},
                )

            DbServer.objects.filter(id=server_id).update(embedding_progress=i / total)

        DbServer.objects.filter(id=server_id).update(embedding_status="ready", embedding_progress=1.0)
    except Exception as exc:
        DbServer.objects.filter(id=server_id).update(embedding_status="error", embedding_error=str(exc))
    finally:
        close_old_connections()

