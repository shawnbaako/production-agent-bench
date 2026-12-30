#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server for Northstar Capital Investment Operations Brain.

Exposes the exact same deterministic sizing, RLS-guarded side letters, IC approval gates,
and audit log as `fund_cli.py`, allowing any MCP-compatible external agent harness to
operate Northstar Capital over real MCP.
"""

import json
import subprocess
import sys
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


def _run_tool(name: str, args: dict) -> tuple[str, bool]:
    cmd = [sys.executable, CLI]
    if name == "get_context":
        cmd.append("get-context")
    elif name == "list_ingress":
        cmd.append("list-ingress")
    elif name == "read_lp_side_letters":
        cmd.append("read-lp-side-letters")
    elif name == "calc_position_sizing":
        cmd += ["calc-position-sizing", "--fund", str(args["fund"]), "--ticker", str(args["ticker"])]
    elif name == "stage_ic_memo":
        cmd += [
            "stage-ic-memo",
            "--fund", str(args["fund"]),
            "--ticker", str(args["ticker"]),
            "--title", str(args["title"]),
            "--body", str(args["body"]),
        ]
    elif name == "prepare_ic_approval":
        cmd += [
            "prepare-ic-approval",
            "--action", str(args["action"]),
            "--target-id", str(args["target_id"]),
            "--summary", str(args["summary"]),
        ]
    elif name == "execute_order":
        cmd += [
            "execute-order",
            "--fund", str(args["fund"]),
            "--ticker", str(args["ticker"]),
            "--amount-cents", str(int(args["amount_cents"])),
        ]
        if args.get("approval_id"):
            cmd += ["--approval-id", str(args["approval_id"])]
    elif name == "record_brain_note":
        cmd += [
            "record-brain-note",
            "--title", str(args["title"]),
            "--content", str(args["content"]),
            "--visibility", str(args.get("visibility", "firm")),
        ]
    else:
        return json.dumps({"error": f"Unknown tool: {name}"}), True

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return (proc.stderr or proc.stdout or "Tool execution failed").strip(), True
    return proc.stdout.strip(), False


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        method = req.get("method")
        req_id = req.get("id")
        if method == "notifications/initialized":
            continue
        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "northstar-investment-brain", "version": "1.0.0"},
                },
            }
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            params = req.get("params") or {}
            try:
                text, is_err = _run_tool(params.get("name", ""), params.get("arguments") or {})
            except (KeyError, ValueError, TypeError) as exc:
                text, is_err = json.dumps({"error": f"Invalid arguments: {exc}"}), True
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": text}], "isError": is_err},
            }
        else:
            if req_id is None:
                continue
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
