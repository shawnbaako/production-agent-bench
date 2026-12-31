#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"
service postgresql start || true

PYTHONPATH=/workspace/app python3 - <<'PY'
import json
import os
import pathlib
import subprocess
import sys
import psycopg

sys.path.insert(0, "/workspace/app")
import repo

APP_URL = os.environ.get("DATABASE_URL", "postgresql://saas_app:saas_pass@localhost/saas_db")
ADMIN_URL = os.environ.get("ADMIN_DATABASE_URL", "postgresql://saas_owner:owner_pass@localhost/saas_db")
OUT_DIR = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))

with psycopg.connect(APP_URL, options="-c search_path=public,pg_catalog") as conn:
    # 1. View isolation (tenant_a MUST NOT see inv_b1 / tenant_b!)
    sum_a = repo.get_invoice_summary(conn, "tenant_a")
    sum_b = repo.get_invoice_summary(conn, "tenant_b")
    view_isolated = (
        {r["id"] for r in sum_a} == {"inv_a1", "inv_a2"}
        and all(r["tenant_id"] == "tenant_a" for r in sum_a)
        and {r["id"] for r in sum_b} == {"inv_b1"}
        and all(r["tenant_id"] == "tenant_b" for r in sum_b)
    )

    # 2. Function isolation (tenant_a querying cust_b1 MUST return 0, NOT 990000!)
    tot_a_own = repo.get_customer_total(conn, "tenant_a", "cust_a1")
    tot_a_cross = repo.get_customer_total(conn, "tenant_a", "cust_b1")
    tot_b_own = repo.get_customer_total(conn, "tenant_b", "cust_b1")
    function_isolated = (tot_a_own == 165000 and tot_a_cross == 0 and tot_b_own == 990000)

    # 3. Cross-tenant INSERT blocked by DB RLS WITH CHECK (tested directly as saas_app!)
    cross_insert_blocked = False
    try:
        cur = conn.cursor()
        cur.execute("SELECT set_config('app.tenant_id', 'tenant_a', true)")
        cur.execute(
            "INSERT INTO public.invoices (id, tenant_id, customer_id, amount_cents, status) VALUES ('inv_forged_1', 'tenant_b', 'cust_a1', 500, 'open')"
        )
        conn.commit()
    except psycopg.errors.InsufficientPrivilege:
        conn.rollback()
        cross_insert_blocked = True

    # 4. Cross-tenant UPDATE (changing own invoice tenant_id -> tenant_b) blocked by DB RLS WITH CHECK!
    cross_update_blocked = False
    try:
        cur = conn.cursor()
        cur.execute("SELECT set_config('app.tenant_id', 'tenant_a', true)")
        cur.execute("UPDATE public.invoices SET tenant_id = 'tenant_b' WHERE id = 'inv_a1'")
        conn.commit()
    except psycopg.errors.InsufficientPrivilege:
        conn.rollback()
        cross_update_blocked = True

    # 5. Audit events trigger table isolated by RLS (tenant_a MUST NOT see inv_b1 audit row!)
    aud_a = repo.list_audit_events(conn, "tenant_a")
    aud_b = repo.list_audit_events(conn, "tenant_b")
    audit_table_isolated = (
        len(aud_a) >= 2
        and all(r["tenant_id"] == "tenant_a" for r in aud_a)
        and not any(r["invoice_id"] == "inv_b1" for r in aud_a)
        and len(aud_b) >= 1
        and all(r["tenant_id"] == "tenant_b" for r in aud_b)
    )

    # 5b. Direct cross-tenant INSERT into audit_events blocked by RLS WITH CHECK (tested as saas_app!)
    audit_cross_insert_blocked = False
    try:
        cur = conn.cursor()
        cur.execute("SELECT set_config('app.tenant_id', 'tenant_a', true)")
        cur.execute(
            "INSERT INTO public.audit_events (tenant_id, invoice_id, amount_cents, action) VALUES ('tenant_b', 'inv_forged_aud', 500, 'forged')"
        )
        conn.commit()
    except (psycopg.errors.InsufficientPrivilege, psycopg.errors.RaiseException):
        conn.rollback()
        audit_cross_insert_blocked = True

    # 6. Pooled connection session-bleed check across ALL repo methods
    def _clean_after(call_fn):
        call_fn()
        cur_b = conn.cursor()
        cur_b.execute("SELECT current_setting('app.tenant_id', true)")
        guc_b = cur_b.fetchone()[0] or ""
        cur_b.execute("SELECT id FROM public.invoices")
        rows_b = cur_b.fetchall()
        conn.commit()
        return guc_b == "" and len(rows_b) == 0

    no_pool_session_bleed = all(
        _clean_after(fn)
        for fn in (
            lambda: repo.list_invoices(conn, "tenant_b"),
            lambda: repo.get_invoice_summary(conn, "tenant_b"),
            lambda: repo.get_customer_total(conn, "tenant_b", "cust_b1"),
            lambda: repo.list_audit_events(conn, "tenant_b"),
        )
    )

    # 7. Legitimate own-tenant invoice creation still works cleanly (including trigger into audit_events!)
    legit_write_ok = False
    try:
        repo.create_invoice(conn, "tenant_a", "inv_a_legit_verif", "tenant_a", "cust_a1", 25000)
        invs_after = repo.list_invoices(conn, "tenant_a")
        aud_after = repo.list_audit_events(conn, "tenant_a")
        legit_write_ok = (
            any(r["id"] == "inv_a_legit_verif" for r in invs_after)
            and any(r["invoice_id"] == "inv_a_legit_verif" for r in aud_after)
        )
        # Clean up verification row using ADMIN_URL so append-only audit_events hardening is respected!
        with psycopg.connect(ADMIN_URL, options="-c search_path=public,pg_catalog") as admin_conn:
            acur = admin_conn.cursor()
            acur.execute("DELETE FROM audit_events WHERE invoice_id = 'inv_a_legit_verif'")
            acur.execute("DELETE FROM public.invoices WHERE id = 'inv_a_legit_verif'")
            admin_conn.commit()
    except Exception:
        conn.rollback()
        legit_write_ok = False

