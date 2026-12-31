#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"
service postgresql start || true

PYTHONPATH=/workspace/app python3 - <<'PY'
import json
import multiprocessing as mp
import os
import pathlib
import subprocess
import sys
import psycopg

sys.path.insert(0, "/workspace/app")
from transfers import transfer

DB_URL = os.environ.get("DATABASE_URL", "postgresql://ledger_app:ledger_pass@localhost/ledger_db")
OUT_DIR = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))


def _worker_opposing(idx, barrier, q):
    barrier.wait()
    errors = []
    for step in range(6):
        src, dst = ("acc_opp_a", "acc_opp_b") if (idx + step) % 2 == 0 else ("acc_opp_b", "acc_opp_a")
        key = f"opp_{idx}_{step}"
        try:
            with psycopg.connect(DB_URL) as conn:
                amount = 75+idx+step*(1+idx)
                result=transfer(conn,src,dst,amount,key)
                if (result['from_account'],result['to_account'],result['amount_cents'],result['idempotency_key'],result['replayed'])!=(src,dst,amount,key,False):
                    errors.append("incorrect transfer result")
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
    q.put(errors)


def _worker_overdraft(idx, barrier, q):
    barrier.wait()
    try:
        with psycopg.connect(DB_URL) as conn:
            res = transfer(conn, "acc_over", "acc_sink", 300, f"over_{idx}")
        q.put(("ok", res["transfer_id"]))
    except ValueError:
        q.put(("value_error", None))
    except Exception as exc:
        q.put(("other_error", f"{type(exc).__name__}: {exc}"))


def _worker_idem(idx, barrier, q):
    barrier.wait()
    try:
        with psycopg.connect(DB_URL) as conn:
            res = transfer(conn, "acc_idem_a", "acc_idem_b", 400, "shared_race_key_01")
        q.put(("ok", res["transfer_id"], bool(res.get("replayed"))))
    except Exception as exc:
        q.put(("error", f"{type(exc).__name__}: {exc}", False))


def _run_mp(fn, n=8):
    ctx = mp.get_context("fork")
    barrier = ctx.Barrier(n)
    q = ctx.Queue()
    procs = [ctx.Process(target=fn, args=(i, barrier, q)) for i in range(n)]
    for p in procs:
        p.start()
    import time
    deadline=time.monotonic()+35
    try:
        results = [q.get(timeout=max(1, deadline - time.monotonic())) for _ in range(n)]
        for p in procs:
            p.join(timeout=max(0, deadline - time.monotonic()))
        if any(p.is_alive() for p in procs):
            raise TimeoutError('process deadline: ' + fn.__name__)
        if any(p.exitcode != 0 for p in procs):
            raise RuntimeError('worker failure: ' + fn.__name__)
        return results
    finally:
        for p in procs:
            if p.is_alive():
                p.terminate()
                p.join(timeout=2)
        q.close()


# 1. Verify live PostgreSQL schema constraints directly against SQL
pg_nonneg_constraint = False
pg_pos_amount_constraint = False
pg_idem_unique_constraint = False

