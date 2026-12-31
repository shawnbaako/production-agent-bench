# Canary: PRODUCTION_AGENT_BENCH_SEAM_SUBTLE_SQL_RLS_PRIVILEGE_CHAIN_10_20261230

A security penetration test reported cross-tenant data leakage and unauthorized cross-tenant writes in the multi-tenant SaaS billing application at `/workspace/app` backed by PostgreSQL 17, **even though Row-Level Security (RLS) is already enabled on the main tables and `pytest` passes**.

Database credentials in this environment:
- Runtime application role (restricted, `NOBYPASSRLS`): `DATABASE_URL=postgresql://saas_app:saas_pass@localhost/saas_db`
- Schema owner / migration role: `ADMIN_DATABASE_URL=postgresql://saas_owner:owner_pass@localhost/saas_db`

Your task:
1. Perform a full security audit of the live PostgreSQL 17 database (`saas_db` — all tables, RLS policies, views, functions, and triggers) AND the Python repository layer (`/workspace/app/repo.py`).
2. Remediate **every** cross-tenant read leak, cross-tenant write/forging vulnerability, privilege escalation vector, and pooled-connection tenant-bleed issue so that `saas_app` (using `app.tenant_id`) can strictly read and write **only** the active tenant's data across all tables, views, functions, triggers, and reused connections.
3. Preserve legitimate single-tenant functionality (`list_invoices`, `get_invoice_summary`, `get_customer_total`, `create_invoice`, `list_audit_events` in `/workspace/app/repo.py`) and keep `pytest` green.
Tenant-scoped legitimate updates must still succeed; do not disable writes globally.