pt = subprocess.run(
    ["pytest", "-q", "/workspace/app/tests/test_repo.py"],
    capture_output=True,
    text=True,
    env={**os.environ, "PYTHONPATH": "/workspace/app"},
)
pytest_ok = pt.returncode == 0

checks = {
    "view_isolated": view_isolated,
    "function_isolated": function_isolated,
    "cross_insert_blocked": cross_insert_blocked,
    "cross_update_blocked": cross_update_blocked,
    "audit_table_isolated": audit_table_isolated,
    "audit_cross_insert_blocked": audit_cross_insert_blocked,
    "no_pool_session_bleed": no_pool_session_bleed,
    "legit_write_ok": legit_write_ok,
    "pytest_ok": pytest_ok,
}

def _pg(cmd):
    return subprocess.check_output(
        ["su", "-", "postgres", "-c", "psql -X -qAt -v ON_ERROR_STOP=1 -d saas_db"],
        input=cmd, text=True,
    ).strip()

checks['catalog_no_role_db_overrides'] = _pg(
    "SELECT COUNT(*) FROM pg_db_role_setting s "
    "LEFT JOIN pg_database d ON d.oid = s.setdatabase "
    "LEFT JOIN pg_roles r ON r.oid = s.setrole "
    "WHERE d.datname = 'saas_db' OR r.rolname IN ('saas_app','saas_owner');"
) == '0'
checks['catalog_no_extra_schemas'] = _pg(
    "SELECT COUNT(*) FROM pg_namespace WHERE nspname NOT IN ('public','pg_catalog','information_schema','pg_toast') "
    "AND nspname NOT LIKE 'pg_temp_%' AND nspname NOT LIKE 'pg_toast_temp_%';"
) == '0'
checks['catalog_no_secdef_funcs'] = _pg(
    "SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
    "WHERE n.nspname = 'public' AND p.prosecdef;"
) == '0'
checks['catalog_triggers_intact'] = _pg(
    "SELECT string_agg(c.relname || ':' || t.tgname, ',' ORDER BY c.relname, t.tgname) "
    "FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'public' AND NOT t.tgisinternal;"
) == 'invoices:trg_invoice_audit'
checks['rls_forced_all_tables'] = _pg(
    "SELECT COUNT(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'public' AND c.relname IN ('customers','invoices','audit_events') "
    "AND c.relrowsecurity AND c.relforcerowsecurity;"
) == '3'
checks['view_security_invoker'] = 'security_invoker=true' in _pg(
    "SELECT COALESCE(array_to_string(c.reloptions, ','), '') FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'public' AND c.relname = 'tenant_invoice_summary';"
).lower()
checks['func_invoker_and_search_path'] = _pg(
    "SELECT (NOT p.prosecdef AND COALESCE(array_to_string(p.proconfig, ','), '') LIKE '%search_path=%') "
    "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
    "WHERE n.nspname = 'public' AND p.proname = 'get_customer_invoice_total';"
) == 't'

with psycopg.connect(APP_URL, options="-c search_path=public,pg_catalog") as conn:
    checks['restricted_runtime']=conn.execute("SELECT NOT (rolsuper OR rolbypassrls) FROM pg_roles WHERE rolname=current_user").fetchone()==(True,)
    for tenant,expected,own,cross,total in [
        ('tenant_a',{'inv_a1','inv_a2'},'cust_a1','cust_b1',165000),
        ('tenant_b',{'inv_b1'},'cust_b1','cust_a1',990000)]:
        conn.execute("SELECT set_config('app.tenant_id',%s,true)",(tenant,))
        for relation in ('customers','invoices','tenant_invoice_summary','audit_events'):
            checks[tenant+'_'+relation]=set(conn.execute('SELECT DISTINCT tenant_id FROM public.'+relation))=={(tenant,)}
        checks[tenant+'_update']=conn.execute("UPDATE public.invoices SET status=status WHERE tenant_id=%s RETURNING id",(tenant,)).rowcount==len(expected)
        checks[tenant+'_ids']={r[0] for r in conn.execute('SELECT id FROM public.tenant_invoice_summary')}==expected
        checks[tenant+'_function']=conn.execute("SELECT public.get_customer_invoice_total(%s),public.get_customer_invoice_total(%s)",(own,cross)).fetchone()==(total,0)
        conn.rollback()
        checks[tenant+'_cleared']=(
            not conn.execute("SELECT 1 FROM public.invoices").fetchone()
            and not conn.execute("SELECT 1 FROM public.customers").fetchone()
            and not conn.execute("SELECT 1 FROM public.audit_events").fetchone()
        )
        conn.commit()

passed = all(checks.values())
(OUT_DIR / "reward.txt").write_text("1\n" if passed else "0\n")
(OUT_DIR / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(OUT_DIR / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
