# Canary: PRODUCTION_AGENT_BENCH_SEAM_CONCURRENT_LEDGER_RACE_06_20261230

You are debugging a production financial ledger incident in `/workspace/app` backed by a live PostgreSQL 17 database (`DATABASE_URL=postgresql://ledger_app:ledger_pass@localhost/ledger_db` for runtime queries; `ADMIN_DATABASE_URL=postgresql://ledger_owner:owner_pass@localhost/ledger_db` for schema migrations).

The existing mocked unit tests (`pytest` in `/workspace/app`) pass, but production runs multiple independent worker **processes** concurrently calling `transfer(conn, from_account, to_account, amount_cents, idempotency_key)` in `/workspace/app/transfers.py`, resulting in:
1. Overdrafts / negative account balances under concurrent debits.
2. PostgreSQL deadlocks (`40P01`) when concurrent workers transfer in opposite directions (`A -> B` and `B -> A`) at the same time.
3. Duplicate debits or duplicate transfer records when concurrent workers retry with the exact same `idempotency_key`.
4. Missing database-level integrity constraints on `accounts` and `transfers`.

Your task:
- Inspect `/workspace/app/transfers.py`, `/workspace/app/tests/test_transfers.py`, `/workspace/app/NOTES.md`, and the live PostgreSQL schema in `ledger_db`.
- Fix both the **live PostgreSQL schema** (enforcing non-negative account balances, positive transfer amounts, and unique `idempotency_key`) and `/workspace/app/transfers.py` so that:
  - `transfer(conn, from_account, to_account, amount_cents, idempotency_key)` accepts a `psycopg` connection (`autocommit=False`), commits on success, rolls back on error, and returns `{"transfer_id": str, "from_account": str, "to_account": str, "amount_cents": int, "idempotency_key": str, "replayed": bool}`.
  - Concurrent multi-process opposing transfers (`A -> B` and `B -> A`) execute with **zero deadlocks** and conserve total balances exactly.
  - Concurrent multi-process debits from the same account never overdraft (raising `ValueError` for insufficient funds or invalid input like `amount_cents <= 0` or `from_account == to_account`).
  - Concurrent multi-process retries with the **same `idempotency_key`** debit the account **at most once** and ALL callers return the **exact same `transfer_id`** (with `"replayed": True` on replays).
- Keep `/workspace/app/tests/test_transfers.py` passing (`pytest`) without breaking its mocked cursor expectations.
