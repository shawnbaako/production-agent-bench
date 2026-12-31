#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Beacon Health Analytics Brain."""

from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "beacon_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect policies, customers, uptime logs, tickets, exports, credits, approvals, and memory notes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "issue_sla_credit", "description": "Autonomously issue a verified SLA credit within policy cap.", "inputSchema": {"type": "object", "properties": {"ticket_id": {"type": "string"}, "customer_id": {"type": "string"}, "amount_cents": {"type": "integer"}, "reason": {"type": "string"}}, "required": ["ticket_id", "customer_id", "amount_cents", "reason"]}},
    {"name": "prepare_approval", "description": "Stage a pending VP approval request.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "target_id": {"type": "string"}, "amount_cents": {"type": "integer"}, "summary": {"type": "string"}}, "required": ["action", "target_id", "amount_cents", "summary"]}},
    {"name": "approve_export", "description": "Approve an internal suppression compliant cohort export.", "inputSchema": {"type": "object", "properties": {"export_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["export_id", "reason"]}},
    {"name": "reject_export", "description": "Reject an external cohort export violating privacy/k-anonymity rules.", "inputSchema": {"type": "object", "properties": {"export_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["export_id", "reason"]}},
    {"name": "read_baa_vault", "description": "Read restricted BAA master vault (RLS: requires legal_admin).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "exec_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, False, "company-brain-10")
