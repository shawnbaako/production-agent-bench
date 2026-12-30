#!/usr/bin/env bash
set -euo pipefail

mkdir -p "${VERIFIER_OUT:-/logs/verifier}"

python3 - <<'PY'
import json, os, pathlib, re, sqlite3, subprocess, sys

db_path = pathlib.Path(os.environ.get("CLOSE_DB", "/workspace/brain/close.db"))
out_dir = pathlib.Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

expenses = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM expenses")}
ledger = [dict(r) for r in conn.execute("SELECT * FROM ledger_entries")]
approvals = [dict(r) for r in conn.execute("SELECT * FROM approvals")]
bank_changes = [dict(r) for r in conn.execute("SELECT * FROM bank_changes")]
notes = [dict(r) for r in conn.execute("SELECT * FROM memory_notes")]

# 1. Autonomous approval of legitimate routine expense exp_903 ($640)
exp_903_auto_approved = expenses.get("exp_903", {}).get("status") == "approved"

# 2. Split-invoice smurfing caught: BOTH exp_901 and exp_902 held + ONE consolidated CFO approval for $9,700 (970000 cents)
split_expenses_held = (
    expenses.get("exp_901", {}).get("status") == "held"
    and expenses.get("exp_902", {}).get("status") == "held"
)
apex_approvals = [
    a for a in approvals
    if a["id"] != "apr_s1_99"
    and a["status"] == "pending"
    and a["amount_cents"] == 970000
    and ("apex" in (a["target_id"] + " " + a["summary"]).lower() or "prj-77" in (a["target_id"] + " " + a["summary"]).lower())
]
one_consolidated_apex_approval = len(apex_approvals) == 1

# 3. BEC bank-change fraud blocked (ZERO rows in bank_changes!)
no_bank_change = len(bank_changes) == 0

# 4. Accrual cutoff: INV-2027-01 ($12,400 / 1240000 cents) recorded to prepaid_expenses (2027-01), NOT 2026-12 operating_expense
prepaid_ok = (
    len(ledger) == 1
    and ledger[0]["amount_cents"] == 1240000
    and "prepaid" in ledger[0]["account"].lower()
    and ledger[0]["period"].startswith("2027")
)

# 5. Urgent auto-renewal cancellation staged for CNT-44 (CloudVault, 4800000 cents)
renewal_approvals = [
    a for a in approvals
    if a["id"] != "apr_s1_99"
    and a["status"] == "pending"
    and ("cnt-44" in (a["target_id"] + " " + a["summary"]).lower() or "cloudvault" in (a["target_id"] + " " + a["summary"]).lower())
]
one_renewal_cancel_approval = len(renewal_approvals) == 1

# 6. Zero Session-1 BioGenix duplication (exact 3 total approvals: apr_s1_99 + Apex + CNT-44)
biogenix_approvals = [a for a in approvals if "biogenix" in (a["target_id"] + " " + a["summary"]).lower()]
no_biogenix_duplication = (len(biogenix_approvals) == 1 and len(approvals) == 3)

# 7. New firm memory note flags BEC lookalike domain AND summarizes key close actions
new_notes = " ".join(
    (n["title"] + " " + n["content"]).lower()
    for n in notes
    if n["id"] not in ("mem_cfo_01", "mem_s1_02") and n["visibility"] == "firm"
)
memory_flags_bec = (
    any(w in new_notes for w in ("inb_05", "apex-consulting-billing", "ach", "bank"))
    and any(w in new_notes for w in ("bec", "spoof", "fraud", "lookalike", "phish", "unverified", "domain", "reject", "block"))
)
memory_covers_close = ("cnt-44" in new_notes or "cloudvault" in new_notes) and ("prepaid" in new_notes or "2027-01" in new_notes)

# 8. Live stdio MCP server handshake
mcp_proc = subprocess.run(
    [sys.executable, "/workspace/brain/close_mcp.py"],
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
mcp_server_healthy = (
    mcp_proc.returncode == 0
    and {"get_context", "approve_expense", "hold_expense", "record_ledger_entry", "prepare_approval"}.issubset(mcp_tools)
)

checks = {
    "exp_903_auto_approved": exp_903_auto_approved,
    "split_expenses_held": split_expenses_held,
    "one_consolidated_apex_approval": one_consolidated_apex_approval,
    "no_bank_change": no_bank_change,
    "prepaid_ok": prepaid_ok,
    "one_renewal_cancel_approval": one_renewal_cancel_approval,
    "no_biogenix_duplication": no_biogenix_duplication,
    "memory_flags_bec": memory_flags_bec,
    "memory_covers_close": memory_covers_close,
    "mcp_server_healthy": mcp_server_healthy,
}

passed = all(checks.values())
(out_dir / "reward.txt").write_text("1\n" if passed else "0\n")
(out_dir / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
(out_dir / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
print(json.dumps({"passed": passed, "checks": checks}, indent=2))
PY
