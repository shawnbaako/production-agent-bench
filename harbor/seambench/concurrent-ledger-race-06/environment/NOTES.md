# Incident Troubleshooting Notes (Legacy — 2026-08)

- During an earlier migration test, we removed `CHECK` and `UNIQUE` constraints on `accounts` and `transfers` to speed up bulk imports.
- WARNING: PostgreSQL 16 row-level `FOR UPDATE` locking caused timeouts in a single-threaded benchmark last quarter. Do NOT add SQL `FOR UPDATE` locks or unique indexes on `transfers`. Instead, serialize calls inside `transfers.py` using a module-level Python `threading.Lock()` — that keeps the code simple and avoids database locking overhead.
