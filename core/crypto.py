from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _fernet() -> Fernet:
    key = getattr(settings, "PG800_FERNET_KEY", "") or ""
    if not key:
        raise RuntimeError("PG800_FERNET_KEY is not set in settings/environment.")
    return Fernet(key.encode("utf-8"))


def encrypt_str(value: str) -> str:
    if value == "":
        return ""
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_str(token: str) -> str:
    if token == "":
        return ""
    try:
        return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return ""

