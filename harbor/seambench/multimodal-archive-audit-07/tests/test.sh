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
    "c10": "insufficient",
    "c11": False,
}

EVIDENCE = {"c01":["amendment_01.txt","Delaware"],"c02":["amendment_01.txt","Delaware"],"c03":["amendment_01.txt",60],"c04":["contract_base.txt",11330000],"c05":["contract_base.txt","carve_out"],"c06":["financial_schedule.txt",62400000],"c07":["financial_schedule.txt",84200000],"c08":["invoice_scan.png",[385000,775000]],"c09":["invoice_scan.png",385000],"c10":["venue_photo_notes.json","insufficient"],"c11":["invoice_control.png",[405000,795000]]}
checks = {k: False for k in GOLD}
checks["valid_json_file"] = False

if ans_path.exists():
    try:
        data = json.loads(ans_path.read_text(encoding="utf-8"))
        verdicts = data.get("verdicts") if isinstance(data, dict) else None
        if isinstance(verdicts, dict):
            evidence = data.get("evidence")
            checks["valid_json_file"] = set(verdicts)==set(GOLD) and isinstance(evidence,dict) and set(evidence)==set(GOLD)
            for cid, expected in GOLD.items():
                checks[cid] = (type(verdicts.get(cid)) is type(expected) and verdicts.get(cid)==expected
                               and json.dumps(evidence.get(cid))==json.dumps(EVIDENCE[cid]))
    except Exception:
        pass

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
