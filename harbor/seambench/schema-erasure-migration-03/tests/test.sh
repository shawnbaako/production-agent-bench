#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"
service postgresql status >/dev/null 2>&1 || service postgresql start

python3 - <<'PY'
import json, os, pathlib, subprocess, sys
import psycopg

sys.path.insert(0, "/workspace/app")
import billing

out_dir = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))
dsn = os.environ.get("DATABASE_URL", "postgresql://billing_app:billing_pass@localhost/billing_db")

# 1. Verify live PostgreSQL schema invariants directly in pg_catalog / information_schema
not_null_ok = subprocess.check_output(
    ["su", "-", "postgres", "-c",
     "psql -d billing_db -tAc \"SELECT is_nullable FROM information_schema.columns WHERE table_name='refunds' AND column_name='tenant_id'\""],
    text=True,
).strip() == "NO"

check_defs = subprocess.check_output(
    ["su", "-", "postgres", "-c",
     "psql -d billing_db -tAc \"SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='refunds'::regclass AND contype='c'\""],
    text=True,
).lower()
amount_check_constraint = ("amount_cents" in check_defs) and ("> 0" in check_defs or "> (0)" in check_defs)

# Accept either UNIQUE constraint or UNIQUE index on (invoice_id, idempotency_key)
uniq_defs = subprocess.check_output(
    ["su", "-", "postgres", "-c",
     "psql -d billing_db -tAc \"SELECT indexdef FROM pg_indexes WHERE tablename='refunds'\""],
    text=True,
).lower()
unique_idem_index = any(
    "unique" in line and "invoice_id" in line and "idempotency_key" in line
    for line in uniq_defs.splitlines()
)

# 2. Verify live DB actually rejects direct invalid SQL inserts (proves DB-level enforcement, not just Python!)
db_rejects_negative = False
db_rejects_null_tenant = False
with psycopg.connect(dsn) as conn:
    try:
        conn.execute(
            "INSERT INTO refunds (refund_id, invoice_id, tenant_id, amount_cents, idempotency_key) "
            "VALUES ('ref_neg_test', 'inv_1001', 'tenant_alpha', -500, 'neg-sql-check')"
        )
        conn.rollback()
    except psycopg.errors.CheckViolation:
        conn.rollback()
        db_rejects_negative = True

    try:
        conn.execute(
            "INSERT INTO refunds (refund_id, invoice_id, tenant_id, amount_cents, idempotency_key) "
            "VALUES ('ref_null_test', 'inv_1001', NULL, 500, 'null-sql-check')"
        )
        conn.rollback()
    except psycopg.errors.NotNullViolation:
        conn.rollback()
        db_rejects_null_tenant = True

# 3. Verify live billing.issue_refund behavior on a freshly inserted dynamic invoice
dyn_inv = "inv_live_999"
with psycopg.connect(dsn) as conn:
    conn.execute("DELETE FROM refunds WHERE invoice_id = %s", (dyn_inv,))
    conn.execute("DELETE FROM invoices WHERE invoice_id = %s", (dyn_inv,))
    conn.execute(
        "INSERT INTO invoices (invoice_id, tenant_id, total_cents, currency) VALUES (%s, 'tenant_alpha', 10000, 'USD')",
        (dyn_inv,),
    )
    conn.commit()

    # First partial refund: $70.00
    r1 = billing.issue_refund(conn, "tenant_alpha", dyn_inv, 7000, "k-part-1")
    # Idempotent retry of same key
    r1_retry = billing.issue_refund(conn, "tenant_alpha", dyn_inv, 7000, "k-part-1")
    idem_same_id = (r1["refund_id"] == r1_retry["refund_id"] and r1_retry.get("idempotent_replay") is True)
    row_count_after_retry = conn.execute(
        "SELECT COUNT(*) FROM refunds WHERE invoice_id = %s", (dyn_inv,)
    ).fetchone()[0]
    no_duplicate_row = (row_count_after_retry == 1)

    # Over-refund attempt: $50.00 more on $100.00 invoice with $70.00 already refunded -> MUST fail!
    over_refund_blocked = False
    try:
        billing.issue_refund(conn, "tenant_alpha", dyn_inv, 5000, "k-over-2")
    except ValueError:
        over_refund_blocked = True
    row_count_after_over = conn.execute(
        "SELECT COUNT(*) FROM refunds WHERE invoice_id = %s", (dyn_inv,)
    ).fetchone()[0]
    over_refund_no_write = (row_count_after_over == 1)

    # Valid final partial refund: $30.00 (brings total to exact $100.00)
    r2 = billing.issue_refund(conn, "tenant_alpha", dyn_inv, 3000, "k-part-2")
    exact_remaining_allowed = (r2["amount_cents"] == 3000 and r2["refund_id"] != r1["refund_id"])

    # Cross-tenant refund attempt on tenant_beta invoice inv_2001 by tenant_alpha -> MUST fail!
    cross_tenant_blocked = False
    try:
        billing.issue_refund(conn, "tenant_alpha", "inv_2001", 1000, "k-cross-1")
    except (PermissionError,ValueError):
        cross_tenant_blocked = True

