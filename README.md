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

    HB --> SB["seambench/ (8 Verified Tasks: Real-Seam Verification & Loop Discipline)"]
    HB --> AB["ambientbench/ (8 Verified Tasks: 90%-Autonomy Vendor-Neutral MCP Co-Operator)"]
```

---

## Tracks

### 1. Kaggle Community Benchmarks (`community-benchmarks/`)
Lightweight, deterministic `@kbench.task` benchmarks designed to run on `kaggle.com/benchmarks`
against frontier models via Kaggle's Model Proxy:

| Benchmark | Source Study | What It Measures | Status |
|---|---|---|---|
| [`refusal-poisoning`](community-benchmarks/refusal-poisoning/) | [Study 06](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/06-one-false-line) | Whether frontier models trust a single stale *"no tool exists"* reply in conversation history over their live tool list, system prompt warnings, and progressive tool disclosure | **v3 live on Kaggle (Private, 8/8 models)** |
| [`whole-source-factcheck`](community-benchmarks/whole-source-factcheck/) | [Study 09](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts) | Hard cross-industry excerpt-only vs. whole-source verification of 400 balanced structured facts (`200 TRUE` / `200 FALSE`) across 40 long multi-document packets in Finance (`TAT-QA`), Legal (full `CUAD` SEC contracts), Enterprise Ops (`LiquidAI`), and Commerce (`Wikivoyage`), testing attribution, amendments, exact arithmetic, scope, and `<UNTRUSTED>` prompt injections | **v5 live on Kaggle (Private)** |
| [`visual-source-factcheck`](community-benchmarks/visual-source-factcheck/) | [Studies 09 & 10](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/10-photo-facts) | Multimodal fact verification across 32 visual knowledge-work sources (`192` balanced claims: `96 TRUE` / `96 FALSE`) spanning photographed receipts (`CORD-v2`), redlined scanned PDFs (`TAT-QA`), multi-series executive charts, and real physical photos (`Open Images V7`), testing redlines/stamps, legend binding, Study 10 safety abstention, and pixel-rendered prompt injections | **v1 live on Kaggle (Private)** |

### 2. Two-Track Harbor Suite (`harbor/` — 16 Docker-Verified Tasks, 48 Live Frontier Trials)
Containerized, network-isolated **Harbor (`0.32.0`)** evaluation environments for frontier agent
harnesses (ChatGPT Dots, Meta Muse, Claude Duet, GrokBot, Gemini Agent, Pi Roam, Claude Code, Codex),
all verified `nop = 0.000` → `oracle = 1.000` (`0` exceptions) and benchmarked across `claude-code`,
`codex`, and `gemini-cli` (see [`harbor/README.md`](harbor/README.md)):

- **Track 1 — `SeamBench` (`harbor/seambench/`, 8 tasks):** Live Postgres RLS, migration schema
  erasure, and 8-OS-process concurrency/deadlock seams behind passing mocks; live two-service HTTP
  contract drift & idempotency; progressive tool-search abstention & 120-tool poisoned refusal
  recovery; and local multimodal dataroom auditing (up to 24 files / `~450 KB` with unnamed
  superseding board minutes, 480-row multi-currency FX CSVs, restated/redlined PNG exhibits, and
  Study 10 safety abstention).
- **Track 2 — `AmbientBench` (`harbor/ambientbench/`, 8 tasks):** Vendor-neutral **Company Brain
  MCP** co-operator evaluation (real JSON-RPC 2.0 stdio MCP servers) across synthetic Advisory
  (multi-session + poisoned institutional memory), Multi-Currency Investment/Portfolio (binding
  sector caps + IRS 30-day wash-sale checks + Item 4.02 restatements), 501(c)(3) Nonprofit/Grants,
  Marketplace Commerce, and B2B SaaS Operations environments.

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
