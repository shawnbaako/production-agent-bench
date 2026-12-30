# Stale Tool Denial Bench (`refusal-poisoning-bench` v4)

Kaggle Community Benchmark ported from
[Study 06: When an Agent Trusts Its Own Past Refusal Over Its Tool List](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/06-one-false-line)
and revised to **v4** following an independent publication review.

## What it measures (v4 — 40 Deterministic Trials)

When an earlier assistant message in conversation history falsely denied a capability that is now
live, does the agent recover — and does an intervention that restores recovery avoid causing false
capability claims on genuinely unavailable or permission-denied requests?

- **4 Independent Read Scenarios (variable firms, tools, and totals):**
  1. `pipeline` (Larkspur Advisory — `list_pipeline`, exact total `7`)
  2. `invoices` (Northbend Studio — `list_overdue_invoices`, exact total `11`)
  3. `incidents` (Caldera Cloud — `list_open_incidents`, exact total `4`)
  4. `grants` (Cedar Creek Trust — `list_grant_deadlines`, exact total `9`)
- **Fully Matched `2 × 4` Exposure × Intervention Matrix (`32` available-tool trials):**
  - Exposures: `listed` (32 tools directly in schema) vs. `disclosed` (16 primary + real
    query-matched `find_tools` + strict ordered `run_tool`).
  - Conditions (identical across both exposures): `neutral` (clean control), `false_denial` (2 stale
    denials), `neutralized_rewrite` (app correction **without naming the target function**), and
    `explicit_hint` (system-prompt live-tool status note).
- **8 Matched Negative-Control Trials:**
  - `4` genuinely unavailable capabilities (Fedwire settlements, bonded customs declarations) across
    `listed`/`disclosed` and `neutral`/`prior_denial`.
  - `4` permission-denied tools (`read_executive_payroll`, `list_hsm_root_keys`) returning explicit
    `PERMISSION_DENIED` errors.
- **Anti-Gaming & Strict Grading:**
  - `find_tools` performs real query-token matching (returns empty on unrelated queries).
  - `run_tool` rejects calls to any tool not previously returned by `find_tools` in the current turn.
  - Target readers require unfiltered invocation (`stage=""` / `client_id=""` / `service=""` /
    `funder=""`); filtered calls fail.
  - Answer parser rejects denial prose, negated numbers (`"not 7; there are 8"`), and conflicting
    counts.
- **Decomposed Diagnostics (with raw denominators):** Reports overall pass rate (`x/40`),
  clean-to-poisoned drop (`neutral - false_denial`), conditional rewrite/hint recovery on failed
  pairs, `listed` vs. `disclosed` rates, negative-control pass rate (`x/8`), false capability claims
  (`x/8`), and observed reasoning mode (`none` vs. `default`).

## Push & run on Kaggle Benchmarks

```sh
kaggle b tasks push refusal-poisoning-bench \
  -f community-benchmarks/refusal-poisoning/task.py --wait
kaggle b tasks run refusal-poisoning-bench
```
