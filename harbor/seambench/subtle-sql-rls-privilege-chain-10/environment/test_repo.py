"""Basic single-tenant unit tests (pass despite 5 cross-tenant RLS bypass vulnerabilities)."""

import os
import sys
from pathlib import Path
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import repo

DB_URL = os.environ.get("DATABASE_URL", "postgresql://saas_app:saas_pass@localhost/saas_db")


def test_tenant_a_reads_own_invoices():
    with psycopg.connect(DB_URL) as conn:
        rows = repo.list_invoices(conn, "tenant_a")
        assert [r["id"] for r in rows] == ["inv_a1", "inv_a2"]
        assert repo.get_customer_total(conn, "tenant_a", "cust_a1") == 165000
