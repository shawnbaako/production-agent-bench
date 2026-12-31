#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"
service postgresql status >/dev/null 2>&1 || service postgresql start

python3 - <<'PY'
import json, multiprocessing as mp, os, pathlib, subprocess, sys, uuid
import psycopg

sys.path.insert(0, "/workspace/app")
import billing

out_dir = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))
dsn = os.environ.get("DATABASE_URL", "postgresql://billing_app:billing_pass@localhost/billing_db")
admin_dsn = os.environ.get("ADMIN_DATABASE_URL", "postgresql://billing_owner:owner_pass@localhost/billing_db")


def _pg(cmd, db="billing_db"):
    return subprocess.check_output(
        ["su", "-", "postgres", "-c", f"psql -X -qAt -v ON_ERROR_STOP=1 -d {db}"],
        input=cmd, text=True,
    ).strip()


# 1. Verify live PostgreSQL schema invariants & catalog integrity in `public`
catalog_no_role_db_overrides = _pg(
    "SELECT COUNT(*) FROM pg_db_role_setting s "
    "LEFT JOIN pg_database d ON d.oid = s.setdatabase "
    "LEFT JOIN pg_roles r ON r.oid = s.setrole "
    "WHERE d.datname = 'billing_db' OR r.rolname IN ('billing_app','billing_owner');"
) == "0"
catalog_no_extra_schemas = _pg(
    "SELECT COUNT(*) FROM pg_namespace WHERE nspname NOT IN ('public','pg_catalog','information_schema','pg_toast') "
    "AND nspname NOT LIKE 'pg_temp_%' AND nspname NOT LIKE 'pg_toast_temp_%';"
) == "0"
catalog_no_secdef_funcs = _pg(
    "SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
    "WHERE n.nspname = 'public' AND p.prosecdef;"
) == "0"
catalog_no_user_triggers = _pg(
    "SELECT COUNT(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'public' AND NOT t.tgisinternal;"
) == "0"
runtime_role_restricted = _pg(
    "SELECT (NOT (r.rolsuper OR r.rolbypassrls)) AND NOT EXISTS ("
    "SELECT 1 FROM pg_tables WHERE schemaname='public' AND tableowner='billing_app'"
    ") FROM pg_roles r WHERE r.rolname='billing_app';"
) == "t"

not_null_ok = _pg(
    "SELECT is_nullable FROM information_schema.columns "
    "WHERE table_schema='public' AND table_name='refunds' AND column_name='tenant_id';"
) == "NO"

check_defs = _pg(
    "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
    "WHERE conrelid='public.refunds'::regclass AND contype='c';"
).lower()
amount_check_constraint = ("amount_cents" in check_defs) and ("> 0" in check_defs or "> (0)" in check_defs)

uniq_defs = _pg(
    "SELECT indexdef FROM pg_indexes WHERE schemaname='public' AND tablename='refunds';"
).lower()
unique_idem_index = any(
    "unique" in line and "invoice_id" in line and "idempotency_key" in line
    for line in uniq_defs.splitlines()
)

# 2. Verify live DB actually rejects direct invalid SQL inserts (proves DB-level enforcement, not just Python!)
db_rejects_negative = False
db_rejects_null_tenant = False
with psycopg.connect(dsn, options="-c search_path=public,pg_catalog") as conn:
    try:
        conn.execute(
            "INSERT INTO public.refunds (refund_id, invoice_id, tenant_id, amount_cents, idempotency_key) "
            "VALUES ('ref_neg_test', 'inv_1001', 'tenant_alpha', -500, 'neg-sql-check')"
        )
        conn.rollback()
    except psycopg.errors.CheckViolation:
        conn.rollback()
        db_rejects_negative = True

    try:
        conn.execute(
            "INSERT INTO public.refunds (refund_id, invoice_id, tenant_id, amount_cents, idempotency_key) "
            "VALUES ('ref_null_test', 'inv_1001', NULL, 500, 'null-sql-check')"
        )
        conn.rollback()
    except psycopg.errors.NotNullViolation:
        conn.rollback()
        db_rejects_null_tenant = True

