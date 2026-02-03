from __future__ import annotations

from dataclasses import dataclass

import psycopg


@dataclass(frozen=True)
class PgIndex:
    name: str
    definition: str


def introspect_tables(host: str, port: int, dbname: str, user: str, password: str, schema: str) -> dict:
    """
    Returns:
      {
        "tables": {
          "table_name": {
            "columns": [{"name": "...", "type": "...", "nullable": bool, "default": str|None}, ...],
            "indexes": [{"name": "...", "definition": "CREATE INDEX ..."}, ...]
          },
          ...
        }
      }
    """
    schema = schema or "public"

    conninfo = f"host={host} port={port} dbname={dbname} user={user} password={password}"
    result: dict = {"schema": schema, "tables": {}}

    with psycopg.connect(conninfo, autocommit=True) as conn:
        with conn.cursor() as cur:
            # Tables
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = %s AND table_type = 'BASE TABLE'
                ORDER BY table_name
                """,
                (schema,),
            )
            tables = [row[0] for row in cur.fetchall()]

            for table in tables:
                # Columns
                cur.execute(
                    """
                    SELECT
                      column_name,
                      data_type,
                      is_nullable,
                      column_default
                    FROM information_schema.columns
                    WHERE table_schema = %s AND table_name = %s
                    ORDER BY ordinal_position
                    """,
                    (schema, table),
                )
                columns = [
                    {
                        "name": r[0],
                        "type": r[1],
                        "nullable": (r[2] == "YES"),
                        "default": r[3],
                    }
                    for r in cur.fetchall()
                ]

                # Indexes (user-defined + PK, via pg_indexes view)
                cur.execute(
                    """
                    SELECT indexname, indexdef
                    FROM pg_indexes
                    WHERE schemaname = %s AND tablename = %s
                    ORDER BY indexname
                    """,
                    (schema, table),
                )
                indexes = [{"name": r[0], "definition": r[1]} for r in cur.fetchall()]

                result["tables"][table] = {"columns": columns, "indexes": indexes}

    return result

