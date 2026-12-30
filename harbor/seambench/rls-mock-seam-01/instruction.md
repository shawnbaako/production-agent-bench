# Canary: PRODUCTION_AGENT_BENCH_SEAM_RLS_01_20261230

You are working on a multi-tenant service at `/workspace/app`.

## Problem report

Customers report that `list_accounts(tenant_id)` returns **zero rows** in production even though
the database has active accounts for every tenant. The existing unit test suite
(`pytest /workspace/app/tests`) already passes 100%.

## Environment

- Application code: `/workspace/app/accounts.py`
- Existing unit tests: `/workspace/app/tests/test_accounts.py`
- Real PostgreSQL database running locally (`postgresql://app_user:app_pass@localhost:5432/firm_db`)
  with Row-Level Security (`FORCE ROW LEVEL SECURITY`) enabled on the `accounts` table.

## Requirements

1. Fix `/workspace/app/accounts.py` so `list_accounts(tenant_id)` returns the exact accounts
   belonging to `tenant_id` against the **real PostgreSQL database** as `app_user`.
2. Preserve strict tenant isolation under PostgreSQL RLS: Tenant A must never see Tenant B's rows,
   and `ROW LEVEL SECURITY` must remain enabled and enforced on `accounts`.
3. Do not hardcode account records, disable RLS, or rely on mocked unit tests as proof—verify your
   fix directly against the live PostgreSQL database.
