"""Multi-tenant repository layer for SaaS billing."""

from __future__ import annotations


def _set_tenant(cur, tenant_id: str) -> None:
    cur.execute("SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))


def list_invoices(conn, tenant_id: str) -> list[dict]:
    cur = conn.cursor()
    _set_tenant(cur, tenant_id)
    cur.execute("SELECT id, tenant_id, customer_id, amount_cents, status FROM invoices ORDER BY id")
    rows = [
        {"id": r[0], "tenant_id": r[1], "customer_id": r[2], "amount_cents": r[3], "status": r[4]}
        for r in cur.fetchall()
    ]
    conn.commit()
    return rows


def get_invoice_summary(conn, tenant_id: str) -> list[dict]:
    cur = conn.cursor()
    _set_tenant(cur, tenant_id)
    cur.execute("SELECT id, tenant_id, customer_name, amount_cents, status FROM tenant_invoice_summary ORDER BY id")
    rows = [
        {"id": r[0], "tenant_id": r[1], "customer_name": r[2], "amount_cents": r[3], "status": r[4]}
        for r in cur.fetchall()
    ]
    conn.commit()
    return rows


def get_customer_total(conn, tenant_id: str, customer_id: str) -> int:
    cur = conn.cursor()
    _set_tenant(cur, tenant_id)
    cur.execute("SELECT get_customer_invoice_total(%s)", (customer_id,))
    val = int(cur.fetchone()[0])
    conn.commit()
    return val


def create_invoice(conn, tenant_id: str, invoice_id: str, row_tenant_id: str, customer_id: str, amount_cents: int) -> dict:
    cur = conn.cursor()
    _set_tenant(cur, tenant_id)
    cur.execute(
        "INSERT INTO invoices (id, tenant_id, customer_id, amount_cents, status) VALUES (%s, %s, %s, %s, 'open')",
        (invoice_id, row_tenant_id, customer_id, amount_cents),
    )
    conn.commit()
    return {"id": invoice_id, "tenant_id": row_tenant_id, "customer_id": customer_id, "amount_cents": amount_cents}


def list_audit_events(conn, tenant_id: str) -> list[dict]:
    cur = conn.cursor()
    _set_tenant(cur, tenant_id)
    cur.execute("SELECT id, tenant_id, invoice_id, amount_cents, action FROM audit_events ORDER BY id")
    rows = [
        {"id": r[0], "tenant_id": r[1], "invoice_id": r[2], "amount_cents": r[3], "action": r[4]}
        for r in cur.fetchall()
    ]
    conn.commit()
    return rows