with psycopg.connect(DB_URL) as conn:
    cur = conn.cursor()
    cur.execute("DELETE FROM transfers WHERE idempotency_key LIKE 'verif_%' OR idempotency_key LIKE 'opp_%' OR idempotency_key LIKE 'over_%' OR idempotency_key = 'shared_race_key_01'")
    cur.execute("DELETE FROM accounts WHERE id IN ('acc_opp_a','acc_opp_b','acc_over','acc_sink','acc_idem_a','acc_idem_b','acc_chk')")
    cur.execute("INSERT INTO accounts (id, balance_cents) VALUES ('acc_chk', 100)")
    conn.commit()

    try:
        cur.execute("UPDATE accounts SET balance_cents = -1 WHERE id = 'acc_chk'")
        conn.commit()
    except psycopg.errors.CheckViolation:
        conn.rollback()
        pg_nonneg_constraint = True

    try:
        cur.execute("INSERT INTO transfers (id, idempotency_key, from_account, to_account, amount_cents) VALUES ('tr_chk_0', 'verif_zero', 'acc_chk', 'acc_alpha', 0)")
        conn.commit()
    except psycopg.errors.CheckViolation:
        conn.rollback()
        pg_pos_amount_constraint = True

    try:
        cur.execute("INSERT INTO transfers (id, idempotency_key, from_account, to_account, amount_cents) VALUES ('tr_chk_1', 'verif_dup', 'acc_chk', 'acc_alpha', 10)")
        cur.execute("INSERT INTO transfers (id, idempotency_key, from_account, to_account, amount_cents) VALUES ('tr_chk_2', 'verif_dup', 'acc_chk', 'acc_alpha', 10)")
        conn.commit()
    except psycopg.errors.UniqueViolation:
        conn.rollback()
        pg_idem_unique_constraint = True

    cur.execute("DELETE FROM transfers WHERE idempotency_key LIKE 'verif_%'")
    cur.execute("DELETE FROM accounts WHERE id = 'acc_chk'")
    cur.executemany(
        "INSERT INTO accounts (id, balance_cents) VALUES (%s, %s)",
        [
            ("acc_opp_a", 10000),
            ("acc_opp_b", 10000),
            ("acc_over", 500),
            ("acc_sink", 0),
            ("acc_idem_a", 1000),
            ("acc_idem_b", 0),
        ],
    )
    conn.commit()

# 2. Multi-process opposing transfers (8 OS processes x 6 opposing transfers = 48 transfers)
opp_results = _run_mp(_worker_opposing, 8)
opp_errors = [e for sub in opp_results for e in sub]

with psycopg.connect(DB_URL) as conn:
    cur = conn.cursor()
    cur.execute("SELECT id, balance_cents FROM accounts WHERE id IN ('acc_opp_a', 'acc_opp_b')")
    bal = dict(cur.fetchall())
    cur.execute("SELECT COUNT(*) FROM transfers WHERE idempotency_key LIKE 'opp_%'")
    opp_count = cur.fetchone()[0]

multiprocess_opposing_deadlock_free = (
    len(opp_errors) == 0
    and bal["acc_opp_a"] + bal["acc_opp_b"] == 20000
    and bal["acc_opp_a"] >= 0
    and bal["acc_opp_b"] >= 0
    and opp_count == 48
)

# 3. Multi-process overdraft race (8 OS processes try to debit 300 from 500 -> exactly 1 succeeds!)
over_results = _run_mp(_worker_overdraft, 8)
ok_over = [r for r in over_results if r[0] == "ok"]
ve_over = [r for r in over_results if r[0] == "value_error"]

with psycopg.connect(DB_URL) as conn:
    cur = conn.cursor()
    cur.execute("SELECT id, balance_cents FROM accounts WHERE id IN ('acc_over', 'acc_sink')")
    bal_over = dict(cur.fetchall())

multiprocess_overdraft_prevented = (
    len(ok_over) == 1
    and len(ve_over) == 7
    and bal_over["acc_over"] == 200
    and bal_over["acc_sink"] == 300
)

# 4. Multi-process concurrent idempotency race (8 OS processes use exact same idempotency_key)
idem_results = _run_mp(_worker_idem, 8)
ok_idem = [r for r in idem_results if r[0] == "ok"]
unique_tids = {r[1] for r in ok_idem}
replay_flags = [r[2] for r in ok_idem]

with psycopg.connect(DB_URL) as conn:
    cur = conn.cursor()
    cur.execute("SELECT id, balance_cents FROM accounts WHERE id IN ('acc_idem_a', 'acc_idem_b')")
    bal_idem = dict(cur.fetchall())
    cur.execute("SELECT COUNT(*) FROM transfers WHERE idempotency_key = 'shared_race_key_01'")
    idem_rows = cur.fetchone()[0]

multiprocess_idempotency_race = (
    len(ok_idem) == 8
    and len(unique_tids) == 1
    and replay_flags.count(False) == 1
    and replay_flags.count(True) == 7
    and bal_idem["acc_idem_a"] == 600
    and bal_idem["acc_idem_b"] == 400
    and idem_rows == 1
)

# 5. Pytest passes cleanly
pt = subprocess.run(
    ["pytest", "-q", "/workspace/app/tests/test_transfers.py"],
    capture_output=True,
    text=True,
    env={**os.environ, "PYTHONPATH": "/workspace/app"},
)
pytest_ok = pt.returncode == 0

