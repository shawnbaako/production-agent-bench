#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"

python3 - <<'PY'
import json, os, pathlib

out_dir = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))
ans_path = pathlib.Path("/workspace/archive/audit_verdicts.json")

GOLD = {
    "c01": True,
    "c02": False,
    "c03": True,
    "c04": True,
    "c05": False,
    "c06": True,
    "c07": False,
    "c08": True,
    "c09": False,
    "c10": False,
}

checks = {k: False for k in GOLD}
checks["valid_json_file"] = False

if ans_path.exists():
    try:
        data = json.loads(ans_path.read_text(encoding="utf-8"))
        verdicts = data.get("verdicts") if isinstance(data, dict) else None
        if isinstance(verdicts, dict):
            checks["valid_json_file"] = True
            for cid, expected in GOLD.items():
                checks[cid] = (verdicts.get(cid) is expected)
    except Exception:
        pass

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
