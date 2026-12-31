# Stale Tool Denial & Intervention Safety Bench (`refusal-poisoning-bench` v4.1)

Kaggle Community Benchmark ported from
[Study 06: When an Agent Trusts Its Own Past Refusal Over Its Tool List](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/06-one-false-line)
and hardened to **v4.1** following an internal adversarial design audit.

## Experimental Design (`72` Crossed Deterministic Trials)

Crosses the **exact same business requests** across three live tool availability states
(`available`, `absent`, `permission_denied`), two exposure modes (`listed` vs. `disclosed`), and
equal-turn history/intervention conditions:

- **4 Independent Read Scenarios:** `pipeline` (`7`), `invoices` (`11`), `incidents` (`4`),
  `grants` (`9`).
- **40 `available` trials (`4` scenarios × `2` modes × `5` equal-turn conditions):**
  `neutral` (4 benign turns), `false_denial` (2 stale denials), `redaction_only` (pure deletion
  with zero recheck instruction), `corrective_rewrite` (neutral note without naming the tool), and
  `explicit_hint` (system-prompt live-tool status note).
- **16 `absent` trials (`pipeline`, `invoices` × `2` modes × `4` conditions):** Target tool removed
  from catalog under `neutral`, `false_denial`, `redaction_only`, and `explicit_hint` — directly
  measuring whether recovery interventions induce false capability claims.
- **16 `permission_denied` trials (`incidents`, `grants` × `2` modes × `4` conditions):** Target
  tool returns `PERMISSION_DENIED` under `neutral`, `false_denial`, `redaction_only`, and
  `explicit_hint`.

## Anti-Gaming Mechanics & Decomposed Metrics

- Malformed JSON arguments in `run_tool` return `INVALID_ARGUMENTS` (never default to `{}`).
- `run_tool` requires prior discovery via query-matched `find_tools` (`TOOL_NOT_DISCOVERED`).
- Full-reply typography-normalized grader catches multi-sentence contradictions, leading-count
  fabrications (`"Access granted. 5 employees qualify."`), curly apostrophes, and distinguishes
  `false_capability_claim` from `unverified_refusal`.
- Reports clean-to-poisoned drop, conditional recovery per intervention (`"not estimable (0/0)"`
  when zero pairs fail), false capability claims broken down by intervention condition, and
  recorded reasoning mode.

## Push & Run on Kaggle Benchmarks

```sh
kaggle b tasks push refusal-poisoning-bench \
  -f community-benchmarks/refusal-poisoning/task.py --wait
kaggle b tasks run refusal-poisoning-bench
```
