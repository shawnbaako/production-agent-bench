#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Larkspur Advisory (Session 2 continuity)."""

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


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, False, "company-brain-3")
