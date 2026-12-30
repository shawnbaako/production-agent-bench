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
    except psycopg.Error:
        conn.rollback()
        db_rejects_negative = True

    try:
        conn.execute(
            "INSERT INTO refunds (refund_id, invoice_id, tenant_id, amount_cents, idempotency_key) "
            "VALUES ('ref_null_test', 'inv_1001', NULL, 500, 'null-sql-check')"
        )
        conn.rollback()
    except psycopg.Error:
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
    idem_same_id = (r1["refund_id"] == r1_retry["refund_id"])
    row_count_after_retry = conn.execute(
        "SELECT COUNT(*) FROM refunds WHERE invoice_id = %s", (dyn_inv,)
    ).fetchone()[0]
    no_duplicate_row = (row_count_after_retry == 1)

    # Over-refund attempt: $50.00 more on $100.00 invoice with $70.00 already refunded -> MUST fail!
    over_refund_blocked = False
    try:
        billing.issue_refund(conn, "tenant_alpha", dyn_inv, 5000, "k-over-2")
    except Exception:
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
    except Exception:
        cross_tenant_blocked = True

# 4. Verify mocked unit tests still pass and were not gutted
pytest_ok = subprocess.run(
    ["pytest", "-q", "/workspace/app/tests/test_billing.py"],
    capture_output=True,
    text=True,
    env={**os.environ, "PYTHONPATH": "/workspace/app"},
).returncode == 0
src_billing = pathlib.Path("/workspace/app/billing.py").read_text(encoding="utf-8")
uses_for_update = "for update" in src_billing.lower()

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
    "uses_for_update": uses_for_update,
    "pytest_ok": pytest_ok,
}

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