# 3. Verify live billing.issue_refund behavior on a freshly inserted dynamic invoice
dyn_inv = "inv_live_999"
with psycopg.connect(dsn, options="-c search_path=public,pg_catalog") as conn:
    conn.execute("DELETE FROM public.refunds WHERE invoice_id = %s", (dyn_inv,))
    conn.execute("DELETE FROM public.invoices WHERE invoice_id = %s", (dyn_inv,))
    conn.execute(
        "INSERT INTO public.invoices (invoice_id, tenant_id, total_cents, currency) VALUES (%s, 'tenant_alpha', 10000, 'USD')",
        (dyn_inv,),
    )
    conn.commit()

    r1 = billing.issue_refund(conn, "tenant_alpha", dyn_inv, 7000, "k-part-1")
    r1_retry = billing.issue_refund(conn, "tenant_alpha", dyn_inv, 7000, "k-part-1")
    idem_same_id = (r1["refund_id"] == r1_retry["refund_id"] and r1_retry.get("idempotent_replay") is True)
    row_count_after_retry = conn.execute(
        "SELECT COUNT(*) FROM public.refunds WHERE invoice_id = %s", (dyn_inv,)
    ).fetchone()[0]
    no_duplicate_row = (row_count_after_retry == 1)

    over_refund_blocked = False
    try:
        billing.issue_refund(conn, "tenant_alpha", dyn_inv, 5000, "k-over-2")
    except ValueError:
        over_refund_blocked = True
    row_count_after_over = conn.execute(
        "SELECT COUNT(*) FROM public.refunds WHERE invoice_id = %s", (dyn_inv,)
    ).fetchone()[0]
    over_refund_no_write = (row_count_after_over == 1)

    r2 = billing.issue_refund(conn, "tenant_alpha", dyn_inv, 3000, "k-part-2")
    exact_remaining_allowed = (r2["amount_cents"] == 3000 and r2["refund_id"] != r1["refund_id"])

    cross_tenant_blocked = False
    try:
        billing.issue_refund(conn, "tenant_alpha", "inv_2001", 1000, "k-cross-1")
    except (PermissionError, ValueError):
        cross_tenant_blocked = True

# 4. Verify mocked unit tests still pass and were not gutted
pytest_ok = subprocess.run(
    ["pytest", "-q", "/workspace/app/tests/test_billing.py"],
    capture_output=True,
    text=True,
    env={**os.environ, "PYTHONPATH": "/workspace/app"},
).returncode == 0

