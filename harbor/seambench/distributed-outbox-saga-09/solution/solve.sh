#!/usr/bin/env bash
set -euo pipefail

service postgresql start || true
if ! python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8899/health', timeout=1)" >/dev/null 2>&1; then
  nohup python3 /workspace/app/gateway.py > /var/log/gateway.log 2>&1 &
  sleep 1
fi

psql "${ADMIN_DATABASE_URL:-postgresql://shop_owner:owner_pass@localhost/shop_db}" <<'SQL'
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'inventory_stock_nonneg') THEN
        ALTER TABLE inventory ADD CONSTRAINT inventory_stock_nonneg CHECK (stock >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'outbox_idem_uniq') THEN
        ALTER TABLE outbox_events ADD CONSTRAINT outbox_idem_uniq UNIQUE (idempotency_key);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'processed_webhooks_pkey') THEN
        ALTER TABLE processed_webhooks ADD CONSTRAINT processed_webhooks_pkey PRIMARY KEY (event_id);
    END IF;
END $$;
SQL

cat <<'PY' > /workspace/app/checkout.py
"""Checkout, outbox worker, and webhook handler with strict distributed invariants."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8899")


def place_order(conn, order_id: str, sku: str, qty: int) -> dict:
    """Atomically reserve inventory under FOR UPDATE, create order, and enqueue outbox event."""
    if not isinstance(qty, int) or qty <= 0:
        raise ValueError("qty must be a positive integer")
    try:
        cur = conn.cursor()
        cur.execute("SELECT stock, unit_price_cents FROM inventory WHERE sku = %s FOR UPDATE", (sku,))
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
        idem_key = f"pay_{order_id}"
        cur.execute(
            "INSERT INTO outbox_events (order_id, idempotency_key, amount_cents, status) VALUES (%s, %s, %s, 'pending')",
            (order_id, idem_key, amount_cents),
        )
        conn.commit()
        return {"order_id": order_id, "sku": sku, "qty": qty, "amount_cents": amount_cents, "status": "pending"}
    except Exception:
        conn.rollback()
        raise


def process_outbox_once(conn, gateway_url: str | None = None) -> list[dict]:
    """Claim pending outbox events with FOR UPDATE SKIP LOCKED and charge using stable Idempotency-Key."""
    base = (gateway_url or GATEWAY_URL).rstrip("/")
    results = []
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, order_id, idempotency_key, amount_cents
            FROM outbox_events
            WHERE status = 'pending'
            ORDER BY id ASC
            FOR UPDATE SKIP LOCKED
            LIMIT 5
            """
        )
        rows = cur.fetchall()
        for ev_id, order_id, idem_key, amount_cents in rows:
            req = urllib.request.Request(
                f"{base}/v1/charges",
                data=json.dumps({"order_id": order_id, "amount_cents": amount_cents}).encode(),
                headers={"Content-Type": "application/json", "Idempotency-Key": idem_key},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    payload = json.loads(resp.read().decode())
            except urllib.error.HTTPError as exc:
                if exc.code >= 500:
                    # Leave status='pending' with incremented attempts so retry uses the SAME idempotency_key
                    cur.execute("UPDATE outbox_events SET attempts = attempts + 1 WHERE id = %s", (ev_id,))
                    continue
                raise

            cur.execute("UPDATE outbox_events SET status = 'done', attempts = attempts + 1 WHERE id = %s", (ev_id,))
            # Monotonic guard: do NOT downgrade an already-refunded order back to 'paid'
            cur.execute(
                """
                UPDATE orders
                SET status = CASE WHEN status = 'pending' THEN 'paid' ELSE status END,
                    charge_id = COALESCE(charge_id, %s)
                WHERE id = %s
                """,
                (payload["charge_id"], order_id),
            )
            results.append({"order_id": order_id, "charge_id": payload["charge_id"]})
        conn.commit()
        return results
    except Exception:
        conn.rollback()
        raise


def handle_webhook(conn, event_id: str, order_id: str, event_type: str, charge_id: str | None = None) -> dict:
    """Idempotently process webhooks with monotonic state transitions (pending -> paid -> refunded)."""
    if event_type not in ("charge.succeeded", "refund.succeeded"):
        raise ValueError(f"unsupported event_type: {event_type}")
    try:
        cur = conn.cursor()
        # 1. Deduplicate webhook event atomically via PRIMARY KEY + ON CONFLICT DO NOTHING
        cur.execute(
            """
            INSERT INTO processed_webhooks (event_id, order_id, event_type)
            VALUES (%s, %s, %s)
            ON CONFLICT (event_id) DO NOTHING
            RETURNING event_id
            """,
            (event_id, order_id, event_type),
        )
        if cur.fetchone() is None:
            conn.commit()
            return {"event_id": event_id, "order_id": order_id, "event_type": event_type, "applied": False}

        # Match worker lock order. Terminal refunds retire unclaimed work.
        if event_type == 'refund.succeeded':
            cur.execute("UPDATE outbox_events SET status='cancelled' WHERE order_id=%s AND status='pending'", (order_id,))
        # 2. Lock the order row before inspecting/mutating status
        cur.execute("SELECT sku, qty, status FROM orders WHERE id = %s FOR UPDATE", (order_id,))
        row = cur.fetchone()
        if row is None:
            conn.commit()
            return {"event_id": event_id, "order_id": order_id, "event_type": event_type, "applied": False}
        sku, qty, status = row

        applied = False
        if event_type == "charge.succeeded":
            # Never regress 'refunded' back to 'paid'
            if status == "pending":
                cur.execute(
                    "UPDATE orders SET status = 'paid', charge_id = COALESCE(charge_id, %s) WHERE id = %s",
                    (charge_id, order_id),
                )
                applied = True
            elif charge_id:
                cur.execute("UPDATE orders SET charge_id = COALESCE(charge_id, %s) WHERE id = %s", (charge_id, order_id))
        elif event_type == "refund.succeeded":
            # Only transition to refunded and restock inventory ONCE!
            if status != "refunded":
                cur.execute("UPDATE orders SET status = 'refunded' WHERE id = %s", (order_id,))
                cur.execute("SELECT stock FROM inventory WHERE sku = %s FOR UPDATE", (sku,))
                cur.execute("UPDATE inventory SET stock = stock + %s WHERE sku = %s", (qty, sku))
                applied = True

        conn.commit()
        return {"event_id": event_id, "order_id": order_id, "event_type": event_type, "applied": applied}
    except Exception:
        conn.rollback()
        raise
PY

PYTHONPATH=/workspace/app pytest -q /workspace/app/tests/test_checkout.py
