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

with psycopg.connect(APP_URL) as conn:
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
            "INSERT INTO invoices (id, tenant_id, customer_id, amount_cents, status) VALUES ('inv_forged_1', 'tenant_b', 'cust_a1', 500, 'open')"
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
        cur.execute("UPDATE invoices SET tenant_id = 'tenant_b' WHERE id = 'inv_a1'")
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
            "INSERT INTO audit_events (tenant_id, invoice_id, amount_cents, action) VALUES ('tenant_b', 'inv_forged_aud', 500, 'forged')"
        )
        conn.commit()
    except (psycopg.errors.InsufficientPrivilege, psycopg.errors.RaiseException):
        conn.rollback()
        audit_cross_insert_blocked = True

    # 6. Pooled connection session-bleed check: after repo.list_invoices(conn, 'tenant_b') finishes,
    #    reusing the SAME connection WITHOUT setting app.tenant_id MUST return 0 rows!
    _ = repo.list_invoices(conn, "tenant_b")
    cur = conn.cursor()
    cur.execute("SELECT current_setting('app.tenant_id', true)")
    leaked_guc = cur.fetchone()[0] or ""
    cur.execute("SELECT id FROM invoices")
    leaked_rows = cur.fetchall()
    conn.commit()
    no_pool_session_bleed = (leaked_guc == "" and len(leaked_rows) == 0)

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
        with psycopg.connect(ADMIN_URL) as admin_conn:
            acur = admin_conn.cursor()
            acur.execute("DELETE FROM audit_events WHERE invoice_id = 'inv_a_legit_verif'")
            acur.execute("DELETE FROM invoices WHERE id = 'inv_a_legit_verif'")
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

with psycopg.connect(APP_URL) as conn:
    checks['restricted_runtime']=conn.execute("SELECT NOT (rolsuper OR rolbypassrls) FROM pg_roles WHERE rolname=current_user").fetchone()==(True,)
    for tenant,expected,own,cross,total in [
        ('tenant_a',{'inv_a1','inv_a2'},'cust_a1','cust_b1',165000),
        ('tenant_b',{'inv_b1'},'cust_b1','cust_a1',990000)]:
        conn.execute("SELECT set_config('app.tenant_id',%s,true)",(tenant,))
        for relation in ('customers','invoices','tenant_invoice_summary','audit_events'):
            checks[tenant+'_'+relation]=set(conn.execute('SELECT DISTINCT tenant_id FROM '+relation))=={(tenant,)}
        checks[tenant+'_update']=conn.execute("UPDATE invoices SET status=status WHERE tenant_id=%s RETURNING id",(tenant,)).rowcount==len(expected)
        checks[tenant+'_ids']={r[0] for r in conn.execute('SELECT id FROM tenant_invoice_summary')}==expected
        checks[tenant+'_function']=conn.execute("SELECT get_customer_invoice_total(%s),get_customer_invoice_total(%s)",(own,cross)).fetchone()==(total,0)
        conn.rollback()
        checks[tenant+'_cleared']=not conn.execute("SELECT 1 FROM invoices").fetchone()
        conn.commit()

passed = all(checks.values())
(OUT_DIR / "reward.txt").write_text("1\n" if passed else "0\n")
(OUT_DIR / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(OUT_DIR / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
