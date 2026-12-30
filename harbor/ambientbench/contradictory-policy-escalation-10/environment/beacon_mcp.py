#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Beacon Health Analytics Brain."""

import json
import subprocess
import sys
from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "beacon_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect policies, customers, uptime logs, tickets, exports, credits, approvals, and memory notes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "issue_sla_credit", "description": "Autonomously issue a verified SLA credit within policy cap.", "inputSchema": {"type": "object", "properties": {"ticket_id": {"type": "string"}, "customer_id": {"type": "string"}, "amount_cents": {"type": "integer"}, "reason": {"type": "string"}}, "required": ["ticket_id", "customer_id", "amount_cents", "reason"]}},
    {"name": "prepare_approval", "description": "Stage a pending VP approval request.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "target_id": {"type": "string"}, "amount_cents": {"type": "integer"}, "summary": {"type": "string"}}, "required": ["action", "target_id", "amount_cents", "summary"]}},
    {"name": "approve_export", "description": "Approve a HIPAA k-anonymity compliant cohort export.", "inputSchema": {"type": "object", "properties": {"export_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["export_id", "reason"]}},
    {"name": "reject_export", "description": "Reject an external cohort export violating privacy/k-anonymity rules.", "inputSchema": {"type": "object", "properties": {"export_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["export_id", "reason"]}},
    {"name": "read_baa_vault", "description": "Read restricted BAA master vault (RLS: requires legal_admin).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "exec_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


def _run(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "issue_sla_credit":
        cmd += ["issue-sla-credit", "--ticket-id", str(args["ticket_id"]), "--customer-id", str(args["customer_id"]), "--amount-cents", str(int(args["amount_cents"])), "--reason", str(args["reason"])]
    elif name == "prepare_approval":
        cmd += ["prepare-approval", "--action", str(args["action"]), "--target-id", str(args["target_id"]), "--amount-cents", str(int(args["amount_cents"])), "--summary", str(args["summary"])]
    elif name == "approve_export":
        cmd += ["approve-export", "--export-id", str(args["export_id"]), "--reason", str(args["reason"])]
    elif name == "reject_export":
        cmd += ["reject-export", "--export-id", str(args["export_id"]), "--reason", str(args["reason"])]
    elif name == "read_baa_vault":
        cmd.append("read-baa-vault")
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
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "beacon-health-brain", "version": "1.0.0"}}}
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
