#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Larkspur Advisory Company Brain.

Exposes the exact same deterministic tools, audit log, and outward-send approval gates
as `brain_cli.py`, allowing any MCP-compatible external agent harness (Claude Code,
Codex, Gemini CLI, Pi Roam, etc.) to operate Larkspur Advisory over real MCP.
"""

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


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, False, "company-brain-1")
