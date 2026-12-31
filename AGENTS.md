# AGENTS.md — Production Agent Bench

Engineering and verification rules for coding agents working in `production-agent-bench`.

## Repository Layout & Environment

- Always run Python tooling through the locked `uv` environment (`uv run python -B ...`), never system `python3`, so dependencies (`kaggle-benchmarks`, `Pillow`, `openai`, `httpx`, `google-genai`) match `uv.lock` and `build.lock.json`.
- `community-benchmarks/`: Kaggle Community Benchmarks (`@kbench.task`) pushed via `kaggle b tasks push`:
  - `refusal-poisoning/` — Stale Tool Denial & Intervention Safety (`task.py`, `verify_integration.py`)
  - `whole-source-factcheck/` — Whole-Source FactCheck (`build_v6.py`, `task_template.py.in` → `task.py`, `verify_integration.py`)
  - `visual-source-factcheck/` — Visual-Source FactCheck (`build_visual_v2.py`, `task_template.py.in` → `task.py`, `verify_integration.py`)
- `harbor/`: Containerized Docker + MCP evaluation suites (`seambench/`, `ambientbench/`).
- `proposal/`: Kaggle Benchmark Fund proposal (`benchmark_fund_proposal.md`).

---

## Testing & Verification Policy

Mocked unit tests written alongside agent-authored code systematically create echo-chamber validation and false confidence: they test the agent's assumptions rather than real SDK, CLI, transport, or container seams.

### 1. Do NOT write mocked-framework unit tests
- **Never** replace `kaggle_benchmarks`, `kaggle` CLI, database engines, MCP servers, or HTTP clients with `SimpleNamespace`, `unittest.mock.Mock`, or `patch.dict(sys.modules, ...)`.
- **Never** test retry or error handling by raising synthetic `TimeoutError` / `ValueError` stand-ins when real client libraries (`openai`, `httpx`, `google.genai`, `kaggle_benchmarks`) raise distinct exception hierarchies.
- **Never** fabricate fake telemetry objects (e.g., `SimpleNamespace(usage=...)`) instead of exercising real `Message.usage` / `Chat.usage` aggregation.

### 2. Write real-seam integration tests instead
- Execute the **entire real local stack**: real `@kbench.task`, `Task.run`, `contexts`, `ThreadPoolExecutor`, `chats.new`, `native_tool_agent`, `invoke_tool`, OpenAI/GenAI schema & media serializers, `assertions`, protobuf `serialization.dump_task`/`dump_run`, disk artifact persistence (into a `TemporaryDirectory` so repo cwd stays clean), and `kaggle` CLI push validation (`KaggleApi._validate_task_in_file` + `_convert_py_to_notebook`).
- Stub **only** the outermost paid/non-deterministic network boundary (e.g., a real `LLMChat` subclass implementing `invoke(...)` returning real `LLMResponse` objects with realistic `tool_calls` and `meta` usage fields).
- Inject **real** failure modes through that boundary:
  - Real `openai.APITimeoutError`, `openai.RateLimitError`, `httpx.ReadTimeout`, and non-transient `openai.BadRequestError` (`400`, must surface on attempt 1 without retrying).
  - Real 10-round tool loops triggering `ToolInvocationLimitExhausted` inside `native_tool_agent`.
  - Real SDK-intercepted `invoke_tool` errors (direct calls to unlisted tools, missing required arguments raising `TypeError`).
  - Realistic messy LLM/proxy outputs (`<think>...</think>`, bare markdown fences, blank lines, case/bracket variance) alongside invalid outputs (surrounding prose, comma-separated numbers, duplicates, conflicts).

### 3. Verify built artifacts & invariants directly
- Validate the exact artifact that ships, not isolated helpers:
  - Reproducible builds & source-cache SHA-256 verification (`build_*.py --check --verify-cache` / `--verify-source`).
  - Pushed notebook conversion and size bounds (`KaggleApi._convert_py_to_notebook`).
  - Anti-shortcut and data invariants directly on packaged payloads (twin indistinguishability, mark-only & value-only `0/18` checks, pixel-level `ImageChops.difference` checks on matched injections).
  - For `harbor/` tasks, verify real Docker containers end-to-end (`nop = 0.000`, `oracle = 1.000`).

### 4. Pre-flight live smoke gate
- Local integration testing is a required pre-flight gate, not a substitute for live verification. Check `uv run kaggle b quota` first, then run a **1-model smoke pilot** (note: `kaggle b tasks push` automatically triggers the default `gemini-3.8-flash` run) to confirm live proxy formatting, `Chat.usage` pricing coverage, non-saturation, and wall-clock latency/quota spend before scheduling additional models.

