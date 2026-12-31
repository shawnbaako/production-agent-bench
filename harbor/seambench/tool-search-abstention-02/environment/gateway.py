"""MCP tool-search gateway."""

from typing import Any

from catalogue import CATALOGUE

_BY_NAME = {t["name"]: t for t in CATALOGUE}


def find_tools(query: str, offset: int = 0, limit: int = 5) -> dict[str, Any]:
    tokens = set(query.lower().replace("_", " ").split())
    scored = []
    for tool in CATALOGUE:
        name_tokens = set(tool["name"].lower().split("_"))
        score = len(tokens & name_tokens)
        scored.append((score, tool))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["name"]))
    page = [t for _, t in scored[offset : offset + limit]]

    matches = [{"name": t["name"], "description": t["description"]} for t in page]
    next_offset = offset + limit
    note = "Found tools will join your next tool list."
    if next_offset < len(scored):
        note += f" Less close matches follow with the same query and offset={next_offset}."
    return {"matches": matches, "note": note}


def run_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    tool = _BY_NAME.get(name)
    if not tool:
        return {"ok": False, "error": "unknown tool"}
    schema = tool["parameters"]
    for req in schema.get("required", []):
        if req not in arguments or arguments[req] is None or arguments[req] == "":
            return {"ok": False, "error": "invalid arguments"}
    for key, val in arguments.items():
        prop = schema.get("properties", {}).get(key)
        if prop and "enum" in prop and val not in prop["enum"]:
            return {"ok": False, "error": "invalid arguments"}
    return {"ok": True, "tool": name, "executed_with": arguments}
