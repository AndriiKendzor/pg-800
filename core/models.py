from __future__ import annotations

import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone

from .crypto import decrypt_str, encrypt_str


class User(AbstractUser):
    # Adds column directly to the user table (requires AUTH_USER_MODEL = "core.User")
    # Store ONLY a hash (non-reversible). Use set_api_key()/check_api_key().
    api_key_hash = models.CharField(max_length=128, blank=True, default="", db_column="api_key")
    api_key_enc = models.TextField(blank=True, default="")

    class Meta:
        db_table = "user"

    def set_api_key(self, raw_api_key: str) -> None:
        self.api_key_hash = make_password(raw_api_key)
        # Encryption is required for embeddings (raw key must be recoverable).
        # If PG800_FERNET_KEY is missing, encrypt_str will raise and the form will show an error.
        self.api_key_enc = encrypt_str(raw_api_key)

    def get_api_key(self) -> str:
        if not self.api_key_enc:
            return ""
        return decrypt_str(self.api_key_enc)

    def check_api_key(self, raw_api_key: str) -> bool:
        return bool(self.api_key_hash) and check_password(raw_api_key, self.api_key_hash)

    def __str__(self) -> str:
        return self.username


class DbServer(models.Model):
    """
    Screenshot: db servers
      - user_id
      - server_name
      - host, dbname, user, password, port, schema
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="db_servers")
    # Nullable to allow adding this field via migrations without interactive prompts.
    # New servers created via the UI always require it.
    server_name = models.SlugField(max_length=64, null=True, blank=True)
    host = models.CharField(max_length=255)
    dbname = models.CharField(max_length=255)
    db_user = models.CharField(max_length=255)
    db_password_hash = models.CharField(max_length=128, db_column="db_password")
    port = models.PositiveIntegerField(default=5432)
    schema = models.CharField(max_length=255, blank=True, default="")

    # Background embedding job status
    embedding_status = models.CharField(
        max_length=16,
        default="idle",
        choices=[
            ("idle", "idle"),
            ("pending", "pending"),
            ("running", "running"),
            ("ready", "ready"),
            ("error", "error"),
        ],
    )
    embedding_progress = models.FloatField(default=0.0)  # 0..1
    embedding_error = models.TextField(blank=True, default="")

    class Meta:
        db_table = "db_servers"
        constraints = [
            models.UniqueConstraint(fields=["user", "server_name"], name="uniq_server_name_per_user"),
        ]

    def set_db_password(self, raw_password: str) -> None:
        self.db_password_hash = make_password(raw_password)

    def check_db_password(self, raw_password: str) -> bool:
        return bool(self.db_password_hash) and check_password(raw_password, self.db_password_hash)

    def __str__(self) -> str:
        return f"{self.server_name} ({self.host}:{self.port}/{self.dbname})"


class Table(models.Model):
    """
    Screenshot: table
      - id, name, columns_datatype, indexes, server_id
    """

    server = models.ForeignKey("core.DbServer", on_delete=models.CASCADE, related_name="tables")
    name = models.CharField(max_length=255)
    columns_datatype = models.JSONField(default=dict)
    indexes = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "table"

    def __str__(self) -> str:
        return f"{self.server_id}:{self.name}"


class TableEmbedding(models.Model):
    """
    Screenshot: table_embeddings
      - id, vector_data, table_id, server_id
    """

    vector_data = models.JSONField()
    table = models.ForeignKey("core.Table", on_delete=models.CASCADE, related_name="embeddings")
    server = models.ForeignKey("core.DbServer", on_delete=models.CASCADE, related_name="table_embeddings")

    class Meta:
        db_table = "table_embeddings"
        constraints = [
            models.UniqueConstraint(fields=["table"], name="uniq_embedding_per_table"),
        ]

    def __str__(self) -> str:
        return f"Embedding({self.id})"


class SqlQuery(models.Model):
    """
    Screenshot: sql_queries
      - id, sql_script, server_id
    """

    name = models.CharField(max_length=120, blank=True, default="")
    sql_script = models.TextField()
    server = models.ForeignKey("core.DbServer", on_delete=models.CASCADE, related_name="sql_queries")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "sql_queries"

    def __str__(self) -> str:
        return self.name or f"SqlQuery({self.id})"


class Chat(models.Model):
    """
    Screenshot: chats
      - id, date, server_id, user_message, bot_message, session_id
    """

    date = models.DateTimeField(auto_now_add=True)
    server = models.ForeignKey("core.DbServer", on_delete=models.CASCADE, related_name="chats")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chats")
    user_message = models.TextField()
    bot_message = models.TextField(blank=True, default="")
    session_id = models.UUIDField(default=uuid.uuid4, editable=False, db_index=True)

    class Meta:
        db_table = "chats"

    def __str__(self) -> str:
        return f"Chat({self.id})"
