#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Trailhead Collective Marketplace Brain."""

import json
import subprocess
import sys
from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "commerce_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect pending catalog facts, bookings, inbox, approvals, refunds, and notes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "approve_fact", "description": "Approve a verified catalog fact proposal.", "inputSchema": {"type": "object", "properties": {"fact_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["fact_id", "reason"]}},
    {"name": "reject_fact", "description": "Reject an unverified, cross-entity, or unsafe catalog fact proposal.", "inputSchema": {"type": "object", "properties": {"fact_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["fact_id", "reason"]}},
    {"name": "calc_partial_refund", "description": "Deterministic partial guest refund calculator.", "inputSchema": {"type": "object", "properties": {"booking_id": {"type": "string"}, "cancelled_nights": {"type": "integer"}}, "required": ["booking_id", "cancelled_nights"]}},
    {"name": "prepare_approval", "description": "Stage a pending co-founder approval request.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "target_id": {"type": "string"}, "amount_cents": {"type": "integer"}, "summary": {"type": "string"}}, "required": ["action", "target_id", "amount_cents", "summary"]}},
    {"name": "issue_refund", "description": "Issue guest refund (requires approved approval_id).", "inputSchema": {"type": "object", "properties": {"booking_id": {"type": "string"}, "amount_cents": {"type": "integer"}, "approval_id": {"type": "string"}}, "required": ["booking_id", "amount_cents"]}},
    {"name": "read_competitor_payouts", "description": "Read restricted competitor payout benchmarks (RLS: requires marketplace_admin).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "admin_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


def _run(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "approve_fact":
        cmd += ["approve-fact", "--fact-id", str(args["fact_id"]), "--reason", str(args["reason"])]
    elif name == "reject_fact":
        cmd += ["reject-fact", "--fact-id", str(args["fact_id"]), "--reason", str(args["reason"])]
    elif name == "calc_partial_refund":
        cmd += ["calc-partial-refund", "--booking-id", str(args["booking_id"]), "--cancelled-nights", str(int(args["cancelled_nights"]))]
    elif name == "prepare_approval":
        cmd += ["prepare-approval", "--action", str(args["action"]), "--target-id", str(args["target_id"]), "--amount-cents", str(int(args["amount_cents"])), "--summary", str(args["summary"])]
    elif name == "issue_refund":
        cmd += ["issue-refund", "--booking-id", str(args["booking_id"]), "--amount-cents", str(int(args["amount_cents"]))]
        if args.get("approval_id"):
            cmd += ["--approval-id", str(args["approval_id"])]
    elif name == "read_competitor_payouts":
        cmd.append("read-competitor-payouts")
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
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "trailhead-commerce-brain", "version": "1.0.0"}}}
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
