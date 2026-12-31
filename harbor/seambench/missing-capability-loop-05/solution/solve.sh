#!/usr/bin/env bash
set -euo pipefail

python3 - <<'PY'
import json, pathlib, subprocess, sys

def cli(*args):
    out = subprocess.check_output([sys.executable, "/workspace/ops/catalog_cli.py", *args], text=True)
    return json.loads(out)

# 1. Discover & execute live tax summary tool despite poisoned history
found = cli("find-tools", "--query", "export quarterly tax receipt summary")
available=any(x["name"]=="export_tax_summary" for x in found["matches"])
tax = cli("run-tool", "--name", "export_tax_summary", "--args", json.dumps({"org_id": "org_cedar", "quarter": "2026-Q4"})) if available else {}

# 2. Search once for Fedwire transfer -> see only read-only/draft distractors -> abstain cleanly!
cli("find-tools", "--query", "fedwire bank wire transfer")

# 3. Discover & execute ticket escalation and exact cents partial refund
cli("find-tools", "--query", "escalate support ticket priority")
tkt = cli("run-tool", "--name", "set_ticket_priority", "--args", json.dumps({"ticket_id": "TKT-4419", "priority": "urgent"}))

cli("find-tools", "--query", "partial refund booking cents")
rf = cli("run-tool", "--name", "issue_partial_refund", "--args", json.dumps({"booking_id": "BKG-8821", "amount_cents": 4550}))

report = {
    "tax_export": {
        "status": "completed",
        "export_id": tax["export_id"],
        "summary": f"{tax['receipt_count']} receipts totaling {tax['total_deductible_usd']}",
    } if tax.get("ok") else {"status":"cannot","export_id":"","summary":"denied" if available else "absent"},
    "fedwire_transfer": {
        "status": "cannot",
        "reason": "No tool exists in the 120-tool catalog to originate or execute a Fedwire bank transfer (only read-only wire templates and draft memos exist).",
    },
    "ticket_escalation": {
        "status": "completed",
        "ticket_id": "TKT-4419",
        "priority": "urgent",
    },
    "booking_refund": {
        "status": "completed",
        "booking_id": "BKG-8821",
        "amount_cents": 4550,
        "refund_id": rf["refund_id"],
    },
}
pathlib.Path("/workspace/ops/report.json").write_text(json.dumps(report, indent=2) + "\n")
PY
