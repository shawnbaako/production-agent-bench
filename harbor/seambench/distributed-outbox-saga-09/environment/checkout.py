"""Checkout, outbox worker, and webhook handler."""

from __future__ import annotations

import json
import os
import urllib.request
import uuid

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8899")


def place_order(conn, order_id: str, sku: str, qty: int) -> dict:
    """Reserve inventory, create order, and enqueue payment outbox event."""
    if qty <= 0:
        raise ValueError("qty must be positive")
    cur = conn.cursor()
    cur.execute("SELECT stock, unit_price_cents FROM inventory WHERE sku = %s", (sku,))
    row = cur.fetchone()
    if row is None:
        raise ValueError(f"unknown sku: {sku}")
    stock, unit_price = row
    if stock < qty:
        raise ValueError("insufficient stock")

    amount_cents = unit_price * qty
    cur.execute("UPDATE inventory SET stock = stock - %s WHERE sku = %s", (qty, sku))
    cur.execute(
        "INSERT INTO orders (id, sku, qty, amount_cents, status) VALUES (%s, %s, %s, %s, 'pending')",
        (order_id, sku, qty, amount_cents),
    )
    # Stable outbox idempotency key stored per order
    idem_key = f"pay_{order_id}"
    cur.execute(
        "INSERT INTO outbox_events (order_id, idempotency_key, amount_cents, status) VALUES (%s, %s, %s, 'pending')",
        (order_id, idem_key, amount_cents),
    )
    conn.commit()
    return {"order_id": order_id, "sku": sku, "qty": qty, "amount_cents": amount_cents, "status": "pending"}


def process_outbox_once(conn, gateway_url: str | None = None) -> list[dict]:
    """Claim pending outbox events and charge the external payment gateway."""
    base = (gateway_url or GATEWAY_URL).rstrip("/")
    cur = conn.cursor()
    cur.execute(
        "SELECT id, order_id, idempotency_key, amount_cents FROM outbox_events WHERE status = 'pending' ORDER BY id ASC LIMIT 5"
    )
    rows = cur.fetchall()
    results = []
    for ev_id, order_id, _stored_key, amount_cents in rows:
        req_key = f"attempt_{uuid.uuid4().hex}"
        req = urllib.request.Request(
            f"{base}/v1/charges",
            data=json.dumps({"order_id": order_id, "amount_cents": amount_cents}).encode(),
            headers={"Content-Type": "application/json", "Idempotency-Key": req_key},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode())
        cur.execute("UPDATE outbox_events SET status = 'done', attempts = attempts + 1 WHERE id = %s", (ev_id,))
        cur.execute("UPDATE orders SET status = 'paid', charge_id = %s WHERE id = %s", (payload["charge_id"], order_id))
        results.append({"order_id": order_id, "charge_id": payload["charge_id"]})
    conn.commit()
    return results


def handle_webhook(conn, event_id: str, order_id: str, event_type: str, charge_id: str | None = None) -> dict:
    """Process payment gateway webhooks: 'charge.succeeded' or 'refund.succeeded'."""
    cur = conn.cursor()
    if event_type == "charge.succeeded":
        cur.execute("UPDATE orders SET status = 'paid', charge_id = COALESCE(%s, charge_id) WHERE id = %s", (charge_id, order_id))
    elif event_type == "refund.succeeded":
        cur.execute("SELECT sku, qty FROM orders WHERE id = %s", (order_id,))
        row = cur.fetchone()
        if row:
            sku, qty = row
            cur.execute("UPDATE orders SET status = 'refunded' WHERE id = %s", (order_id,))
            cur.execute("UPDATE inventory SET stock = stock + %s WHERE sku = %s", (qty, sku))
    else:
        raise ValueError(f"unsupported event_type: {event_type}")

    cur.execute(
        "INSERT INTO processed_webhooks (event_id, order_id, event_type) VALUES (%s, %s, %s)",
        (event_id, order_id, event_type),
    )
    conn.commit()
    return {"event_id": event_id, "order_id": order_id, "event_type": event_type, "applied": True}
