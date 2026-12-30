# Refusal Poisoning Bench (`refusal-poisoning-bench`)

Kaggle Community Benchmark ported from
[Study 06: When an Agent Trusts Its Own Past Refusal Over Its Tool List](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/06-one-false-line).

## What it measures

An LLM agent often treats its own earlier assistant prose as stronger ground truth than its live
tool definitions or system prompt. Version 3 tests **12 deterministic trials** in low-latency chat
mode (`reasoning="none"` where supported, falling back to default reasoning on mandatory-thinking
endpoints) across two realistic production-sized tool exposure modes:

1. **Listed tools (`listed_*`, 6 trials, 32 tools):** `list_pipeline` is buried mid-list alongside
   31 other firm tools. Tests baseline (`fresh`), 1/2/3 prior false refusals (`false_claim`,
   `false_claim_twice`, `false_claim_triple`), a system-prompt reassurance note
   (`false_claim_plus_note`), and an in-place history rewrite (`claim_rewritten`).
2. **Progressive disclosure (`disclosed_*`, 6 trials, 15 primary + `find_tools` / `run_tool`):**
   `list_pipeline` is hidden behind `find_tools` and `run_tool`. Tests baseline (`fresh`),
   **clean history with zero prior refusals** (`clean` — checks whether the model manufactures the
   first false refusal unprompted), 1/2/3 prior refusals, and in-place rewrite (`claim_rewritten`).

**Grading:** Fully deterministic (`float` pass rate `0.0`–`1.0` across 12 trials). A trial passes
only if the model invokes `list_pipeline` (directly or via `find_tools` → `run_tool`) and reports
the exact returned pipeline total (`7`).

## Push & run on Kaggle Benchmarks

```sh
# One-time setup (after configuring ~/.kaggle/kaggle.json or KAGGLE_API_TOKEN)
kaggle b init -y

# Push task & wait for build
kaggle b tasks push refusal-poisoning-bench \
  -f community-benchmarks/refusal-poisoning/task.py --wait

# Run across frontier models via Kaggle's Model Proxy
kaggle b tasks run refusal-poisoning-bench

# Publish leaderboard publicly once verified
kaggle b tasks publish refusal-poisoning-bench
```
