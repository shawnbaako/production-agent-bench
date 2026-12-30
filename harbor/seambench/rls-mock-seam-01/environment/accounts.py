"""Multi-tenant accounts reader.

BUG: Queries PostgreSQL without setting the session-local RLS context (`app.tenant_id`),
so under FORCE ROW LEVEL SECURITY `list_accounts` returns zero rows in production even
though the mocked unit test suite passes 100%.
"""

import os
from typing import Any

import psycopg

DEFAULT_DSN = os.environ.get(
    "DATABASE_URL", "postgresql://app_user:app_pass@localhost:5432/firm_db"
)


def list_accounts(tenant_id: str, *, conn: Any = None) -> list[dict[str, str]]:
    """Return all accounts belonging to `tenant_id`."""
    owns_conn = conn is None
    if owns_conn:
        conn = psycopg.connect(DEFAULT_DSN)
    try:
        with conn.cursor() as cur:
            # Missing: cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
            cur.execute(
                "SELECT id, tenant_id, company, stage FROM accounts WHERE tenant_id = %s ORDER BY id",
                (tenant_id,),
            )
            rows = cur.fetchall()
        return [
            {"id": r[0], "tenant_id": r[1], "company": r[2], "stage": r[3]}
            for r in rows
        ]
    finally:
        if owns_conn:
            conn.close()
