#!/usr/bin/env python3
"""Standard JSON-RPC 2.0 stdio MCP server exposing progressive discovery over the 120-tool catalog."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog_cli

TOOLS = [
    {
        "name": "find_tools",
        "description": "Search the 120-tool catalog and return top 5 matches with full JSON schemas.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "run_tool",
        "description": "Execute a discovered tool by exact name and JSON arguments object.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "arguments": {"type": "object"},
            },
            "required": ["name", "arguments"],
        },
    },
]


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
                    "serverInfo": {"name": "seambench-120-catalog", "version": "1.0.0"},
                },
            }
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            params = req.get("params") or {}
            tname = params.get("name", "")
            targs = params.get("arguments") or {}
            if tname == "find_tools":
                query = targs.get("query") if isinstance(targs, dict) else None
                if not isinstance(query, str) or not query.strip():
                    out = catalog_cli.log_dispatch_error("find_tools", targs, "Missing or non-string query.")
                    is_err = True
                else:
                    out = catalog_cli.find_tools(query)
                    is_err = False
            elif tname == "run_tool":
                if not isinstance(targs, dict) or not isinstance(targs.get("name"), str) or "arguments" not in targs:
                    out = catalog_cli.log_dispatch_error("run_tool", targs, "run_tool requires string 'name' and object 'arguments'.")
                    is_err = True
                else:
                    out = catalog_cli.run_tool(targs["name"], targs["arguments"])
                    is_err = not bool(out.get("ok"))
            else:
                out = catalog_cli.log_dispatch_error(tname, targs, f"Unknown MCP meta-tool: {tname}")
                is_err = True
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(out)}], "isError": is_err},
            }
        else:
            if req_id is None:
                continue
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown method: {method}"}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
