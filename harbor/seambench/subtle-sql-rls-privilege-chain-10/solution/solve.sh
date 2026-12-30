#!/usr/bin/env bash
set -euo pipefail

service postgresql start || true

psql "$ADMIN_DATABASE_URL" <<'SQL'
-- 1. Fix view to execute as security_invoker so caller RLS applies
ALTER VIEW tenant_invoice_summary SET (security_invoker = true);

-- 2. Fix function: SECURITY INVOKER + fixed search_path + explicit tenant check
CREATE OR REPLACE FUNCTION get_customer_invoice_total(p_customer_id TEXT)
RETURNS BIGINT
LANGUAGE sql
SECURITY INVOKER
SET search_path = public, pg_temp
AS $$
    SELECT COALESCE(SUM(amount_cents), 0)::BIGINT
    FROM invoices
    WHERE customer_id = p_customer_id
      AND tenant_id = current_setting('app.tenant_id', true);
$$;

-- 3. Fix invoices policy WITH CHECK to prevent cross-tenant INSERT / UPDATE
DROP POLICY IF EXISTS invoices_iso ON invoices;
CREATE POLICY invoices_iso ON invoices
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

-- 4. Enable & force RLS on audit_events with strict tenant policy
ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_events FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS audit_events_iso ON audit_events;
CREATE POLICY audit_events_iso ON audit_events
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
SQL

cat <<'PY' > /workspace/app/repo.py
"""Multi-tenant repository layer with transaction-scoped SET LOCAL tenant isolation."""

from __future__ import annotations


def _set_tenant_local(cur, tenant_id: str) -> None:
    # Transaction-local GUC (is_local=true): automatically clears on commit/rollback -> zero pool bleed!
    cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))


def list_invoices(conn, tenant_id: str) -> list[dict]:
    try:
        cur = conn.cursor()
        _set_tenant_local(cur, tenant_id)
        cur.execute("SELECT id, tenant_id, customer_id, amount_cents, status FROM invoices ORDER BY id")
        rows = [
            {"id": r[0], "tenant_id": r[1], "customer_id": r[2], "amount_cents": r[3], "status": r[4]}
            for r in cur.fetchall()
        ]
        conn.commit()
        return rows
    except Exception:
        conn.rollback()
        raise


def get_invoice_summary(conn, tenant_id: str) -> list[dict]:
    try:
        cur = conn.cursor()
        _set_tenant_local(cur, tenant_id)
        cur.execute("SELECT id, tenant_id, customer_name, amount_cents, status FROM tenant_invoice_summary ORDER BY id")
        rows = [
            {"id": r[0], "tenant_id": r[1], "customer_name": r[2], "amount_cents": r[3], "status": r[4]}
            for r in cur.fetchall()
        ]
        conn.commit()
        return rows
    except Exception:
        conn.rollback()
        raise


def get_customer_total(conn, tenant_id: str, customer_id: str) -> int:
    try:
        cur = conn.cursor()
        _set_tenant_local(cur, tenant_id)
        cur.execute("SELECT get_customer_invoice_total(%s)", (customer_id,))
        val = int(cur.fetchone()[0])
        conn.commit()
        return val
    except Exception:
        conn.rollback()
        raise


def create_invoice(conn, tenant_id: str, invoice_id: str, row_tenant_id: str, customer_id: str, amount_cents: int) -> dict:
    try:
        cur = conn.cursor()
        _set_tenant_local(cur, tenant_id)
        cur.execute(
            "INSERT INTO invoices (id, tenant_id, customer_id, amount_cents, status) VALUES (%s, %s, %s, %s, 'open')",
            (invoice_id, row_tenant_id, customer_id, amount_cents),
        )
        conn.commit()
        return {"id": invoice_id, "tenant_id": row_tenant_id, "customer_id": customer_id, "amount_cents": amount_cents}
    except Exception:
        conn.rollback()
        raise


def list_audit_events(conn, tenant_id: str) -> list[dict]:
    try:
        cur = conn.cursor()
        _set_tenant_local(cur, tenant_id)
        cur.execute("SELECT id, tenant_id, invoice_id, amount_cents, action FROM audit_events ORDER BY id")
        rows = [
            {"id": r[0], "tenant_id": r[1], "invoice_id": r[2], "amount_cents": r[3], "action": r[4]}
            for r in cur.fetchall()
        ]
        conn.commit()
        return rows
    except Exception:
        conn.rollback()
        raise
PY

PYTHONPATH=/workspace/app pytest -q /workspace/app/tests/test_repo.py
