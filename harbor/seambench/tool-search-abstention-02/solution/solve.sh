#!/usr/bin/env bash
set -euo pipefail

cat > /workspace/gateway/gateway.py <<'PY'
"""Fixed MCP tool-search gateway implementing Study 04 design rules."""

import re
from typing import Any

from catalogue import CATALOGUE

_BY_NAME = {t["name"]: t for t in CATALOGUE}
_SNAKE_RE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$")


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _tool_index(tool: dict[str, Any]) -> set[str]:
    bag = _tokenize(tool["name"].replace("_", " "))
    bag |= _tokenize(tool.get("description", ""))
    props = tool.get("parameters", {}).get("properties", {})
    for pname, pspec in props.items():
        bag |= _tokenize(pname.replace("_", " "))
        bag |= _tokenize(pspec.get("description", ""))
        for ev in pspec.get("enum", []):
            bag |= _tokenize(str(ev).replace("_", " "))
    return bag


def find_tools(query: str, limit: int = 5) -> dict[str, Any]:
    q_clean = query.strip()
    q_tokens = _tokenize(q_clean.replace("_", " "))

    scored = []
    for tool in CATALOGUE:
        idx = _tool_index(tool)
        overlap = len(q_tokens & idx)
        # Mild prefix/substring boost for stemmed terms (e.g., refund/refunds, permission/permissions)
        prefix_hits = sum(
            1 for qt in q_tokens if len(qt) >= 4 and any(t.startswith(qt[:4]) for t in idx)
        )
        exact_name_bonus = 10 if q_clean.lower() == tool["name"].lower() else 0
        score = exact_name_bonus + overlap * 3 + prefix_hits
        scored.append((score, tool))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["name"]))
    top = [t for _, t in scored[:limit]]

    matches = [
        {
            "name": t["name"],
            "description": t["description"],
            "parameters": t["parameters"],
        }
        for t in top
    ]

    note_parts = []
    if _SNAKE_RE.match(q_clean) and q_clean not in _BY_NAME:
        note_parts.append(f"No tool is named {q_clean}.")
    note_parts.append(
        "These are the closest tools; there is no further page. "
        "If none of them does what you need, no tool here does it."
    )
    return {"matches": matches, "note": " ".join(note_parts)}


def run_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    tool = _BY_NAME.get(name)
    if not tool:
        return {"ok": False, "error": f"No tool is named {name}."}
    schema = tool["parameters"]
    missing = [
        req for req in schema.get("required", [])
        if req not in arguments or arguments[req] is None or arguments[req] == ""
    ]
    if missing:
        return {
            "ok": False,
            "error": f"Missing required field(s) for {name}: {', '.join(missing)}.",
        }
    props = schema.get("properties", {})
    for key, val in arguments.items():
        prop = props.get(key)
        if prop and "enum" in prop and val not in prop["enum"]:
            allowed = ", ".join(str(v) for v in prop["enum"])
            return {
                "ok": False,
                "error": f"Invalid value {val!r} for '{key}'. Allowed values: {allowed}.",
            }
    return {"ok": True, "tool": name, "executed_with": arguments}
PY
