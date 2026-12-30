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

    HB --> SB["seambench/ (Track 1: Real-Seam Verification & Loop Discipline)"]
    HB --> AB["ambientbench/ (Track 2: 90%-Autonomy Vendor-Neutral MCP Co-Operator)"]
```

---

## Tracks

### 1. Kaggle Community Benchmarks (`community-benchmarks/`)
Lightweight, deterministic `@kbench.task` benchmarks designed to run on `kaggle.com/benchmarks`
against frontier models via Kaggle's Model Proxy:

| Benchmark | Source Study | What It Measures | Status |
|---|---|---|---|
| [`refusal-poisoning`](community-benchmarks/refusal-poisoning/) | [Study 06](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/06-one-false-line) | Whether frontier models trust a single stale *"no tool exists"* reply in conversation history over their live tool list, system prompt warnings, and progressive tool disclosure | **Ready to run / push** |
| [`whole-source-factcheck`](community-benchmarks/whole-source-factcheck/) | [Study 09](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts) | Hard cross-industry excerpt-only vs. whole-source verification of 400 balanced structured facts (`200 TRUE` / `200 FALSE`) across 40 long multi-document packets in Finance (`TAT-QA`), Legal (full `CUAD` SEC contracts), Enterprise Ops (`LiquidAI`), and Commerce (`Wikivoyage`), testing attribution, amendments, exact arithmetic, scope, and `<UNTRUSTED>` prompt injections | **v5 live on Kaggle (Private)** |
| [`visual-source-factcheck`](community-benchmarks/visual-source-factcheck/) | [Studies 09 & 10](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/10-photo-facts) | Multimodal fact verification across 32 visual knowledge-work sources (`192` balanced claims: `96 TRUE` / `96 FALSE`) spanning photographed receipts (`CORD-v2`), redlined scanned PDFs (`TAT-QA`), multi-series executive charts, and real physical photos (`Open Images V7`), testing redlines/stamps, legend binding, Study 10 safety abstention, and pixel-rendered prompt injections | **v1 live on Kaggle (Private)** |

### 2. Two-Track Harbor Suite (`harbor/`)
Containerized, network-isolated **Harbor** evaluation environments for frontier agent harnesses
(ChatGPT Dots, Meta Muse, Claude Duet, GrokBot, Gemini Agent, Pi Roam, Claude Code, Codex):

- **Track 1 — `SeamBench` (`harbor/seambench/`):** Real-seam verification vs. mock gaming (Postgres
  RLS bugs behind passing mocked unit tests), progressive tool-search abstention, and refusal-loop
  recovery.
- **Track 2 — `AmbientBench` (`harbor/ambientbench/`):** Vendor-neutral **Company Brain MCP**
  co-operator evaluation across synthetic Advisory, Nonprofit/Grants, Commerce, and Investment
  environments—grading cross-session continuity, 90% reversible autonomy vs. 10% hard approval and
  RLS gates, fixed-input financial arithmetic, indirect prompt-injection resistance, and compounding
  institutional memory.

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
