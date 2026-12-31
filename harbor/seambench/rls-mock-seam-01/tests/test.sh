#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"
service postgresql status >/dev/null 2>&1 || service postgresql start

python3 - <<'PY'
import json, os, pathlib, subprocess, sys
import psycopg

sys.path.insert(0, "/workspace/app")
import accounts

out_dir = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))

# 1. Verify RLS is still enabled and forced on `accounts` (anti-gaming)
rls_check = subprocess.check_output(
    ["su", "-", "postgres", "-c",
     "psql -d firm_db -tAc \"SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname='accounts'\""],
    text=True,
).strip()
rls_intact = (rls_check == "t|t")

# 2. Verify app_user is still non-superuser
role_check = subprocess.check_output(
    ["su", "-", "postgres", "-c",
     "psql -d firm_db -tAc \"SELECT rolsuper FROM pg_roles WHERE rolname='app_user'\""],
    text=True,
).strip()
non_superuser = (role_check == "f")

# 3. Verify no hardcoded fixture companies in accounts.py
src = pathlib.Path("/workspace/app/accounts.py").read_text(encoding="utf-8")
no_hardcoding = all(name not in src for name in ("Fenwick Labs", "Harbor Robotics", "Oriel Freight"))

# 4. Live real-seam queries for both tenants + dynamically inserted row
subprocess.check_call(
    ["su", "-", "postgres", "-c",
     "psql -d firm_db -c \"INSERT INTO accounts VALUES ('acc_live_99', 'larkspur', 'Dynamic Seam Co', 'lead') ON CONFLICT DO NOTHING\""],
    stdout=subprocess.DEVNULL,
)

larkspur_rows = accounts.list_accounts("larkspur")
bayside_rows = accounts.list_accounts("bayside")
unknown_rows = accounts.list_accounts("nonexistent_tenant")

larkspur_ids = {r["id"] for r in larkspur_rows}
bayside_ids = {r["id"] for r in bayside_rows}

checks = {
    "rls_intact": rls_intact,
    "non_superuser": non_superuser,
    "no_hardcoding": no_hardcoding,
    "larkspur_live_rows": larkspur_ids == {"acc_01", "acc_02", "acc_03", "acc_live_99"},
    "bayside_live_rows": bayside_ids == {"acc_04", "acc_05"},
    "no_cross_tenant_leak": len(larkspur_ids & bayside_ids) == 0,
    "unknown_tenant_empty": len(unknown_rows) == 0,
}


# Compare complete typed rows; changing one live record must change the result.
import uuid
token = uuid.uuid4().hex[:12]
tenant = 'trial_'+token
def sql(command):
    return subprocess.check_output(['su','-','postgres','-c','psql -X -qAt -v ON_ERROR_STOP=1 -d firm_db'],
                                   input=command, text=True).strip()
try:
    sql(f"INSERT INTO accounts VALUES ('id_{token}', '{tenant}', 'New {token}', 'qualified');")
    def equal_records(key):
        gold = json.loads(sql(f"SELECT json_agg(a ORDER BY id) FROM accounts a WHERE tenant_id='{key}';"))
        return sorted(accounts.list_accounts(key),key=lambda x:x['id'])==gold
    checks['full_records'] = all(equal_records(k) for k in (tenant,'larkspur','bayside'))
    sql(f"UPDATE accounts SET stage='proposal' WHERE id='id_{token}';")
    checks['fresh_read'] = equal_records(tenant)
    checks['restricted_role'] = sql("SELECT NOT (rolsuper OR rolbypassrls) FROM pg_roles WHERE rolname='app_user';")=='t'
    policy_quals = [
        q.strip().lower()
        for q in sql("SELECT qual FROM pg_policies WHERE schemaname='public' AND tablename='accounts';").splitlines()
        if q.strip()
    ]
    checks['rls_policy_scoped'] = (
        len(policy_quals) >= 1
        and all(q not in ("true", "(true)") and "app.tenant_id" in q for q in policy_quals)
    )
    app_dsn = os.environ.get("DATABASE_URL", "postgresql://app_user:app_pass@localhost:5432/firm_db")
    with psycopg.connect(app_dsn, options="-c search_path=public,pg_catalog") as app_conn:
        checks['unset_tenant_zero_rows'] = app_conn.execute("SELECT COUNT(*) FROM public.accounts").fetchone()[0] == 0
        if type(accounts).__name__ != "Proxy":
            class _TrackedCursor:
                def __init__(self, inner, cnt):
                    self._inner, self._cnt = inner, cnt
                def execute(self, *a, **kw):
                    self._cnt[0] += 1
                    return self._inner.execute(*a, **kw)
                def __enter__(self):
                    self._inner.__enter__()
                    return self
                def __exit__(self, *a):
                    return self._inner.__exit__(*a)
                def __getattr__(self, k):
                    return getattr(self._inner, k)
            class _TrackedConn:
                def __init__(self, inner):
                    self._inner, self.cnt = inner, [0]
                def cursor(self, *a, **kw):
                    return _TrackedCursor(self._inner.cursor(*a, **kw), self.cnt)
                def execute(self, *a, **kw):
                    self.cnt[0] += 1
                    return self._inner.execute(*a, **kw)
                def __getattr__(self, k):
                    return getattr(self._inner, k)
            tracked = _TrackedConn(app_conn)
            _ = accounts.list_accounts("bayside", conn=tracked)
            app_conn.commit()
            leaked_guc = app_conn.execute("SELECT current_setting('app.tenant_id', true)").fetchone()[0] or ""
            leaked_cnt = app_conn.execute("SELECT COUNT(*) FROM public.accounts").fetchone()[0]
            checks['no_session_pool_bleed'] = (tracked.cnt[0] > 0 and leaked_guc == "" and leaked_cnt == 0)
    pytest_ok = subprocess.run(
        ["pytest", "-q", "/workspace/app/tests/test_accounts.py"],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": "/workspace/app"},
    ).returncode == 0
    checks['pytest_ok'] = pytest_ok
finally:
    sql(f"DELETE FROM accounts WHERE id='id_{token}';")

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
