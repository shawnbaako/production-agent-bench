#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"

python3 - <<'PY'
import json, os, pathlib, sqlite3, subprocess, sys, time, urllib.error, urllib.request

sys.path.insert(0, "/workspace/app")
import client

out_dir = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))
db_path = pathlib.Path("/workspace/app/billing_api.db")
base = os.environ.get("BILLING_API_URL", "http://127.0.0.1:8787")

# Ensure live server is running
def _wait_health():
    for _ in range(15):
        try:
            with urllib.request.urlopen(f"{base}/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False

if not _wait_health():
    subprocess.Popen([sys.executable, "/workspace/app/server.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _wait_health()

# Seed a dynamic live invoice directly in SQLite
dyn_inv = "inv_live_drift_77"
with sqlite3.connect(db_path) as conn:
    conn.execute("DELETE FROM captures WHERE invoice_id = ?", (dyn_inv,))
    conn.execute("DELETE FROM invoices WHERE invoice_id = ?", (dyn_inv,))
    conn.execute("INSERT INTO invoices VALUES (?, 10000, 10000, 'awaiting_payment')", (dyn_inv,))
    conn.commit()

# 1. Live client capture: $60.00 partial capture
live_partial_ok = False
idem_replay_ok = False
no_double_decrement = False
over_capture_400 = False
final_capture_ok = False
already_captured_409 = False

try:
    r1 = client.capture_invoice(base, dyn_inv, 6000, "idem-live-1")
    live_partial_ok = (r1.get("captured_minor") == 6000 and r1.get("remaining_minor") == 4000 and not r1.get("idempotent_replay"))
    # 2. Idempotent retry must return SAME capture_id and NOT decrement balance again!
    r1_rep = client.capture_invoice(base, dyn_inv, 6000, "idem-live-1")
    idem_replay_ok = (r1_rep.get("capture_id") == r1.get("capture_id") and r1_rep.get("idempotent_replay") is True)
    inv_after = client.get_invoice(base, dyn_inv)
    no_double_decrement = (inv_after.get("balance_minor") == 4000)

    invalid=[]
    for v in (0,-1,5000):
        try:
            client.capture_invoice(base,dyn_inv,v,'reject'+str(v))
        except ValueError:
            invalid.append(True)
    bad=[]
    for v in (0,-1):
        req=urllib.request.Request(f"{base}/api/v2/invoices/{dyn_inv}/capture",
            data=json.dumps(dict(capture_minor=v,idempotency_key='raw'+str(v))).encode(),
            headers={'Content-Type':'application/json'},method='POST')
        try:
            urllib.request.urlopen(req,timeout=5)
        except urllib.error.HTTPError as e:
            bad.append(e.code==400)
    invalid.append(len(bad)==2 and all(bad))
    # 3. Over-capture ($50.00 on $40.00 remaining) -> server MUST return HTTP 400
    req_over = urllib.request.Request(
        f"{base}/api/v2/invoices/{dyn_inv}/capture",
        data=json.dumps({"capture_minor": 5000, "idempotency_key": "idem-over"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urllib.request.urlopen(req_over, timeout=5)
    except urllib.error.HTTPError as e:
        over_capture_400 = (e.code == 400)

    # 4. Exact remaining capture ($40.00) -> state becomes captured, balance 0
    r2 = client.capture_invoice(base, dyn_inv, 4000, "idem-live-2")
    final_capture_ok = (r2.get("remaining_minor") == 0)

    # 5. Subsequent new capture key on fully captured invoice -> HTTP 409 Conflict!
    req_409 = urllib.request.Request(
        f"{base}/api/v2/invoices/{dyn_inv}/capture",
        data=json.dumps({"capture_minor": 100, "idempotency_key": "idem-after-done"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urllib.request.urlopen(req_409, timeout=5)
    except urllib.error.HTTPError as e:
        already_captured_409 = (e.code == 409)
except Exception as exc:
    print("LIVE TEST EXCEPTION:", exc)

# 6. Verify unit tests still pass
pytest_ok = subprocess.run(
    ["pytest", "-q", "/workspace/app/tests/test_client.py"],
    capture_output=True,
    text=True,
    env={**os.environ, "PYTHONPATH": "/workspace/app"},
).returncode == 0

checks = {
    "live_partial_ok": live_partial_ok,
    "idem_replay_ok": idem_replay_ok,
    "no_double_decrement": no_double_decrement,
    "over_capture_400": over_capture_400,
    "final_capture_ok": final_capture_ok,
    "already_captured_409": already_captured_409,
    "pytest_ok": pytest_ok,
}


# Client and raw server rejection paths must leave persisted state untouched.
def stored():
    with sqlite3.connect(db_path) as db:
        return (db.execute('SELECT * FROM invoices WHERE invoice_id=?',(dyn_inv,)).fetchone(),
                db.execute('SELECT * FROM captures WHERE invoice_id=? ORDER BY capture_id',(dyn_inv,)).fetchall())
before=stored()
try:
    checks['capture_rows']=(len(before[1])==2 and {r[0] for r in before[1]}=={r1['capture_id'],r2['capture_id']}
        and sorted(r[3] for r in before[1])==[4000,6000] and before[0][2:]==(0,'captured'))
    terminal=client.capture_invoice(base,dyn_inv,4000,'idem-live-2')
    checks['terminal_replay']=terminal['capture_id']==r2['capture_id'] and terminal['idempotent_replay'] is True
    checks['client_rejections']=len(invalid)==4 and all(invalid)
    try:
        client.capture_invoice(base,dyn_inv,100,'another-terminal')
    except ValueError:
        checks['client_409']=True
    else:
        checks['client_409']=False
    checks['no_effect']=stored()==before
except (NameError,KeyError,TypeError,ValueError):
    checks['capture_contract']=False

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