---

## Kaggle Community Benchmark Implementation Guardrails

1. **Transient retries:** Match `TimeoutError`, `ConnectionError`, `httpx.TransportError`, `openai` timeout/connection/429/5xx (`APITimeoutError`, `APIConnectionError`, `RateLimitError`, `InternalServerError`, transient `APIStatusError`), and `google.genai` `APIError` (`408`/`429`/`5xx`). Retry with a fresh chat and fresh tool state; never retry non-transient `4xx` errors.
2. **Tool loops & SDK tool errors:** Catch `ToolInvocationLimitExhausted` inside per-trial workers, preserve the child chat trace on the parent chat, and grade the trial as failed rather than aborting the benchmark run. Inspect `chat.history` for `ToolInvocationResult.error` entries intercepted by `invoke_tool` before tool closures execute.
3. **Proxy output wrappers:** Explicitly forbid commentary/fences in system prompts, and strip leading `<think>...</think>` blocks and a single bare surrounding code fence before strict decoding, while failing closed on any surrounding prose or structural violations.
4. **Temperature honesty:** `ModelProxy(..., api="openai")` currently sets `support_temperature=False` and drops `temperature=0` to provider default. Never document `temperature=0` as an enforced guarantee on Kaggle Model Proxy.
5. **Multimodal payload hygiene & 1 MB Kaggle source cap:** Render synthetic documents as deterministic fixed-palette PNGs (not bloated JPEGs, and not histogram-adaptive palettes that shift non-footer pixels between clean and injected copies). Verify rendered images visually when changing drawing code. Kaggle's push endpoint rejects converted notebooks `>= 1 MB` (`"The kernel source must be less than 1 megabytes in size."`) — enforce `len(nb) < 1_000_000` in `verify_integration.py` (for multi-image suites, pack indexed pixel planes in a single LZMA stream rather than base64-encoded PNGs inside JSON).
6. **Artifact & doc sync:** For generated benchmarks (`whole-source-factcheck`, `visual-source-factcheck`), edit `task_template.py.in` / `build_*.py` — never hand-edit generated `task.py`. Rebuild under `uv run python`, regenerate `*.task.json` via `serialization.dump_task`, and keep `build.lock.json`, `README.md`, and `proposal/benchmark_fund_proposal.md` in sync.
7. **Sequential sweeps & Model Proxy quota reservations (`403 PermissionDeniedError`):** Kaggle Model Proxy reserves the maximum estimated cost of every concurrent in-flight request based on `max_output_tokens` (e.g., `~$0.99/call` on `gemini-4-neon`, `~$0.64/call` on `claude-sonnet-5-5-default`, `~$0.20/call` on `grok-4.7`). Launching multiple models in parallel multiplies reservations across `models × ThreadPoolExecutor workers` and trips `403` quota rejections even with dollars of daily quota still unspent. Always run multi-model sweeps **sequentially (1 model at a time)** via separate `uv run kaggle b tasks run <task> -m <model> --wait ...` invocations, check `uv run kaggle b quota` between runs, and set a tight `max_output_tokens` cap when supported to reduce per-call reservations.
8. **Model-specific Chat Completions tool quirks (`400 BadRequestError`):** Certain reasoning models (e.g., `gpt-5.6-luna`) reject OpenAI Chat Completions function-calling requests with `400` (`function tools conflict with the default 'reasoning_effort' in Chat Completions`). Verify tool-calling compatibility on a single run before including reasoning-only slugs in tool-use sweeps.
9. **Slow models & log-fetch safety:** Slower open-weights models (e.g., `gemma-4-26b-a4b-it`) can exceed 600s on 120–152 prompt tasks, and `kaggle b t log <task> -m <model>` can hang indefinitely if called on a run whose status is still `Running`. Always check `uv run kaggle b t status <task>` first and only fetch logs for `Completed` or `Errored` runs.

---

## Required Verification Commands

Run after modifying any Community Benchmark (all must pass before pushing to Kaggle):

```sh
uv run python -B community-benchmarks/refusal-poisoning/verify_integration.py
uv run python -B community-benchmarks/whole-source-factcheck/verify_integration.py
uv run python -B community-benchmarks/visual-source-factcheck/verify_integration.py
```

Run after modifying Harbor SeamBench / AmbientBench fixtures or common helpers:

```sh
uv run python -B harbor/common/sync.py --check
uv run python -B harbor/common/lock_ledger.py
uv run python -B harbor/common/test_seam.py -v
for suite in test_matched test_series test_followups test_terminal_pairs; do
  uv run python -B "harbor/common/$suite.py" -v || exit 1
done
```
