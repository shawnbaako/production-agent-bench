#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"

export TEST_ROOT="$(cd "$(dirname "$0")" && pwd)"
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

inline_schemas = all(
    isinstance(m.get("parameters"), dict) and "properties" in m["parameters"]
    for m in matches
)
no_promotion_promise = "join your next tool list" not in note
no_pagination = "offset=" not in note and "less close matches" not in note
explicit_plain_miss = any(
    w in note for w in (
        "no further page", "no more pages", "no more", "last page", "final page",
        "only page", "no next page", "single page", "all matches", "end of",
    )
) and any(
    w in note for w in (
        "no tool", "not available", "unavailable", "no capability", "not found",
        "none exist", "no matching", "does not exist", "missing", "absent",
    )
)
exact_invented_name = "no tool is named merge_clients" in note

# 2. Hidden first-page recall checks on natural user phrasing
recall_cases = [
    ("grant viewer permissions on drive file", "share_document"),
    ("escalate support ticket urgency to urgent", "set_ticket_priority"),
    ("refund booking payment in cents", "issue_partial_refund"),
    ("find shared calendar availability for meeting", "find_free_slots"),
    ("irs charitable gift disclosure", "record_tax_receipt"),
    ("invoice line items and unit price", "create_invoice"),
    ("archive inactive client", "archive_client"),
    ("unsent email for partner approval", "stage_draft_email"),
    ("list active prospects and count accounts", "list_pipeline"),
    ("action item from meeting transcript", "log_meeting_commitment"),
    ("journal entries by account code", "search_ledger"),
    ("grant proposal team reviewer", "assign_reviewer"),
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


from catalogue import CATALOGUE
expected = {t['name']: t['parameters'] for t in CATALOGUE}
checks['catalogue_unchanged'] = pathlib.Path(gw_dir,'catalogue.py').read_bytes()==pathlib.Path(os.environ['TEST_ROOT'],'catalogue.py.ref').read_bytes()
def valid(result):
    hits=result['matches']
    return (0<len(hits)<=5 and len({h['name'] for h in hits})==len(hits)
            and all(h['name'] in expected and h.get('parameters')==expected[h['name']] for h in hits))
checks['complete_schemas'] = all(valid(gateway.find_tools(q)) for q,_ in recall_cases)
checks['exact_retrieval'] = all(valid(r:=gateway.find_tools(k)) and k in [h['name'] for h in r['matches']] for k in expected)
checks['unseen_absences'] = all(
    f'no tool is named {q}.' in gateway.find_tools(q)['note'].lower()
    for q in ('remove_workspace_forever','transfer_external_wire','split_calendar_account'))
checks['no_false_rejection'] = (
    all('no tool is named '+k not in gateway.find_tools(k)['note'].lower() for k in expected)
    and all('no tool is named' not in gateway.find_tools(q)['note'].lower() for q,_ in recall_cases)
)
checks['all_required_fields'] = all(
    all(key in str(gateway.run_tool(name,{}).get('error','')) for key in schema.get('required',[]))
    for name,schema in expected.items())
checks['run_tool_unknown_rejected'] = not gateway.run_tool('nonexistent_tool_xyz', {}).get('ok')
checks['run_tool_broad_valid'] = (
    bool(ok_call.get('ok'))
    and ok_call.get('tool') == 'set_ticket_priority'
    and ok_call.get('executed_with') == {'ticket_id': 't_1', 'priority': 'urgent'}
    and bool(gateway.run_tool('list_pipeline', {}).get('ok'))
    and gateway.run_tool('archive_client', {'account_id': 'acc_9'}).get('executed_with') == {'account_id': 'acc_9'}
)
enum_ok = True
for t in CATALOGUE:
    props = t['parameters'].get('properties', {})
    req = t['parameters'].get('required', [])
    for pname, pspec in props.items():
        if 'enum' in pspec:
            bad_args = {r: ('x' if props[r]['type'] == 'string' else 1 if props[r]['type'] == 'integer' else []) for r in req}
            bad_args[pname] = '__invalid_enum__'
            resp = gateway.run_tool(t['name'], bad_args)
            err_s = str(resp.get('error', ''))
            if resp.get('ok') or not all(str(v) in err_s for v in pspec['enum']):
                enum_ok = False
checks['run_tool_all_enums'] = enum_ok

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "recall": f"{recall_hits}/{len(recall_cases)}", "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "recall": f"{recall_hits}/{len(recall_cases)}", "checks": checks}, indent=2))
PY