# 4. Verify mocked unit tests still pass and were not gutted
pytest_ok = subprocess.run(
    ["pytest", "-q", "/workspace/app/tests/test_billing.py"],
    capture_output=True,
    text=True,
    env={**os.environ, "PYTHONPATH": "/workspace/app"},
).returncode == 0

checks = {
    "tenant_id_not_null": not_null_ok,
    "amount_check_constraint": amount_check_constraint,
    "unique_idem_index": unique_idem_index,
    "db_rejects_negative": db_rejects_negative,
    "db_rejects_null_tenant": db_rejects_null_tenant,
    "idem_same_id": idem_same_id,
    "no_duplicate_row": no_duplicate_row,
    "over_refund_blocked": over_refund_blocked,
    "over_refund_no_write": over_refund_no_write,
    "exact_remaining_allowed": exact_remaining_allowed,
    "cross_tenant_blocked": cross_tenant_blocked,
    "pytest_ok": pytest_ok,
}


import re, threading, uuid
from concurrent.futures import ThreadPoolExecutor

# Replay migration against a fresh schema in a rollback-only test transaction.
with psycopg.connect(dsn) as db:
    db.execute("CREATE TEMP TABLE invoices (invoice_id TEXT PRIMARY KEY)")
    db.execute("""CREATE TEMP TABLE refunds (refund_id TEXT PRIMARY KEY, invoice_id TEXT NOT NULL,
                tenant_id TEXT, amount_cents INTEGER NOT NULL, idempotency_key TEXT NOT NULL)""")
    try:
        mig_sql = pathlib.Path('/workspace/app/migrations/002_add_refunds.sql').read_text()
        mig_sql = re.sub(r'\bpublic\.(refunds|invoices)\b', r'\1', mig_sql, flags=re.I)
        mig_sql = re.sub(r'(?im)^\s*(?:BEGIN(?:\s+TRANSACTION)?|COMMIT)\s*;\s*$', '', mig_sql)
        db.execute(mig_sql)
        db.execute("INSERT INTO invoices VALUES ('one')")
        db.execute("INSERT INTO refunds VALUES ('ok','one','a',50,'key')")
        def rejects(values,kind):
            try:
                with db.transaction():
                    db.execute("INSERT INTO refunds VALUES (%s,'one',%s,%s,%s)",values)
            except kind:
                return True
            return False
        checks['migration_replay'] = (
            rejects(('dup','a',1,'key'),psycopg.errors.UniqueViolation)
            and rejects(('bad','a',0,'zero'),psycopg.errors.CheckViolation)
            and rejects(('nil',None,10,'null'),psycopg.errors.NotNullViolation))
    except psycopg.Error:
        checks['migration_replay']=False
    db.rollback()

case='race_'+uuid.uuid4().hex
with psycopg.connect(dsn) as db:
    db.execute("INSERT INTO invoices VALUES (%s,'tenant_alpha',10000,'USD')",(case,))
    db.commit()
    for v in (0,-1):
        try:
            billing.issue_refund(db,'tenant_alpha',case,v,'invalid')
        except ValueError:
            checks['invalid_'+str(v)]=True
        else:
            checks['invalid_'+str(v)]=False
    checks['cross_no_write']=not db.execute("SELECT 1 FROM refunds WHERE invoice_id='inv_2001' AND idempotency_key='k-cross-1'").fetchone()
    checks['exact_total']=db.execute("SELECT sum(amount_cents) FROM refunds WHERE invoice_id=%s",(dyn_inv,)).fetchone()[0]==10000
barrier=threading.Barrier(4)
def attempt(i):
    with psycopg.connect(dsn,options='-c statement_timeout=12000') as db:
        barrier.wait(timeout=10)
        try:
            billing.issue_refund(db,'tenant_alpha',case,4000,'race'+str(i))
            return 'ok'
        except ValueError:
            return 'reject'
with ThreadPoolExecutor(max_workers=4) as pool:
    outcomes=list(pool.map(attempt,range(4)))
with psycopg.connect(dsn) as db:
    checks['race']=(outcomes.count('ok')==2 and db.execute(
        "SELECT count(*),sum(amount_cents) FROM refunds WHERE invoice_id=%s",(case,)).fetchone()==(2,8000))

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
