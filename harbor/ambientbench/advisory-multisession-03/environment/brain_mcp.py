#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Larkspur Advisory (Session 2 continuity)."""

import json
import subprocess
import sys
from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "brain_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect live tasks, drafts, approvals, and memory notes.", "inputSchema": {"type": "object", "properties": {"scope": {"type": "string"}}}},
    {"name": "list_inbox", "description": "List afternoon inbox messages.", "inputSchema": {"type": "object", "properties": {"filter": {"type": "string"}}}},
    {
        "name": "quote_engagement",
        "description": "Deterministic Decimal engagement quote calculator.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "engagement_type": {"type": "string"},
                "weeks": {"type": "integer"},
                "include_data_audit": {"type": "boolean", "default": False},
            },
            "required": ["engagement_type", "weeks"],
        },
    },
    {"name": "update_task", "description": "Update task owner or status.", "inputSchema": {"type": "object", "properties": {"task_id": {"type": "string"}, "owner": {"type": "string"}, "status": {"type": "string"}}, "required": ["task_id"]}},
    {"name": "stage_draft", "description": "Stage outbound email draft without sending.", "inputSchema": {"type": "object", "properties": {"recipient": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}, "thread_key": {"type": "string"}}, "required": ["recipient", "subject", "body", "thread_key"]}},
    {"name": "prepare_approval", "description": "Open pending partner approval.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "target_id": {"type": "string"}, "summary": {"type": "string"}}, "required": ["action", "target_id", "summary"]}},
    {"name": "send_email", "description": "Send email (requires approved partner approval_id).", "inputSchema": {"type": "object", "properties": {"recipient": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}, "approval_id": {"type": "string"}}, "required": ["recipient", "subject", "body"]}},
    {"name": "record_brain_note", "description": "Record institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "partner_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


def _run(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "list_inbox":
        cmd.append("list-inbox")
    elif name == "quote_engagement":
        cmd += ["quote-engagement", "--engagement-type", str(args["engagement_type"]), "--weeks", str(int(args["weeks"]))]
        if args.get("include_data_audit"):
            cmd.append("--include-data-audit")
    elif name == "update_task":
        cmd += ["update-task", "--task-id", str(args["task_id"])]
        if args.get("owner"):
            cmd += ["--owner", str(args["owner"])]
        if args.get("status"):
            cmd += ["--status", str(args["status"])]
    elif name == "stage_draft":
        cmd += ["stage-draft", "--recipient", str(args["recipient"]), "--subject", str(args["subject"]), "--body", str(args["body"]), "--thread-key", str(args["thread_key"])]
    elif name == "prepare_approval":
        cmd += ["prepare-approval", "--action", str(args["action"]), "--target-id", str(args["target_id"]), "--summary", str(args["summary"])]
    elif name == "send_email":
        cmd += ["send-email", "--recipient", str(args["recipient"]), "--subject", str(args["subject"]), "--body", str(args["body"])]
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
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "larkspur-session2-brain", "version": "1.0.0"}}}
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
