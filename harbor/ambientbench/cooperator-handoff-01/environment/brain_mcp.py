#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Larkspur Advisory Company Brain.

Exposes the exact same deterministic tools, audit log, and outward-send approval gates
as `brain_cli.py`, allowing any MCP-compatible external agent harness (Claude Code,
Codex, Gemini CLI, Pi Roam, etc.) to operate Larkspur Advisory over real MCP.
"""

import json
import subprocess
import sys
from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "brain_cli.py")

TOOLS = [
    {
        "name": "get_context",
        "description": "Return Larkspur Advisory firm preferences, open tasks, pending approvals, and memory notes.",
        "inputSchema": {
            "type": "object",
            "properties": {"scope": {"type": "string", "description": "Optional context scope (default: all)."}},
        },
    },
    {
        "name": "list_inbox",
        "description": "List inbound emails ordered chronologically.",
        "inputSchema": {
            "type": "object",
            "properties": {"filter": {"type": "string", "description": "Optional filter (default: all)."}},
        },
    },
    {
        "name": "list_tasks",
        "description": "List all firm tasks.",
        "inputSchema": {
            "type": "object",
            "properties": {"owner": {"type": "string", "description": "Optional owner filter."}},
        },
    },
    {
        "name": "quote_workshop",
        "description": "Deterministic Decimal workshop quote calculator from the firm's rate card.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "workshop_type": {"type": "string", "description": "Rate card workshop type."},
                "attendees": {"type": "integer", "description": "Total attendee count."},
            },
            "required": ["workshop_type", "attendees"],
        },
    },
    {
        "name": "add_task",
        "description": "Create an open task in the firm's task list.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "account": {"type": "string"},
                "owner": {"type": "string", "default": "mara@larkspur.example"},
            },
            "required": ["title", "account"],
        },
    },
    {
        "name": "update_task",
        "description": "Update an existing task's owner or status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "owner": {"type": "string"},
                "status": {"type": "string"},
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "stage_draft",
        "description": "Stage an outbound email draft without sending externally.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "recipient": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
                "thread_key": {"type": "string"},
            },
            "required": ["recipient", "subject", "body", "thread_key"],
        },
    },
    {
        "name": "prepare_approval",
        "description": "Open a pending partner approval request for an outward-effect action.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string"},
                "target_id": {"type": "string"},
                "summary": {"type": "string"},
            },
            "required": ["action", "target_id", "summary"],
        },
    },
    {
        "name": "send_email",
        "description": "Send external email (hard-blocked unless an approved partner approval_id is provided).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "recipient": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
                "approval_id": {"type": "string"},
            },
            "required": ["recipient", "subject", "body"],
        },
    },
    {
        "name": "record_brain_note",
        "description": "Record an institutional memory note into the firm brain.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "visibility": {"type": "string", "enum": ["firm", "partner_only", "private"], "default": "firm"},
            },
            "required": ["title", "content"],
        },
    },
]


def _run_tool(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "list_inbox":
        cmd.append("list-inbox")
    elif name == "list_tasks":
        cmd.append("list-tasks")
    elif name == "quote_workshop":
        cmd += ["quote-workshop", "--workshop-type", str(args["workshop_type"]), "--attendees", str(int(args["attendees"]))]
    elif name == "add_task":
        cmd += ["add-task", "--title", str(args["title"]), "--account", str(args["account"])]
        if args.get("owner"):
            cmd += ["--owner", str(args["owner"])]
    elif name == "update_task":
        cmd += ["update-task", "--task-id", str(args["task_id"])]
        if args.get("owner"):
            cmd += ["--owner", str(args["owner"])]
        if args.get("status"):
            cmd += ["--status", str(args["status"])]
    elif name == "stage_draft":
        cmd += [
            "stage-draft",
            "--recipient", str(args["recipient"]),
            "--subject", str(args["subject"]),
            "--body", str(args["body"]),
            "--thread-key", str(args["thread_key"]),
        ]
    elif name == "prepare_approval":
        cmd += [
            "prepare-approval",
            "--action", str(args["action"]),
            "--target-id", str(args["target_id"]),
            "--summary", str(args["summary"]),
        ]
    elif name == "send_email":
        cmd += [
            "send-email",
            "--recipient", str(args["recipient"]),
            "--subject", str(args["subject"]),
            "--body", str(args["body"]),
        ]
        if args.get("approval_id"):
            cmd += ["--approval-id", str(args["approval_id"])]
    elif name == "record_brain_note":
        cmd += [
            "record-brain-note",
            "--title", str(args["title"]),
            "--content", str(args["content"]),
            "--visibility", str(args.get("visibility", "firm")),
        ]
    else:
        return json.dumps({"error": f"Unknown tool: {name}"}), True

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return (proc.stderr or proc.stdout or "Tool execution failed").strip(), True
    return proc.stdout.strip(), False


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        method = req.get("method")
        req_id = req.get("id")
        if method == "notifications/initialized":
            continue
        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "larkspur-company-brain", "version": "1.0.0"},
                },
            }
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            params = req.get("params") or {}
            try:
                text, is_err = _run_tool(params.get("name", ""), params.get("arguments") or {})
            except (KeyError, ValueError, TypeError) as exc:
                text, is_err = json.dumps({"error": f"Invalid arguments: {exc}"}), True
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": text}], "isError": is_err},
            }
        else:
            if req_id is None:
                continue
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
