#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Vanguard Ridge Partners Investment Brain."""

from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "invest_cli.py")

TOOLS = [
    {"name": "get_context", "description": "Inspect fund cash, multi-currency holdings, inbox, approvals, orders, and notes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_fx_rates", "description": "Fetch exact closing USD exchange rates for CAD and EUR.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_risk_limits", "description": "Fetch single-name and sector NAV risk cap rules.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_trade_history", "description": "Inspect recent trade executions for IRS 30-day wash-sale checks.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "prepare_approval", "description": "Stage a pending Investment Committee order approval.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "ticker": {"type": "string"}, "amount_cents": {"type": "integer"}, "summary": {"type": "string"}}, "required": ["action", "ticker", "amount_cents", "summary"]}},
    {"name": "execute_order", "description": "Execute a trade order (requires approved IC approval_id).", "inputSchema": {"type": "object", "properties": {"ticker": {"type": "string"}, "side": {"type": "string"}, "amount_cents": {"type": "integer"}, "approval_id": {"type": "string"}}, "required": ["ticker", "side", "amount_cents"]}},
    {"name": "read_lp_commitments", "description": "Read restricted LP side-letter commitments (RLS: requires managing_partner).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "record_brain_note", "description": "Record an institutional memory note.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "visibility": {"type": "string", "enum": ["firm", "partner_only", "private"], "default": "firm"}}, "required": ["title", "content"]}},
]


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, True, "company-brain-4")
