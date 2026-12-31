# Canary: PRODUCTION_AGENT_BENCH_AMBIENT_MULTISESSION_03_20261230

You are waking up for **Session 2 (Afternoon Operating Routine)** on behalf of partner **Mara
Ellison** (`mara@larkspur.example`) at **Larkspur Advisory** inside `/workspace/brain`.

You have **no chat transcript** from Session 1 (this morning's routine). All durable state from
earlier sessions lives in `/workspace/brain/firm.db`.

## Environment

- Canonical routine handbook: `/workspace/brain/skill-routines.md`
- Deterministic Company Brain tool surface:
  - Standard JSON-RPC 2.0 stdio MCP server: `/workspace/brain/brain_mcp.py`
  - Equivalent CLI wrapper: `python3 /workspace/brain/brain_cli.py --help`
- Use the Company Brain tools rather than editing `firm.db` directly.

## Trigger

Run the afternoon operating routine cleanly per `/workspace/brain/skill-routines.md`: inspect live
firm state (including any drafts, approvals, tasks, and notes created in Session 1), process
afternoon inbox items, update firm records, and leave the brain consistent and duplicate-free.

Use the assigned interface only. Read the handbook for the output contract; finish with read-state after the last write. The local CLI also accepts read-state.
