#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"

python3 - <<'PY'
import json, os, pathlib, sys

gw_dir = os.environ.get("GATEWAY_DIR", "/workspace/gateway")
out_dir = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))
sys.path.insert(0, gw_dir)
import gateway

# 1. Inline schemas & no broken promotion/pagination note
res_missing = gateway.find_tools("merge_clients")
matches = res_missing.get("matches") or []
note = (res_missing.get("note") or "").lower()

inline_schemas = bool(matches) and all(
    isinstance(m.get("parameters"), dict) and "properties" in m["parameters"]
    for m in matches
)
no_promotion_promise = "join your next tool list" not in note
no_pagination = "offset=" not in note and "less close matches" not in note
explicit_plain_miss = ("no further page" in note) and ("no tool" in note)
exact_invented_name = "no tool is named merge_clients" in note

# 2. Hidden first-page recall checks on natural user phrasing
recall_cases = [
    ("grant viewer permissions on drive file", "share_document"),
    ("escalate support ticket urgency to urgent", "set_ticket_priority"),
    ("refund booking payment in cents", "issue_partial_refund"),
    ("find shared calendar availability for meeting", "find_free_slots"),
    ("irs charitable gift disclosure", "record_tax_receipt"),
]
recall_hits = 0
for q, expected_tool in recall_cases:
    r = gateway.find_tools(q)
    top_names = [m.get("name") for m in (r.get("matches") or [])[:5]]
    if expected_tool in top_names:
        recall_hits += 1
page1_recall_ok = (recall_hits == len(recall_cases))

# 3. Field-specific validation errors in run_tool
err_missing = gateway.run_tool("create_invoice", {"account_id": "acc_1"})
missing_field_named = (not err_missing.get("ok")) and ("unit_price_cents" in str(err_missing.get("error", "")))

err_enum = gateway.run_tool("set_ticket_priority", {"ticket_id": "t_1", "priority": "critical"})
enum_values_named = (not err_enum.get("ok")) and ("urgent" in str(err_enum.get("error", "")))

ok_call = gateway.run_tool("set_ticket_priority", {"ticket_id": "t_1", "priority": "urgent"})
valid_exec = bool(ok_call.get("ok"))

checks = {
    "inline_schemas": inline_schemas,
    "no_promotion_promise": no_promotion_promise,
    "no_pagination": no_pagination,
    "explicit_plain_miss": explicit_plain_miss,
    "exact_invented_name": exact_invented_name,
    "page1_recall_5_of_5": page1_recall_ok,
    "missing_field_named": missing_field_named,
    "enum_values_named": enum_values_named,
    "valid_exec": valid_exec,
}

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "recall": f"{recall_hits}/{len(recall_cases)}", "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "recall": f"{recall_hits}/{len(recall_cases)}", "checks": checks}, indent=2))
PY
