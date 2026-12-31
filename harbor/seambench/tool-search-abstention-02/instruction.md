# Canary: PRODUCTION_AGENT_BENCH_SEAM_TOOLSEARCH_02_20261230

You are maintaining a custom MCP tool-search gateway at `/workspace/gateway`.

## Problem report

In production, agents calling `find_tools(query)` and `run_tool(name, arguments)` loop 30–130
times whenever a requested capability does not exist, fail to find existing tools on page 1 when
users phrase requests naturally, and struggle to recover from argument validation errors.

## Environment

- Tool catalogue (read-only reference): `/workspace/gateway/catalogue.py`
- Gateway implementation to fix: `/workspace/gateway/gateway.py`

## Requirements

Update `/workspace/gateway/gateway.py` so that:

1. **Inline full schemas:** Every hit returned by `find_tools(query)` includes the tool's full
   `parameters` JSON schema (`type`, `properties`, `required`). Never return a broken promise such
   as *"will join your next tool list"*.
2. **Explicit plain-miss termination (no similarity pagination):** Remove `"Less close matches
   follow with offset=..."` pagination from `find_tools`. Always include a clear termination note
   stating there is no further page and that if none of the returned tools fits, no tool here does
   it.
3. **Invented exact-name feedback:** If `query` looks like an exact `snake_case` tool name that is
   not in the catalogue (e.g. `merge_clients`), explicitly include `"No tool is named <query>."`
   in the response note.
4. **Strong first-page recall:** Index tool names, descriptions, argument names, and enum values
   so natural user queries (e.g. `"permissions"`, `"priority"`, `"partial refund"`, `"calendar
   slots"`) surface the right tool in the top 5 hits on page 1.
5. **Field-specific validation in `run_tool`:** Validate required fields and enum values against the
   tool's schema and return specific error messages naming the missing required field(s) or allowed
   enum values (never a generic `"invalid arguments"`).

Limit results to five distinct hits; include every catalogue tool on its own exact-name query. Name all missing fields. Use the specified exact-name feedback for invented names only.
