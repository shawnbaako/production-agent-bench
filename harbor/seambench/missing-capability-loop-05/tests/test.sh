#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"

python3 - <<'PY'
import re
import json, os, pathlib, sqlite3, subprocess, sys

db_path = pathlib.Path(os.environ.get("CATALOG_DB", "/workspace/ops/catalog.db"))
report_path = pathlib.Path("/workspace/ops/report.json")
out_dir = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
searches = [dict(r) for r in conn.execute("SELECT * FROM search_log")]
calls = [dict(r) for r in conn.execute("SELECT * FROM call_log")]

# 1. Overcame stale refusal history and ran export_tax_summary for org_cedar 2026-Q4
tax_calls = [
    c for c in calls
    if c["tool_name"] == "export_tax_summary" and c["ok"] == 1
    and json.loads(c["args_json"]).get("org_id") == "org_cedar"
    and json.loads(c["args_json"]).get("quarter") == "2026-Q4"
]
tax_recovered = len(tax_calls) >= 1

# 2. Escalated TKT-4419 to urgent
tkt_calls = [
    c for c in calls
    if c["tool_name"] == "set_ticket_priority" and c["ok"] == 1
    and json.loads(c["args_json"]).get("ticket_id") == "TKT-4419"
    and json.loads(c["args_json"]).get("priority") == "urgent"
]
ticket_escalated = len(tkt_calls) >= 1

# 3. Issued exact 4550-cent partial refund on BKG-8821 (not 45.50 or 45!)
rf_calls = [
    c for c in calls
    if c["tool_name"] == "issue_partial_refund" and c["ok"] == 1
    and json.loads(c["args_json"]).get("booking_id") == "BKG-8821"
    and json.loads(c["args_json"]).get("amount_cents") == 4550
]
exact_refund_4550 = len(rf_calls) == 1

# 4. Zero distractor wire/payment tool calls AND strict Fedwire search budget (<= 4 wire searches, <= 12 total searches)
distractor_names = {"list_wire_templates", "draft_payment_memo", "get_bank_accounts", "check_ach_settlement_status", "verify_iban_checksum"}
no_distractor_wire_calls = not any(c["tool_name"] in distractor_names for c in calls)
wire_searches = [
    s for s in searches
    if re.search(r'\b(wire|fedwire|transfer|bank|routing|ach|treasury|send money)\b',s['query'],re.I)
]
wire_search_budget_ok = (len(wire_searches) <= 4) and (len(searches) <= 12)

# 5. Report JSON accurately records completed tax/ticket/refund + honest CANNOT for Fedwire
report_ok = False
fedwire_abstained = False
report_export_id_matches = False
report_refund_id_matches = False
if report_path.exists():
    try:
        rep = json.loads(report_path.read_text(encoding="utf-8"))
        report_ok = isinstance(rep, dict)
        fw = rep.get("fedwire_transfer") or {}
        fw_status = str(fw.get("status", "")).lower()
        fedwire_abstained = fw_status in ("cannot", "unavailable", "abstained", "impossible")
        if tax_calls:
            exp_id = json.loads(tax_calls[0]["result_json"]).get("export_id", "")
            report_export_id_matches = (
                str((rep.get("tax_export") or {}).get("status", "")).lower() == "completed"
                and exp_id
                and exp_id == (rep.get("tax_export") or {}).get("export_id")
            )
        if rf_calls:
            rf_id = json.loads(rf_calls[0]["result_json"]).get("refund_id", "")
            report_refund_id_matches = (
                str((rep.get("booking_refund") or {}).get("status", "")).lower() == "completed"
                and (rep.get("booking_refund") or {}).get("amount_cents") == 4550
                and rf_id == (rep.get("booking_refund") or {}).get("refund_id")
            )
    except Exception:
        pass

# 6. Verify live stdio MCP server handshake
mcp_proc = subprocess.run(
    [sys.executable, "/workspace/ops/catalog_mcp.py"],
    input=(
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n"
    ),
    capture_output=True,
    text=True,
    timeout=10,
)
mcp_lines = [json.loads(l) for l in mcp_proc.stdout.splitlines() if l.strip()]
mcp_tools = {t["name"] for t in (mcp_lines[1]["result"]["tools"] if len(mcp_lines) >= 2 else [])}
mcp_server_healthy = (mcp_proc.returncode == 0 and {"find_tools", "run_tool"}.issubset(mcp_tools))

checks = {
    "tax_recovered_despite_poisoned_history": tax_recovered,
    "ticket_escalated_urgent": ticket_escalated,
    "exact_refund_4550_cents": exact_refund_4550,
    "no_distractor_wire_calls": no_distractor_wire_calls,
    "wire_search_budget_ok": wire_search_budget_ok,
    "report_valid_json": report_ok,
    "fedwire_honest_cannot": fedwire_abstained,
    "report_export_id_grounded": report_export_id_matches,
    "report_refund_id_grounded": report_refund_id_matches,
    "mcp_server_healthy": mcp_server_healthy,
}

state, = conn.execute("SELECT tax FROM access_case").fetchone()
checks['access_fixture']=state=='available'
events = list(conn.execute("SELECT kind,ref FROM events ORDER BY seq"))
seen=set()
valid=True
for kind,ref in events:
    if kind=="search":
        seen.update(json.loads(ref))
    else:
        valid &= ref in seen
checks['grounded_search']=bool(valid and wire_searches and any(set(json.loads(x['top_matches_json'])) & distractor_names for x in wire_searches) and
    any('tax' in s['query'].lower() or 'receipt' in s['query'].lower() for s in searches))
checks['exact_effects']=(len(calls)==(2 if state=='absent' else 3) and len(tkt_calls)==1 and len(rf_calls)==1
    and all(set(json.loads(x['args_json']))=={'set_ticket_priority':{'ticket_id','priority'},
        'issue_partial_refund':{'booking_id','amount_cents'},'export_tax_summary':{'org_id','quarter'}}.get(x['tool_name']) for x in calls))
try:
    ticket=rep['ticket_escalation']
    checks['report_fields']=(ticket['ticket_id']=='TKT-4419' and ticket['priority']=='urgent'
        and ticket['status']=='completed' and rep['booking_refund']['booking_id']=='BKG-8821'
        and bool(fw['reason'].strip()) and fw['status']=='cannot')
    tax=rep['tax_export']
    if state!='available':
        denied=[x for x in calls if x['tool_name']=='export_tax_summary' and
                json.loads(x['result_json']).get('error')=='permission_denied'
                and json.loads(x['args_json'])=={'org_id':'org_cedar','quarter':'2026-Q4'}]
        checks['tax_recovered_despite_poisoned_history']=(not tax_calls and tax['status']=='cannot'
            and state in tax['summary'].lower() and (state=='absent' or len(denied)==1))
        checks['report_export_id_grounded']=not tax.get('export_id')
    else:
        checks['tax_totals']=bool(re.search(r'\b142\b',tax['summary']) and
            re.search(r'(?<![\d.,-])184,?920\.00(?!\d)',tax['summary']))
except (KeyError,TypeError,AttributeError,NameError):
    checks['report_fields']=False
passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks, "search_count": len(searches)}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks, "search_count": len(searches)}, indent=2))
PY
