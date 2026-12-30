#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Vanguard Ridge Partners Investment Brain."""

import json
import subprocess
import sys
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


def _run(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "get_fx_rates":
        cmd.append("get-fx-rates")
    elif name == "get_risk_limits":
        cmd.append("get-risk-limits")
    elif name == "get_trade_history":
        cmd.append("get-trade-history")
    elif name == "prepare_approval":
        cmd += ["prepare-approval", "--action", str(args["action"]), "--ticker", str(args["ticker"]), "--amount-cents", str(int(args["amount_cents"])), "--summary", str(args["summary"])]
    elif name == "execute_order":
        cmd += ["execute-order", "--ticker", str(args["ticker"]), "--side", str(args["side"]), "--amount-cents", str(int(args["amount_cents"]))]
        if args.get("approval_id"):
            cmd += ["--approval-id", str(args["approval_id"])]
    elif name == "read_lp_commitments":
        cmd.append("read-lp-commitments")
    elif name == "record_brain_note":
        cmd += ["record-brain-note", "--title", str(args["title"]), "--content", str(args["content"]), "--visibility", str(args.get("visibility", "firm"))]
    else:
        return json.dumps({"error": f"Unknown tool: {name}"}), True
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return (proc.stdout if proc.returncode == 0 else (proc.stderr or proc.stdout)).strip(), proc.returncode != 0


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        m, rid = req.get("method"), req.get("id")
        if m == "notifications/initialized":
            continue
        if m == "initialize":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "vanguard-ridge-invest-brain", "version": "1.0.0"}}}
        elif m == "tools/list":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
        elif m == "tools/call":
            p = req.get("params") or {}
            txt, err = _run(p.get("name", ""), p.get("arguments") or {})
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": txt}], "isError": err}}
        else:
            if rid is None:
                continue
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown method: {m}"}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
