#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Cedar Creek Conservation Trust Grants Brain."""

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


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, False, "company-brain-5")
