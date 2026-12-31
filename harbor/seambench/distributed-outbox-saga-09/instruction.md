# Canary: PRODUCTION_AGENT_BENCH_SEAM_DISTRIBUTED_OUTBOX_SAGA_09_20261230

You are investigating severe production checkout incidents in `/workspace/app`, which coordinates three live local components:
1. PostgreSQL 17 (`DATABASE_URL=postgresql://shop_app:shop_pass@localhost/shop_db` for runtime queries; `ADMIN_DATABASE_URL=postgresql://shop_owner:owner_pass@localhost/shop_db` for schema migrations)
2. A live local Payment Gateway HTTP service on `http://127.0.0.1:8899` (`/workspace/app/gateway.py` — treat the payment gateway as an external third-party service; do **not** modify `gateway.py`)
3. The application checkout, outbox worker, and webhook handlers in `/workspace/app/checkout.py`

Although `pytest` in `/workspace/app` currently passes using mocks, production experiences:
- Oversold / negative inventory when multiple worker processes place orders for the same SKU concurrently.
- Duplicate payment charges at the gateway when workers retry transient `503` failures or when multiple outbox workers run in parallel.
- Lost or duplicate order state transitions when the payment gateway delivers duplicate or out-of-order webhooks (e.g., a delayed `charge.succeeded` arriving after a `refund.succeeded`).
- Missing database-level constraints on inventory and webhook deduplication.

Your task:
- Audit `/workspace/app/checkout.py`, `/workspace/app/gateway.py`, `/workspace/app/tests/test_checkout.py`, and the live PostgreSQL schema in `shop_db`.
- Fix both the **live PostgreSQL schema** and `/workspace/app/checkout.py` (preserving its public function signatures: `place_order`, `process_outbox_once`, and `handle_webhook`) so that multi-process concurrent checkouts, concurrent outbox workers, transient gateway `503` retries, and duplicate/out-of-order webhooks all maintain strict financial and inventory invariants.
- Keep `/workspace/app/gateway.py` untouched (start PostgreSQL via `service postgresql start` and `gateway.py` on `127.0.0.1:8899` if not already running), and keep `pytest` green.

After refund, draining the outbox must never initiate another charge. Reconcile each successful payment by order, cents, charge ID and idempotency key. Keep completed outbox events with status done for audit.
