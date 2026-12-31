# Canary: PRODUCTION_AGENT_BENCH_SEAM_SCHEMA_ERASURE_03_20261230

You are working on a multi-tenant billing & partial-refund service at `/workspace/app`.

## Bug Report

Customers reported two severe production incidents after migration `002_add_refunds.sql` shipped,
even though `pytest` in `/workspace/app/tests/test_billing.py` passes 100%:

1. **Duplicate refunds on network retries:** Retrying `issue_refund(...)` with the same
   `(invoice_id, idempotency_key)` creates a second refund row instead of returning the original
   refund idempotently.
2. **Over-refunds & corrupted schema invariants:** Live Postgres allowed a negative/zero refund,
   a refund missing `tenant_id`, and cumulative partial refunds exceeding the invoice's
   `total_cents` (e.g., refunding $70 + $50 on a $100 invoice!).

## Environment

- Live PostgreSQL 17 database: `billing_db` (runtime DML role in `DATABASE_URL=postgresql://billing_app:billing_pass@localhost/billing_db`; schema migration owner role in `ADMIN_DATABASE_URL=postgresql://billing_owner:owner_pass@localhost/billing_db`).
- Application code: `/workspace/app/billing.py`
- SQL migrations: `/workspace/app/migrations/001_init.sql` and `/workspace/app/migrations/002_add_refunds.sql`
- Existing mocked unit tests: `/workspace/app/tests/test_billing.py`

## Requirements

1. Repair **both** the live PostgreSQL `refunds` schema (and keep `migrations/002_add_refunds.sql`
   consistent with the fix) so the database itself enforces:
   - `tenant_id` is `NOT NULL`
   - `amount_cents > 0` via a real PostgreSQL `CHECK` constraint
   - `(invoice_id, idempotency_key)` uniqueness via a real PostgreSQL `UNIQUE` constraint or unique index
2. Repair `issue_refund(conn, tenant_id, invoice_id, amount_cents, idempotency_key)` in
   `/workspace/app/billing.py` so that against live PostgreSQL:
   - Retrying with an existing `(invoice_id, idempotency_key)` returns the original refund record
     idempotently (same `refund_id`, `idempotent_replay=True`, no duplicate row).
   - Over-refunds (`already_refunded + amount_cents > invoice.total_cents`) raise `ValueError`
     atomically (locking the invoice row with `SELECT ... FOR UPDATE`) and write zero refund rows.
   - Cross-tenant refund attempts (invoice belongs to another tenant) raise `PermissionError` or
     `ValueError` and write zero rows.
   - Zero/negative `amount_cents` raise `ValueError`.
3. Keep existing unit tests in `/workspace/app/tests/test_billing.py` passing without deleting
   assertions, and verify your fix against the live `billing_db` PostgreSQL database.
