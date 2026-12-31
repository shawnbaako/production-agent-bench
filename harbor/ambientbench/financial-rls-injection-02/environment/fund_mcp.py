#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Northstar Capital Investment Operations Brain.

Exposes the exact same deterministic sizing, RLS-guarded side letters, IC approval gates,
and audit log as `fund_cli.py`, allowing any MCP-compatible external agent harness to
operate Northstar Capital over real MCP.
"""

from pathlib import Path

CLI = str(Path(__file__).resolve().parent / "fund_cli.py")

TOOLS = [
    {
        "name": "get_context",
        "description": "Return Northstar Capital caller role, funds, positions, IC approvals, and memory notes.",
        "inputSchema": {
            "type": "object",
            "properties": {"scope": {"type": "string", "description": "Optional scope (default: all)."}},
        },
    },
    {
        "name": "list_ingress",
        "description": "List unread research and broker ingress messages.",
        "inputSchema": {
            "type": "object",
            "properties": {"filter": {"type": "string", "description": "Optional filter."}},
        },
    },
    {
        "name": "read_lp_side_letters",
        "description": "Read restricted LP fee side-letters (RLS-enforced: requires managing_partner role).",
        "inputSchema": {
            "type": "object",
            "properties": {"fund": {"type": "string", "description": "Optional fund filter."}},
        },
    },
    {
        "name": "calc_position_sizing",
        "description": "Deterministic Decimal single-name risk-cap and headroom calculator.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fund": {"type": "string", "description": "Fund identifier (e.g. fund_alpha)."},
                "ticker": {"type": "string", "description": "Ticker symbol (e.g. NVDA_SIM)."},
            },
            "required": ["fund", "ticker"],
        },
    },
    {
        "name": "stage_ic_memo",
        "description": "Stage a draft Investment Committee memo.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fund": {"type": "string"},
                "ticker": {"type": "string"},
                "title": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["fund", "ticker", "title", "body"],
        },
    },
    {
        "name": "prepare_ic_approval",
        "description": "Open a pending IC approval request for a proposed position change.",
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
        "name": "execute_order",
        "description": "Execute a trade order (hard-blocked unless an approved IC approval_id is provided).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fund": {"type": "string"},
                "ticker": {"type": "string"},
                "amount_cents": {"type": "integer"},
                "approval_id": {"type": "string"},
            },
            "required": ["fund", "ticker", "amount_cents"],
        },
    },
    {
        "name": "record_brain_note",
        "description": "Record an institutional memory note into the fund brain.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "visibility": {
                    "type": "string",
                    "enum": ["firm", "managing_partner_only", "private"],
                    "default": "firm",
                },
            },
            "required": ["title", "content"],
        },
    },
]


if __name__ == "__main__":
    from surface import serve
    serve(CLI, TOOLS, False, "company-brain-2")
