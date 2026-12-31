# Production Agent Bench

Executable Kaggle Community Benchmarks and containerized **Harbor** evaluation suites built from
real failure modes observed across live production LLM agents.

Every task here traces directly back to empirical field reports in
[production-agent-experiments](https://github.com/shawnbaako/production-agent-experiments).

```mermaid
flowchart TD
    ROOT["production-agent-bench"]
    ROOT --> CB["community-benchmarks/ (Kaggle Model Proxy, @kbench.task)"]
    ROOT --> HB["harbor/ (Containerized Harbor Suites for $5M Benchmark Fund)"]

    CB --> RP["refusal-poisoning/ (Study 06: Stale History vs. Live Tools)"]
    CB --> WS["whole-source-factcheck/ (Study 09: Excerpt vs. Whole-Source Judges)"]
    CB --> VS["visual-source-factcheck/ (Studies 09 & 10: Receipts, Redlined PDFs, Charts, Photos)"]

    HB --> SB["seambench/ (10 Verified Tasks: Real-Seam Verification & Loop Discipline)"]
    HB --> AB["ambientbench/ (10 Verified Tasks: 90%-Autonomy Vendor-Neutral MCP Co-Operator)"]
```

---

## Tracks

### 1. Kaggle Community Benchmarks (`community-benchmarks/`)
Lightweight, deterministic `@kbench.task` benchmarks designed to run on `kaggle.com/benchmarks`
against frontier models via Kaggle's Model Proxy:

| Benchmark | Source Study | What It Measures | Status |
|---|---|---|---|
| [`refusal-poisoning`](community-benchmarks/refusal-poisoning/) | [Study 06](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/06-one-false-line) | **Stale Tool Denial & Intervention Safety (v4.1):** 72 crossed deterministic trials spanning `available` (`40`), `absent` (`16`), and `permission_denied` (`16`) states on the exact same business requests across 4 domains, equal-turn histories, `redaction_only` vs. `corrective_rewrite` vs. `explicit_hint`, and strict argument/contradiction grading | **v4.1 rebuilt & unit-tested (queued for Kaggle push)** |
| [`whole-source-factcheck`](community-benchmarks/whole-source-factcheck/) | [Study 09](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts) | **Independent-Flip Evidence Twins (v6.1):** 56 packets (`48` clean twins + `8` exact clean-vs-injected copies) across Finance (`TAT-QA`), Legal (`CUAD`), Enterprise Ops (`LiquidAI`), and Commerce (`Wikivoyage`) with `50%` locally sufficient vs. `50%` global claims, `34` distinct answer vectors, `0.5000` claim-only / `0.5083` status-phrase checks, and paired bootstrap CIs | **v6.1 rebuilt & anti-shortcut verified (queued for Kaggle push)** |
| [`visual-source-factcheck`](community-benchmarks/visual-source-factcheck/) | [Studies 09 & 10](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/10-photo-facts) | **Independent Field-Flip Visual Binding Twins (v2.1):** 42 images (`36` clean twins + `6` exact pixel-injected copies) across redlined `TAT-QA` tables, color-bound charts, and spatial-stamp invoices with independent per-row/field flips, varied layouts/palettes (`14` answer vectors, height+1px shortcut `0.3611`), and paired `idealized_plain_text` vs. `full_image` arms | **v2.1 rebuilt & anti-shortcut verified (queued for Kaggle push)** |

### 2. Two-Track Harbor Suite (`harbor/` — 20 Docker-Verified Tasks, 60 Live Frontier Trials)
Containerized, network-isolated **Harbor (`0.32.0`)** public dev suite for frontier agent
harnesses (ChatGPT Dots, Meta Muse, Claude Duet, GrokBot, Gemini Agent, Pi Roam, Claude Code, Codex),
all verified `nop = 0.000` → `oracle = 1.000` (`0` exceptions) and benchmarked across `claude-code`,
`codex`, and `gemini-cli` (see [`harbor/README.md`](harbor/README.md) and
[`proposal/benchmark_fund_proposal.md`](proposal/benchmark_fund_proposal.md)):

- **Track 1 — `SeamBench` (`harbor/seambench/`, 10 tasks):** Live Postgres RLS & 5-vector
  privilege-escalation chains, migration schema erasure, 8-OS-process concurrency deadlocks, live
  3-component distributed outbox sagas (Postgres + chaotic HTTP gateway + webhooks), progressive
  tool-search abstention & 120-tool poisoned refusal recovery, and 24-file multimodal dataroom
  audits (unnamed board supersessions, 480-row FX CSVs, redlined/restated PNG exhibits, and
  Study 10 safety abstention).
- **Track 2 — `AmbientBench` (`harbor/ambientbench/`, 10 tasks):** Vendor-neutral **Company Brain
  MCP** co-operator evaluation (real JSON-RPC 2.0 stdio MCP servers) across synthetic Advisory
  (multi-session + poisoned institutional memory), Multi-Currency Investment/Portfolio (binding
  sector caps + IRS 30-day wash-sale checks + Item 4.02 restatements), 501(c)(3) Nonprofit/Grants,
  Marketplace Commerce, B2B SaaS Ops, Unhinted Year-End Close (split-invoice smurfing, accrual
  cutoff, lookalike-domain BEC), and Health-Tech Privacy Ops (temporal policy supersession, live
  SLA proration, HIPAA k-anonymity small-cell suppression, and CEO-spoof defense).

---

## Quickstart (Local Development & Kaggle Push)

```sh
# 1. Install dependencies
uv sync

# 2. Authenticate with Kaggle & initialize Model Proxy credentials
#    (Requires KAGGLE_API_TOKEN or ~/.kaggle/kaggle.json)
kaggle b init -y

# 3. Push & run a Community Benchmark task
kaggle b tasks push community-benchmarks/refusal-poisoning/task.py
```

---

## Licence

Code is under the Apache License 2.0 (see [`LICENSE`](LICENSE)). Synthetic benchmark data and
documentation are under CC BY 4.0.
