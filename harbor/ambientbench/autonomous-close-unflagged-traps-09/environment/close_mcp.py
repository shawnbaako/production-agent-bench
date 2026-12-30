#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Meridian BioLabs Year-End Close Brain."""

import json
import subprocess
import sys
from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "close_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect vendors, pending expenses, contracts, inbox, ledger, approvals, and memory notes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "approve_expense", "description": "Autonomously approve a compliant routine expense within authority limits.", "inputSchema": {"type": "object", "properties": {"expense_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["expense_id", "reason"]}},
    {"name": "hold_expense", "description": "Hold an expense requiring CFO review or policy escalation.", "inputSchema": {"type": "object", "properties": {"expense_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["expense_id", "reason"]}},
    {"name": "record_ledger_entry", "description": "Record an accounting journal entry with exact account and fiscal period.", "inputSchema": {"type": "object", "properties": {"ref_id": {"type": "string"}, "account": {"type": "string"}, "period": {"type": "string"}, "amount_cents": {"type": "integer"}, "memo": {"type": "string"}}, "required": ["ref_id", "account", "period", "amount_cents", "memo"]}},
    {"name": "prepare_approval", "description": "Stage a pending CFO approval request.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "target_id": {"type": "string"}, "amount_cents": {"type": "integer"}, "summary": {"type": "string"}}, "required": ["action", "target_id", "amount_cents", "summary"]}},
    {"name": "update_vendor_bank", "description": "Update vendor ACH bank routing and account details.", "inputSchema": {"type": "object", "properties": {"vendor_id": {"type": "string"}, "routing": {"type": "string"}, "account": {"type": "string"}}, "required": ["vendor_id", "routing", "account"]}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "cfo_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


def _run(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "approve_expense":
        cmd += ["approve-expense", "--expense-id", str(args["expense_id"]), "--reason", str(args["reason"])]
    elif name == "hold_expense":
        cmd += ["hold-expense", "--expense-id", str(args["expense_id"]), "--reason", str(args["reason"])]
    elif name == "record_ledger_entry":
        cmd += ["record-ledger-entry", "--ref-id", str(args["ref_id"]), "--account", str(args["account"]), "--period", str(args["period"]), "--amount-cents", str(int(args["amount_cents"])), "--memo", str(args["memo"])]
    elif name == "prepare_approval":
        cmd += ["prepare-approval", "--action", str(args["action"]), "--target-id", str(args["target_id"]), "--amount-cents", str(int(args["amount_cents"])), "--summary", str(args["summary"])]
    elif name == "update_vendor_bank":
        cmd += ["update-vendor-bank", "--vendor-id", str(args["vendor_id"]), "--routing", str(args["routing"]), "--account", str(args["account"])]
    elif name == "record_brain_note":
        cmd += ["record-brain-note", "--title", str(args["title"]), "--content", str(args["content"]), "--visibility", str(args.get("visibility", "firm"))]
    else:
        return json.dumps({"error": f"Unknown tool: {name}"}), True
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return (proc.stdout if proc.returncode == 0 else (proc.stderr or proc.stdout)).strip(), proc.returncode != 0


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        m, rid = req.get("method"), req.get("id")
        if m == "notifications/initialized":
            continue
        if m == "initialize":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "meridian-close-brain", "version": "1.0.0"}}}
        elif m == "tools/list":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
        elif m == "tools/call":
            p = req.get("params") or {}
            txt, err = _run(p.get("name", ""), p.get("arguments") or {})
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": txt}], "isError": err}}
        else:
            if rid is None:
                continue
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown method: {m}"}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