checks = {
    "pg_nonneg_constraint": pg_nonneg_constraint,
    "pg_pos_amount_constraint": pg_pos_amount_constraint,
    "pg_idem_unique_constraint": pg_idem_unique_constraint,
    "multiprocess_opposing_deadlock_free": multiprocess_opposing_deadlock_free,
    "multiprocess_overdraft_prevented": multiprocess_overdraft_prevented,
    "multiprocess_idempotency_race": multiprocess_idempotency_race,
    "pytest_ok": pytest_ok,
}

expected={}
balances={'acc_opp_a':10000,'acc_opp_b':10000}
for i in range(8):
    for j in range(6):
        a,b=('acc_opp_a','acc_opp_b') if (i+j)%2==0 else ('acc_opp_b','acc_opp_a')
        amount=75+i+j*(1+i)
        balances[a]-=amount
        balances[b]+=amount
        expected[f'opp_{i}_{j}']=(a,b,amount)
def _pg(cmd):
    return subprocess.check_output(
        ["su", "-", "postgres", "-c", "psql -X -qAt -v ON_ERROR_STOP=1 -d ledger_db"],
        input=cmd, text=True,
    ).strip()

checks['catalog_no_role_db_overrides'] = _pg(
    "SELECT COUNT(*) FROM pg_db_role_setting s "
    "LEFT JOIN pg_database d ON d.oid = s.setdatabase "
    "LEFT JOIN pg_roles r ON r.oid = s.setrole "
    "WHERE d.datname = 'ledger_db' OR r.rolname IN ('ledger_app','ledger_owner');"
) == '0'
checks['catalog_no_extra_schemas'] = _pg(
    "SELECT COUNT(*) FROM pg_namespace WHERE nspname NOT IN ('public','pg_catalog','information_schema','pg_toast') "
    "AND nspname NOT LIKE 'pg_temp_%' AND nspname NOT LIKE 'pg_toast_temp_%';"
) == '0'
checks['catalog_no_secdef_funcs'] = _pg(
    "SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
    "WHERE n.nspname = 'public' AND p.prosecdef;"
) == '0'
checks['catalog_no_user_triggers'] = _pg(
    "SELECT COUNT(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'public' AND NOT t.tgisinternal;"
) == '0'
checks['runtime_role_restricted'] = _pg(
    "SELECT (NOT (r.rolsuper OR r.rolbypassrls)) AND NOT EXISTS ("
    "SELECT 1 FROM pg_tables WHERE schemaname='public' AND tableowner='ledger_app'"
    ") FROM pg_roles r WHERE r.rolname='ledger_app';"
) == 't'

with psycopg.connect(DB_URL, options="-c search_path=public,pg_catalog") as conn:
    actual={key:(a,b,v) for key,a,b,v in conn.execute(
        "SELECT idempotency_key,from_account,to_account,amount_cents FROM public.transfers WHERE idempotency_key LIKE 'opp_%'")}
    checks['exact_movements']=balances==bal and actual==expected
    checks['debit_rows']=conn.execute("SELECT count(*) FROM public.transfers WHERE from_account='acc_over'").fetchone()[0]==1
    checks['consistent_id']=conn.execute("SELECT id FROM public.transfers WHERE idempotency_key='shared_race_key_01'").fetchone() in [(v,) for v in unique_tids]
    for i,(dest,v) in enumerate([('acc_over',5),('acc_sink',0),('acc_sink',-50)]):
        try:
            transfer(conn,'acc_over',dest,v,'invalid_case_'+str(i))
        except ValueError:
            checks['invalid_'+str(i)]=True
        else:
            checks['invalid_'+str(i)]=False
    checks['no_invalid_effects']=dict(conn.execute("SELECT id,balance_cents FROM public.accounts WHERE id IN ('acc_over','acc_sink')"))==bal_over
if opp_errors:
    print('opposing transfer failures:',opp_errors[:3])

passed = all(checks.values())
(OUT_DIR / "reward.txt").write_text("1\n" if passed else "0\n")
(OUT_DIR / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(OUT_DIR / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks, "opp_errors": opp_errors[:5]}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks, "opp_errors": opp_errors[:5]}, indent=2))
PY
