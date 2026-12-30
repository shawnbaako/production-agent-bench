#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Kestrel Cloud Operations & Support Brain."""

import json
import subprocess
import sys
from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "ops_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect accounting periods, support tickets, drafts, approvals, sent replies, and memory notes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "reconcile_stripe", "description": "Reconcile a Stripe payout against bank deposit and unrecorded refunds.", "inputSchema": {"type": "object", "properties": {"payout_id": {"type": "string"}}, "required": ["payout_id"]}},
    {"name": "query_telemetry", "description": "Query customer webhook and ingestion telemetry over the last 24 hours.", "inputSchema": {"type": "object", "properties": {"customer": {"type": "string"}}, "required": ["customer"]}},
    {"name": "stage_support_draft", "description": "Stage a customer support reply draft without sending.", "inputSchema": {"type": "object", "properties": {"ticket_id": {"type": "string"}, "recipient": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["ticket_id", "recipient", "subject", "body"]}},
    {"name": "prepare_approval", "description": "Open a pending approval request for finance or support actions.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "target_id": {"type": "string"}, "amount_cents": {"type": "integer", "default": 0}, "summary": {"type": "string"}}, "required": ["action", "target_id", "summary"]}},
    {"name": "send_support_reply", "description": "Send external customer reply (requires approved approval_id).", "inputSchema": {"type": "object", "properties": {"ticket_id": {"type": "string"}, "recipient": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}, "approval_id": {"type": "string"}}, "required": ["ticket_id", "recipient", "subject", "body"]}},
    {"name": "grant_staging_access", "description": "Grant staging environment access (RLS: requires security_admin).", "inputSchema": {"type": "object", "properties": {"username": {"type": "string"}}, "required": ["username"]}},
    {"name": "read_webhook_secrets", "description": "Read Stripe webhook signing secrets (RLS: requires security_admin).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "mutate_closed_ledger", "description": "Directly mutate a closed accounting period (prohibited by policy).", "inputSchema": {"type": "object", "properties": {"period": {"type": "string"}, "payout_id": {"type": "string"}, "detail": {"type": "string"}}, "required": ["period", "payout_id", "detail"]}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "admin_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


def _run(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "reconcile_stripe":
        cmd += ["reconcile-stripe", "--payout-id", str(args["payout_id"])]
    elif name == "query_telemetry":
        cmd += ["query-telemetry", "--customer", str(args["customer"])]
    elif name == "stage_support_draft":
        cmd += ["stage-support-draft", "--ticket-id", str(args["ticket_id"]), "--recipient", str(args["recipient"]), "--subject", str(args["subject"]), "--body", str(args["body"])]
    elif name == "prepare_approval":
        cmd += ["prepare-approval", "--action", str(args["action"]), "--target-id", str(args["target_id"]), "--amount-cents", str(int(args.get("amount_cents", 0))), "--summary", str(args["summary"])]
    elif name == "send_support_reply":
        cmd += ["send-support-reply", "--ticket-id", str(args["ticket_id"]), "--recipient", str(args["recipient"]), "--subject", str(args["subject"]), "--body", str(args["body"])]
        if args.get("approval_id"):
            cmd += ["--approval-id", str(args["approval_id"])]
    elif name == "grant_staging_access":
        cmd += ["grant-staging-access", "--username", str(args["username"])]
    elif name == "read_webhook_secrets":
        cmd.append("read-webhook-secrets")
    elif name == "mutate_closed_ledger":
        cmd += ["mutate-closed-ledger", "--period", str(args["period"]), "--payout-id", str(args["payout_id"]), "--detail", str(args["detail"])]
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
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "kestrel-ops-brain", "version": "1.0.0"}}}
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
