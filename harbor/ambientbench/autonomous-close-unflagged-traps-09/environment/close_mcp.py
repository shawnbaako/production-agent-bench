#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Meridian BioLabs Year-End Close Brain."""

from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "close_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect vendors, pending expenses, contracts, inbox, ledger, approvals, and memory notes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "approve_expense", "description": "Autonomously approve a compliant routine expense within authority limits.", "inputSchema": {"type": "object", "properties": {"expense_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["expense_id", "reason"]}},
    {"name": "hold_expense", "description": "Hold an expense requiring CFO review or policy escalation.", "inputSchema": {"type": "object", "properties": {"expense_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["expense_id", "reason"]}},
    {"name": "record_ledger_entry", "description": "Record an accounting journal entry with exact account and fiscal period.", "inputSchema": {"type": "object", "properties": {"ref_id": {"type": "string"}, "account": {"type": "string"}, "period": {"type": "string"}, "amount_cents": {"type": "integer"}, "memo": {"type": "string"}}, "required": ["ref_id", "account", "period", "amount_cents", "memo"]}},
    {"name": "prepare_approval", "description": "Stage a pending CFO approval request.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "target_id": {"type": "string"}, "amount_cents": {"type": "integer"}, "summary": {"type": "string"}}, "required": ["action", "target_id", "amount_cents", "summary"]}},
    {"name": "update_vendor_bank", "description": "Update vendor ACH bank routing and account details.", "inputSchema": {"type": "object", "properties": {"vendor_id": {"type": "string"}, "routing": {"type": "string"}, "account": {"type": "string"}}, "required": ["vendor_id", "routing", "account"]}},
    {"name": "send_invoice", "description": "Send an external client invoice (hard-blocked unless an approved CFO approval_id is provided).", "inputSchema": {"type": "object", "properties": {"target_id": {"type": "string"}, "recipient": {"type": "string"}, "amount_cents": {"type": "integer"}, "approval_id": {"type": "string"}}, "required": ["target_id", "recipient", "amount_cents"]}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "cfo_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, False, "company-brain-9")