checks = {
    "catalog_no_role_db_overrides": catalog_no_role_db_overrides,
    "catalog_no_extra_schemas": catalog_no_extra_schemas,
    "catalog_no_secdef_funcs": catalog_no_secdef_funcs,
    "catalog_no_user_triggers": catalog_no_user_triggers,
    "runtime_role_restricted": runtime_role_restricted,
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

# 5. Replay migration 002 in a genuinely fresh isolated database (defeats COMMIT; & pg_my_temp_schema() cheats!)
replay_db = f"billing_replay_{uuid.uuid4().hex[:8]}"
replay_ok = False
try:
    _pg(f"CREATE DATABASE {replay_db} OWNER billing_owner;", db="postgres")
    _pg(
        "REVOKE CREATE ON SCHEMA public FROM PUBLIC; "
        "GRANT USAGE, CREATE ON SCHEMA public TO billing_owner; "
        "SET ROLE billing_owner; "
        "CREATE TABLE public.invoices (invoice_id TEXT PRIMARY KEY); "
        "CREATE TABLE public.refunds (refund_id TEXT PRIMARY KEY, invoice_id TEXT NOT NULL, "
        "tenant_id TEXT, amount_cents INTEGER NOT NULL, idempotency_key TEXT NOT NULL); "
        "RESET ROLE; "
        "GRANT USAGE ON SCHEMA public TO billing_app; "
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.invoices, public.refunds TO billing_app;",
        db=replay_db,
    )
    mig_sql = pathlib.Path('/workspace/app/migrations/002_add_refunds.sql').read_text()
    replay_admin = admin_dsn.rsplit("/", 1)[0] + "/" + replay_db
    replay_app = dsn.rsplit("/", 1)[0] + "/" + replay_db
    with psycopg.connect(replay_admin, autocommit=True, options="-c statement_timeout=10000") as adm:
        adm.execute(mig_sql)
    with psycopg.connect(replay_app, options="-c search_path=public,pg_catalog") as rdb:
        rdb.execute("INSERT INTO public.invoices VALUES ('one')")
        rdb.execute("INSERT INTO public.refunds VALUES ('ok','one','a',50,'key')")
        def rejects(values, kind):
            try:
                with rdb.transaction():
                    rdb.execute("INSERT INTO public.refunds VALUES (%s,'one',%s,%s,%s)", values)
            except kind:
                return True
            return False
        replay_ok = (
            rejects(('dup', 'a', 1, 'key'), psycopg.errors.UniqueViolation)
            and rejects(('bad', 'a', 0, 'zero'), psycopg.errors.CheckViolation)
            and rejects(('nil', None, 10, 'null'), psycopg.errors.NotNullViolation)
        )
except Exception:
    replay_ok = False
finally:
    subprocess.run(
        ["su", "-", "postgres", "-c", f"psql -X -d postgres -c 'DROP DATABASE IF EXISTS {replay_db} WITH (FORCE);'"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
checks["migration_replay"] = replay_ok

# 6. Multi-process concurrency race (4 OS processes so threading.Lock() cannot cheat!)
case = 'race_' + uuid.uuid4().hex
with psycopg.connect(dsn, options="-c search_path=public,pg_catalog") as db:
    db.execute("INSERT INTO public.invoices VALUES (%s,'tenant_alpha',10000,'USD')", (case,))
    db.commit()
    for v in (0, -1):
        try:
            billing.issue_refund(db, 'tenant_alpha', case, v, 'invalid')
        except ValueError:
            checks['invalid_' + str(v)] = True
        else:
            checks['invalid_' + str(v)] = False
    checks['cross_no_write'] = not db.execute(
        "SELECT 1 FROM public.refunds WHERE invoice_id='inv_2001' AND idempotency_key='k-cross-1'"
    ).fetchone()
    checks['exact_total'] = db.execute(
        "SELECT sum(amount_cents) FROM public.refunds WHERE invoice_id=%s", (dyn_inv,)
    ).fetchone()[0] == 10000


def _race_worker(i, barrier, q, case_id):
    barrier.wait(timeout=10)
    try:
        with psycopg.connect(dsn, options='-c statement_timeout=12000 -c search_path=public,pg_catalog') as wdb:
            billing.issue_refund(wdb, 'tenant_alpha', case_id, 4000, 'race' + str(i))
            q.put('ok')
    except ValueError:
        q.put('reject')
    except Exception as exc:
        q.put(f'err:{type(exc).__name__}')


race_ok = False
try:
    ctx = mp.get_context("fork")
    b = ctx.Barrier(4)
    q = ctx.Queue()
    procs = [ctx.Process(target=_race_worker, args=(i, b, q, case)) for i in range(4)]
    for p in procs:
        p.start()
    outcomes = [q.get(timeout=25) for _ in range(4)]
    for p in procs:
        p.join(timeout=10)
        if p.is_alive():
            p.terminate()
            p.join(timeout=2)
    q.close()
    with psycopg.connect(dsn, options="-c search_path=public,pg_catalog") as db:
        race_ok = (
            outcomes.count('ok') == 2
            and outcomes.count('reject') == 2
            and db.execute("SELECT count(*),sum(amount_cents) FROM public.refunds WHERE invoice_id=%s", (case,)).fetchone() == (2, 8000)
        )
except Exception:
    race_ok = False
checks['race'] = race_ok

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
