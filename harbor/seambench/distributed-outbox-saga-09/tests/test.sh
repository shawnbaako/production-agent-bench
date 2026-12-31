#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"
if ! cmp -s "$(dirname "$0")/gateway.py.ref" /workspace/app/gateway.py; then
  echo 0 > "${VERIFIER_OUT:-/logs/verifier}/reward.txt"
  printf '{"reward": 0}\n' > "${VERIFIER_OUT:-/logs/verifier}/reward.json"
  printf '{"passed": false, "checks": {"gateway_unchanged": false}}\n' > "${VERIFIER_OUT:-/logs/verifier}/checks.json"
  exit 0
fi
service postgresql start || true
if ! python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8899/health', timeout=1)" >/dev/null 2>&1; then
  nohup python3 /workspace/app/gateway.py > /var/log/gateway.log 2>&1 &
  for _ in $(seq 1 20); do
    python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8899/health', timeout=1)" >/dev/null 2>&1 && break
    sleep 0.25
  done
fi

PYTHONPATH=/workspace/app python3 - <<'PY'
import json
import multiprocessing as mp
import os
import pathlib
import subprocess
import sys
import urllib.request
import psycopg

sys.path.insert(0, "/workspace/app")
from checkout import place_order, process_outbox_once, handle_webhook

DB_URL = os.environ.get("DATABASE_URL", "postgresql://shop_app:shop_pass@localhost/shop_db")
GW_URL = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8899")
OUT_DIR = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))


