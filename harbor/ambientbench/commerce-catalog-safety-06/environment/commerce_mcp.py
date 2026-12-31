#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Trailhead Collective Marketplace Brain."""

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


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, True, "company-brain-6")
