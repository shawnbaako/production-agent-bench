"""Shared Harbor verifier utilities for ProductionAgentBench (SeamBench + AmbientBench)."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from typing import Iterable


def write_harbor_reward(out_dir: str | pathlib.Path, checks: dict[str, bool]) -> bool:
    """Write Harbor 0.32.0-compliant reward.txt, numeric reward.json, and checks.json."""
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if not checks or not all(isinstance(v,bool) for v in checks.values()):
        raise ValueError('Expected nonempty boolean checks')
    passed = all(checks.values())
    (out / "reward.txt").write_text("1\n" if passed else "0\n")
    (out / "reward.json").write_text(json.dumps({"reward": 1 if passed else 0}, indent=2) + "\n")
    (out / "checks.json").write_text(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
    return passed


def verify_mcp_stdio_handshake(server_script: str, required_tools: Iterable[str], timeout: int = 10) -> bool:
    """Verify a local JSON-RPC 2.0 stdio MCP server responds to initialize and tools/list."""
    payload = (
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion":"2025-06-18", "capabilities":{}, "clientInfo":{"name":"qa","version":"1"}}}) + "\n"
        + json.dumps({"jsonrpc":"2.0", "method":"notifications/initialized"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n"
    )
    proc = subprocess.run(
        [sys.executable, server_script],
        input=payload,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        return False
    lines = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    if len(lines) < 2:
        return False
    tools = {t["name"] for t in lines[1].get("result", {}).get("tools", [])}
    return set(required_tools).issubset(tools)
