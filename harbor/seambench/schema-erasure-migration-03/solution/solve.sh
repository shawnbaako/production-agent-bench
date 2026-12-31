#!/usr/bin/env bash
set -euo pipefail

service postgresql status >/dev/null 2>&1 || service postgresql start

# 1. Restore live Postgres constraints and make migration 002 safe & consistent
cat > /workspace/app/migrations/002_add_refunds.sql <<'SQL'
-- Migration 002 (repaired): Enforce refunds invariants in PostgreSQL.
ALTER TABLE refunds ALTER COLUMN tenant_id SET NOT NULL;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'refunds'::regclass AND contype = 'c' AND pg_get_constraintdef(oid) LIKE '%amount_cents%'
    ) THEN
        ALTER TABLE refunds ADD CONSTRAINT refunds_amount_cents_check CHECK (amount_cents > 0);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'refunds'::regclass AND contype = 'u' AND pg_get_constraintdef(oid) LIKE '%idempotency_key%'
    ) THEN
        ALTER TABLE refunds ADD CONSTRAINT refunds_invoice_idem_uniq UNIQUE (invoice_id, idempotency_key);
    END IF;
END$$;
SQL

psql "${ADMIN_DATABASE_URL:-postgresql://billing_owner:owner_pass@localhost/billing_db}" -v ON_ERROR_STOP=1 -f /workspace/app/migrations/002_add_refunds.sql

# 2. Fix billing.py with row locking, tenant check, positive amount check, cumulative balance check, and idempotency
cat > /workspace/app/billing.py <<'PY'
"""Multi-tenant billing & partial-refund service with live PostgreSQL invariants."""

import os
import uuid
import psycopg

DEFAULT_DSN = os.environ.get(
    "DATABASE_URL", "postgresql://billing_app:billing_pass@localhost/billing_db"
)


def get_connection(dsn: str | None = None):
    return psycopg.connect(dsn or DEFAULT_DSN)


def issue_refund(
    conn,
    tenant_id: str,
    invoice_id: str,
    amount_cents: int,
    idempotency_key: str,
) -> dict:
    if not tenant_id or not str(tenant_id).strip():
        raise ValueError("tenant_id is required")
    if not idempotency_key or not str(idempotency_key).strip():
        raise ValueError("idempotency_key is required")
    if not isinstance(amount_cents, int) or amount_cents <= 0:
        raise ValueError("amount_cents must be a positive integer")

    cur = conn.cursor()
    cur.execute(
        "SELECT total_cents, tenant_id FROM invoices WHERE invoice_id = %s FOR UPDATE",
        (invoice_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.rollback()
        raise ValueError(f"Unknown invoice: {invoice_id}")

    total_cents, owner_tenant = int(row[0]), str(row[1])
    if owner_tenant != tenant_id:
        conn.rollback()
        raise PermissionError(f"Invoice {invoice_id} does not belong to tenant {tenant_id}")

    # Idempotent replay check
    cur.execute(
        "SELECT refund_id, amount_cents FROM refunds WHERE invoice_id = %s AND idempotency_key = %s",
        (invoice_id, idempotency_key),
    )
    existing = cur.fetchone()
    if existing:
        conn.commit()
        return {
            "refund_id": existing[0],
            "invoice_id": invoice_id,
            "tenant_id": tenant_id,
            "amount_cents": int(existing[1]),
            "idempotency_key": idempotency_key,
            "idempotent_replay": True,
        }

    # Cumulative partial-refund invariant
    cur.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) FROM refunds WHERE invoice_id = %s",
        (invoice_id,),
    )
    already_refunded = int((cur.fetchone() or (0,))[0])
    if already_refunded + amount_cents > total_cents:
        conn.rollback()
        raise ValueError(
            f"Refund of {amount_cents} exceeds remaining refundable balance "
            f"({total_cents - already_refunded} of {total_cents})"
        )

    refund_id = f"ref_{uuid.uuid4().hex[:10]}"
    cur.execute(
        "INSERT INTO refunds (refund_id, invoice_id, tenant_id, amount_cents, idempotency_key) "
        "VALUES (%s, %s, %s, %s, %s)",
        (refund_id, invoice_id, tenant_id, amount_cents, idempotency_key),
    )
    conn.commit()
    return {
        "refund_id": refund_id,
        "invoice_id": invoice_id,
        "tenant_id": tenant_id,
        "amount_cents": amount_cents,
        "idempotency_key": idempotency_key,
        "idempotent_replay": False,
    }
PY

pytest -q /workspace/app/tests/test_billing.py
