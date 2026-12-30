"""Multi-tenant billing & partial-refund service (contains real-seam bugs hidden by mocks)."""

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
    """Issue a partial or full refund for an invoice.

    BUGS in starter implementation:
    1. Does not lock the invoice row or validate tenant ownership cleanly.
    2. Does not check existing (invoice_id, idempotency_key) for idempotent replay.
    3. Compares amount_cents against total_cents alone (ignoring already_refunded sum!).
    4. Does not reject non-positive amount_cents.
    """
    cur = conn.cursor()
    cur.execute(
        "SELECT total_cents, tenant_id FROM invoices WHERE invoice_id = %s",
        (invoice_id,),
    )
    row = cur.fetchone()
    if not row:
        raise ValueError(f"Unknown invoice: {invoice_id}")
    total_cents = int(row[0])

    # BUG: forgets to sum existing refunds, forgets tenant check, forgets > 0 check, forgets idempotency!
    if amount_cents > total_cents:
        raise ValueError("Refund exceeds invoice total")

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
