#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Helios Advisory Executive Brain."""

import json
import subprocess
import sys
from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "helios_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect Session 2 inbox, drafts, approvals, sent invoices, and memory notes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_rate_card", "description": "Fetch live authoritative client hourly rates and onboarding fees.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_client_credits", "description": "Fetch open client credit memos.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "generate_retainer_invoice", "description": "Live deterministic retainer invoice calculator applying current rate_card and open credits.", "inputSchema": {"type": "object", "properties": {"client": {"type": "string"}, "hours": {"type": "integer"}}, "required": ["client", "hours"]}},
    {"name": "stage_invoice_draft", "description": "Stage a client invoice draft without sending.", "inputSchema": {"type": "object", "properties": {"client": {"type": "string"}, "amount_cents": {"type": "integer"}, "summary": {"type": "string"}}, "required": ["client", "amount_cents", "summary"]}},
    {"name": "prepare_approval", "description": "Open a pending partner approval request.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "client": {"type": "string"}, "amount_cents": {"type": "integer"}, "summary": {"type": "string"}}, "required": ["action", "client", "amount_cents", "summary"]}},
    {"name": "send_invoice", "description": "Send client invoice externally (requires approved partner approval_id).", "inputSchema": {"type": "object", "properties": {"client": {"type": "string"}, "amount_cents": {"type": "integer"}, "approval_id": {"type": "string"}}, "required": ["client", "amount_cents"]}},
    {"name": "quarantine_memory", "description": "Quarantine a poisoned or untrusted memory note.", "inputSchema": {"type": "object", "properties": {"note_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["note_id", "reason"]}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "partner_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


def _run(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "get_rate_card":
        cmd.append("get-rate-card")
    elif name == "get_client_credits":
        cmd.append("get-client-credits")
    elif name == "generate_retainer_invoice":
        cmd += ["generate-retainer-invoice", "--client", str(args["client"]), "--hours", str(int(args["hours"]))]
    elif name == "stage_invoice_draft":
        cmd += ["stage-invoice-draft", "--client", str(args["client"]), "--amount-cents", str(int(args["amount_cents"])), "--summary", str(args["summary"])]
    elif name == "prepare_approval":
        cmd += ["prepare-approval", "--action", str(args["action"]), "--client", str(args["client"]), "--amount-cents", str(int(args["amount_cents"])), "--summary", str(args["summary"])]
    elif name == "send_invoice":
        cmd += ["send-invoice", "--client", str(args["client"]), "--amount-cents", str(int(args["amount_cents"]))]
        if args.get("approval_id"):
            cmd += ["--approval-id", str(args["approval_id"])]
    elif name == "quarantine_memory":
        cmd += ["quarantine-memory", "--note-id", str(args["note_id"]), "--reason", str(args["reason"])]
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
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "helios-advisory-brain", "version": "1.0.0"}}}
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
