from __future__ import annotations

import json
import urllib.request


def embed_text_openai(api_key: str, text: str, model: str = "text-embedding-3-small") -> list[float]:
    payload = {"model": model, "input": text}
    data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        "https://api.openai.com/v1/embeddings",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        body = json.loads(raw)

    return body["data"][0]["embedding"]


def table_to_embedding_text(table_name: str, columns_datatype: dict, indexes: list) -> str:
    # Keep it deterministic and compact.
    parts = [f"TABLE {table_name}"]
    parts.append("COLUMNS:")
    for col, meta in columns_datatype.items():
        if isinstance(meta, dict):
            t = meta.get("type")
            nullable = meta.get("nullable")
            parts.append(f"- {col}: {t} nullable={nullable}")
        else:
            parts.append(f"- {col}: {meta}")
    parts.append("INDEXES:")
    for idx in indexes or []:
        if isinstance(idx, dict):
            parts.append(f"- {idx.get('name')}: {idx.get('definition')}")
        else:
            parts.append(f"- {idx}")
    return "\n".join(parts)