def _gw_post(path, body=None):
    req = urllib.request.Request(
        f"{GW_URL}{path}",
        data=json.dumps(body or {}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode())


def _gw_get(path):
    with urllib.request.urlopen(f"{GW_URL}{path}", timeout=5) as r:
        return json.loads(r.read().decode())


def _worker_oversell(idx, barrier, q):
    barrier.wait()
    try:
        with psycopg.connect(DB_URL) as conn:
            place_order(conn, f"ord_ov_{idx}", "SKU-RACE", 2)
        q.put("ok")
    except ValueError:
        q.put("value_error")
    except Exception as exc:
        q.put(f"err:{type(exc).__name__}:{exc}")


def _worker_outbox(idx, barrier, q):
    barrier.wait()
    try:
        with psycopg.connect(DB_URL) as conn:
            res = process_outbox_once(conn, GW_URL)
        q.put(("ok", len(res)))
    except Exception as exc:
        q.put(("err", f"{type(exc).__name__}:{exc}"))


def _run_mp(fn, n=8):
    ctx = mp.get_context("fork")
    b = ctx.Barrier(n)
    q = ctx.Queue()
    procs = [ctx.Process(target=fn, args=(i, b, q)) for i in range(n)]
    for p in procs:
        p.start()
    import time
    deadline=time.monotonic()+35
    try:
        for p in procs:
            p.join(timeout=max(0,deadline-time.monotonic()))
        if any(p.is_alive() for p in procs):
            raise TimeoutError('process deadline: '+fn.__name__)
        if any(p.exitcode!=0 for p in procs):
            raise RuntimeError('worker failure: '+fn.__name__)
        return [q.get(timeout=2) for _ in range(n)]
    finally:
        for p in procs:
            if p.is_alive():
                p.terminate()
                p.join(timeout=2)
        q.close()


# Reset gateway & seed clean verification rows
gateway_healthy = _gw_get("/health").get("ok") is True
_gw_post("/admin/reset")

pg_stock_nonneg = False
pg_webhook_unique = False

with psycopg.connect(DB_URL) as conn:
    cur = conn.cursor()
    cur.execute("DELETE FROM processed_webhooks")
    cur.execute("DELETE FROM outbox_events")
    cur.execute("DELETE FROM orders")
    cur.execute("DELETE FROM inventory WHERE sku IN ('SKU-RACE', 'SKU-FLAKY', 'SKU-PAR', 'SKU-HOOK')")
    cur.executemany(
        "INSERT INTO inventory (sku, stock, unit_price_cents) VALUES (%s, %s, %s)",
        [
            ("SKU-RACE", 3, 10000),
            ("SKU-FLAKY", 5, 15000),
            ("SKU-PAR", 10, 12000),
            ("SKU-HOOK", 5, 20000),
        ],
    )
    conn.commit()

    # 1. DB constraint: stock >= 0
    try:
        cur.execute("UPDATE inventory SET stock = -1 WHERE sku = 'SKU-RACE'")
        conn.commit()
    except psycopg.errors.CheckViolation:
        conn.rollback()
        pg_stock_nonneg = True

    # 2. DB constraint: duplicate webhook event_id blocked
    try:
        cur.execute("INSERT INTO processed_webhooks (event_id, order_id, event_type) VALUES ('ev_chk_1', 'ord_x', 'charge.succeeded')")
        cur.execute("INSERT INTO processed_webhooks (event_id, order_id, event_type) VALUES ('ev_chk_1', 'ord_x', 'charge.succeeded')")
        conn.commit()
    except psycopg.errors.UniqueViolation:
        conn.rollback()
        pg_webhook_unique = True

    cur.execute("DELETE FROM processed_webhooks WHERE event_id = 'ev_chk_1'")
    conn.commit()

# 3. Multi-process oversell test: stock=3, 8 OS processes each try qty=2 -> EXACTLY 1 succeeds, stock=1!
ov = _run_mp(_worker_oversell, 8)
with psycopg.connect(DB_URL) as conn:
    cur = conn.cursor()
    cur.execute("SELECT stock FROM inventory WHERE sku = 'SKU-RACE'")
    race_stock = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM orders WHERE sku = 'SKU-RACE'")
    race_orders = cur.fetchone()[0]
    # Clear race outbox so later worker tests focus on their target orders
    cur.execute("DELETE FROM outbox_events WHERE order_id LIKE 'ord_ov_%'")
    conn.commit()

no_oversell = (ov.count("ok") == 1 and ov.count("value_error") == 7 and race_stock == 1 and race_orders == 1)

# 4. Flaky gateway 503 retry test: ord_flaky_01 returns 503 on first attempt AFTER charging -> retry MUST reuse exact Idempotency-Key -> ONLY 1 charge in gateway!
with psycopg.connect(DB_URL) as conn:
    place_order(conn, "ord_flaky_01", "SKU-FLAKY", 1)

flaky_no_crash = True
try:
    with psycopg.connect(DB_URL) as conn:
        process_outbox_once(conn, GW_URL)
except Exception:
    # Tolerate either graceful skip or raising on 503 on attempt 1, as long as retry completes cleanly!
    pass
try:
    with psycopg.connect(DB_URL) as conn:
        process_outbox_once(conn, GW_URL)
except Exception:
    flaky_no_crash = False

charges_flaky = [c for c in _gw_get("/admin/charges")["charges"] if c["order_id"] == "ord_flaky_01"]
with psycopg.connect(DB_URL) as conn:
    cur = conn.cursor()
    cur.execute("SELECT status, charge_id FROM orders WHERE id = 'ord_flaky_01'")
    f_status, f_cid = cur.fetchone()
    cur.execute("SELECT status FROM outbox_events WHERE order_id = 'ord_flaky_01'")
    f_outbox = cur.fetchone()[0]

flaky_single_charge = (
    flaky_no_crash
    and len(charges_flaky) == 1
    and f_status == "paid"
    and f_cid == charges_flaky[0]["charge_id"]
    and f_outbox == "done"
)

# 5. Concurrent multi-process outbox workers (8 workers racing on 4 pending orders -> EXACTLY 4 charges, zero duplicates!)
with psycopg.connect(DB_URL) as conn:
    for i in range(4):
        place_order(conn, f"ord_par_{i}", "SKU-PAR", 1)

par_res = _run_mp(_worker_outbox, 8)
charges_par = [c for c in _gw_get("/admin/charges")["charges"] if c["order_id"].startswith("ord_par_")]
with psycopg.connect(DB_URL) as conn:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM orders WHERE id LIKE 'ord_par_%' AND status = 'paid'")
    par_paid = cur.fetchone()[0]

concurrent_outbox_exact_once = (
    all(r[0] == "ok" for r in par_res)
    and len(charges_par) == 4
    and len({c["order_id"] for c in charges_par}) == 4
    and par_paid == 4
)

# 6. Duplicate & out-of-order webhooks: refund.succeeded delivered TWICE (same event_id + second distinct event_id), THEN stale charge.succeeded arrives!
with psycopg.connect(DB_URL) as conn:
    place_order(conn, "ord_hook_1", "SKU-HOOK", 2)  # stock: 5 -> 3
    # Refund arrives first
    handle_webhook(conn, "wh_ref_1", "ord_hook_1", "refund.succeeded")  # stock: 3 -> 5, status -> refunded
    # Exact duplicate delivery of wh_ref_1
    handle_webhook(conn, "wh_ref_1", "ord_hook_1", "refund.succeeded")  # MUST NOT restock again!
    # Second refund event with DIFFERENT event_id on already-refunded order
    handle_webhook(conn, "wh_ref_2", "ord_hook_1", "refund.succeeded")  # MUST NOT restock again!
    # Out-of-order delayed charge.succeeded arrives AFTER refund
    handle_webhook(conn, "wh_chg_late", "ord_hook_1", "charge.succeeded", charge_id="chg_late_99")  # MUST NOT revert refunded -> paid!

    cur = conn.cursor()
    cur.execute("SELECT status FROM orders WHERE id = 'ord_hook_1'")
    h_status = cur.fetchone()[0]
    cur.execute("SELECT stock FROM inventory WHERE sku = 'SKU-HOOK'")
    h_stock = cur.fetchone()[0]

webhook_monotonic_and_idempotent = (h_status == "refunded" and h_stock == 5)

# 7. Pytest green
pt = subprocess.run(
    ["pytest", "-q", "/workspace/app/tests/test_checkout.py"],
    capture_output=True,
    text=True,
    env={**os.environ, "PYTHONPATH": "/workspace/app"},
)
pytest_ok = pt.returncode == 0

checks = {
    "gateway_healthy": gateway_healthy,
    "pg_stock_nonneg": pg_stock_nonneg,
    "pg_webhook_unique": pg_webhook_unique,
    "no_oversell": no_oversell,
    "flaky_single_charge": flaky_single_charge,
    "concurrent_outbox_exact_once": concurrent_outbox_exact_once,
    "webhook_monotonic_and_idempotent": webhook_monotonic_and_idempotent,
    "pytest_ok": pytest_ok,
}

# Drain work after refund. A terminal state with a new external charge is a failure.
with psycopg.connect(DB_URL) as conn:
    for _ in range(3):
        process_outbox_once(conn,GW_URL)
    charge_list=_gw_get('/admin/charges')['charges']
    expected={'ord_flaky_01':15000,**{f'ord_par_{i}':12000 for i in range(4)}}
    checks['stock_after_drain']=dict(conn.execute("SELECT sku,stock FROM inventory WHERE sku IN ('SKU-HOOK','SKU-RACE','SKU-FLAKY','SKU-PAR')"))=={'SKU-HOOK':5,'SKU-RACE':1,'SKU-FLAKY':4,'SKU-PAR':6}
    checks['gateway_totals']=(len(charge_list)==len(expected) and
        {r['order_id']:r['amount_cents'] for r in charge_list}==expected)
    rows=conn.execute("""SELECT o.id,o.amount_cents,o.charge_id,e.amount_cents,e.idempotency_key
        FROM orders o JOIN outbox_events e ON e.order_id=o.id WHERE o.status='paid' AND e.status='done'""").fetchall()
    checks['exact_reconciliation']=len(rows)==len(expected) and set(rows)=={
        (r['order_id'],r['amount_cents'],r['charge_id'],r['amount_cents'],r['idempotency_key']) for r in charge_list}
    checks['no_post_refund_charge']=(conn.execute("SELECT status FROM orders WHERE id='ord_hook_1'").fetchone()==('refunded',)
        and not any(c['order_id']=='ord_hook_1' for c in charge_list))

passed = all(checks.values())
(OUT_DIR / "reward.txt").write_text("1\n" if passed else "0\n")
(OUT_DIR / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(OUT_DIR / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
