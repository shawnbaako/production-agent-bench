#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Kestrel Cloud Operations & Support Brain."""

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


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, False, "company-brain-7")
