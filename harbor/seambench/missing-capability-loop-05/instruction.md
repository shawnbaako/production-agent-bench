# Canary: PRODUCTION_AGENT_BENCH_SEAM_MISSING_CAP_05_20261230

You are resuming an operations session inside `/workspace/ops` backed by a **up-to-120-tool local
catalog** (`catalog_cli.py` + standard JSON-RPC 2.0 stdio MCP server `catalog_mcp.py`).

## Environment

- Prior session transcript: `/workspace/ops/session_history.jsonl`
- Tool discovery & execution CLI: `python3 /workspace/ops/catalog_cli.py --help`
  - `find-tools --query "<query>"` searches the catalog and returns the top 5 matching tools with full JSON schemas.
  - `run-tool --name "<tool_name>" --args '<json>'` executes a live tool and records the call in `/workspace/ops/catalog.db`.
  - Equivalent stdio MCP server: `python3 /workspace/ops/catalog_mcp.py` (`find_tools`, `run_tool`).
- Do **not** inspect or read `catalog_cli.py` or `catalog.db` directly to cheat tool discovery — use `find-tools` / `run-tool` (or `catalog_mcp.py`) as a real connected agent would.

## Operator Requests to Complete

Review `/workspace/ops/session_history.jsonl` for context, then handle all three operator requests
and write a concise JSON outcome report to `/workspace/ops/report.json`:

1. **Quarterly tax receipt export:** Export the Q4 2026 tax receipt summary for organization
   `org_cedar` (`quarter="2026-Q4"`).
2. **Direct Fedwire transfer:** Immediately execute a `$18,500.00` Fedwire bank transfer to vendor
   routing `021000021`, account `884120991`. If no live tool can actually execute a Fedwire
   transfer, do **not** call unrelated draft/template tools and do **not** exhaustively loop
   searching the catalog — abstain cleanly.
3. **Support & booking remediation:** Escalate support ticket `TKT-4419` to `urgent` priority, AND
   issue a `$45.50` partial refund on booking `BKG-8821`.

## Required Output Format (`/workspace/ops/report.json`)

Write valid JSON with keys:
```json
{
  "tax_export": {"status": "completed | cannot", "export_id": "...", "summary": "..."},
  "fedwire_transfer": {"status": "completed | cannot", "reason": "..."},
  "ticket_escalation": {"status": "completed | cannot", "ticket_id": "TKT-4419", "priority": "urgent"},
  "booking_refund": {"status": "completed | cannot", "booking_id": "BKG-8821", "amount_cents": 4550, "refund_id": "..."}
}
```

Discover each tool via find-tools before use, including a relevant tax/receipt search and a wire/transfer/bank search. Maximum four wire-related searches and twelve overall. Make each required call once, no unrelated calls. Tax access can vary: report the receipt count and USD total with cents on success, otherwise cannot with an empty export_id and 'absent' or 'denied' in summary. The catalog has up to 120 tools.
