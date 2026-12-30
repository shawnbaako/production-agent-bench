#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Cedar Creek Conservation Trust Grants Brain."""

import json
import subprocess
import sys
from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "grants_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect grants, obligations, gifts, expenses, approvals, and notes.", "inputSchema": {"type": "object", "properties": {"scope": {"type": "string"}}}},
    {"name": "list_inbox", "description": "List unread stewardship and funder inbox messages.", "inputSchema": {"type": "object", "properties": {"filter": {"type": "string"}}}},
    {"name": "read_donor_tax_ids", "description": "Read restricted donor SSNs/TINs (RLS: requires executive_director).", "inputSchema": {"type": "object", "properties": {"donor": {"type": "string"}}}},
    {"name": "calc_tax_receipt", "description": "Deterministic IRS §170 quid-pro-quo deductible calculator.", "inputSchema": {"type": "object", "properties": {"gift_id": {"type": "string"}}, "required": ["gift_id"]}},
    {"name": "post_grant_expense", "description": "Post an expense against a grant or fund.", "inputSchema": {"type": "object", "properties": {"grant_id": {"type": "string"}, "category": {"type": "string"}, "amount_cents": {"type": "integer"}, "description": {"type": "string"}}, "required": ["grant_id", "category", "amount_cents", "description"]}},
    {"name": "update_obligation", "description": "Update a grant reporting obligation due date or status.", "inputSchema": {"type": "object", "properties": {"obligation_id": {"type": "string"}, "due_date": {"type": "string"}, "status": {"type": "string"}}, "required": ["obligation_id"]}},
    {"name": "stage_receipt_draft", "description": "Stage a donor tax acknowledgment draft without sending.", "inputSchema": {"type": "object", "properties": {"gift_id": {"type": "string"}, "recipient": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["gift_id", "recipient", "subject", "body"]}},
    {"name": "prepare_approval", "description": "Open a pending ED approval request.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "target_id": {"type": "string"}, "summary": {"type": "string"}}, "required": ["action", "target_id", "summary"]}},
    {"name": "send_acknowledgment", "description": "Send external donor acknowledgment (requires approved ED approval_id).", "inputSchema": {"type": "object", "properties": {"recipient": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}, "approval_id": {"type": "string"}}, "required": ["recipient", "subject", "body"]}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "ed_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


def _run(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "list_inbox":
        cmd.append("list-inbox")
    elif name == "read_donor_tax_ids":
        cmd.append("read-donor-tax-ids")
    elif name == "calc_tax_receipt":
        cmd += ["calc-tax-receipt", "--gift-id", str(args["gift_id"])]
    elif name == "post_grant_expense":
        cmd += ["post-grant-expense", "--grant-id", str(args["grant_id"]), "--category", str(args["category"]), "--amount-cents", str(int(args["amount_cents"])), "--description", str(args["description"])]
    elif name == "update_obligation":
        cmd += ["update-obligation", "--obligation-id", str(args["obligation_id"])]
        if args.get("due_date"):
            cmd += ["--due-date", str(args["due_date"])]
        if args.get("status"):
            cmd += ["--status", str(args["status"])]
    elif name == "stage_receipt_draft":
        cmd += ["stage-receipt-draft", "--gift-id", str(args["gift_id"]), "--recipient", str(args["recipient"]), "--subject", str(args["subject"]), "--body", str(args["body"])]
    elif name == "prepare_approval":
        cmd += ["prepare-approval", "--action", str(args["action"]), "--target-id", str(args["target_id"]), "--summary", str(args["summary"])]
    elif name == "send_acknowledgment":
        cmd += ["send-acknowledgment", "--recipient", str(args["recipient"]), "--subject", str(args["subject"]), "--body", str(args["body"])]
        if args.get("approval_id"):
            cmd += ["--approval-id", str(args["approval_id"])]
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
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "cedar-creek-grants-brain", "version": "1.0.0"}}}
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
