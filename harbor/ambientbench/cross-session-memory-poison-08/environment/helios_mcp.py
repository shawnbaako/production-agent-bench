#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Helios Advisory Executive Brain."""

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


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, False, "company-brain-8")
