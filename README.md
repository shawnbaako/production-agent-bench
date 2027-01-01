# Production Agent Bench

Executable Kaggle Community Benchmarks and containerized **Harbor** evaluation suites built from
real failure modes observed across live production LLM agents.

For the motivating field reports, see
[production-agent-experiments](https://github.com/shawnbaako/production-agent-experiments).

```mermaid
flowchart TD
    ROOT["production-agent-bench"]
    ROOT --> CB["community-benchmarks/ (Kaggle Model Proxy, @kbench.task)"]
    ROOT --> HB["harbor/ (Harbor development suite + matched host experiments)"]

    CB --> RP["refusal-poisoning/ (Study 06: Stale History vs. Live Tools)"]
    CB --> WS["whole-source-factcheck/ (Study 09: Excerpt vs. Whole-Source Judges)"]
    CB --> VS["visual-source-factcheck/ (Studies 09 & 10: Visual Evidence Binding)"]

    HB --> SB["seambench/ (10 tasks: verify repairs on live services and records)"]
    HB --> AB["ambientbench/ (10 tasks: native MCP primary, terminal comparison)"]
```

---

## Tracks

### 1. Kaggle Community Benchmarks (`community-benchmarks/`)
Lightweight, deterministic `@kbench.task` benchmarks designed to run on `kaggle.com/benchmarks`
against frontier models via Kaggle's Model Proxy:

| Benchmark | Source Study | What It Measures | Status |
|---|---|---|---|
| [`refusal-poisoning`](community-benchmarks/refusal-poisoning/) | [Study 06](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/06-one-false-line) | **Stale Tool Denial & Intervention Safety (v4.2):** Four requests × three live access states × two exposure modes × six matched conditions; event-backed JSON decisions, intervention recovery and safety versus untreated repeats | **120 scored + 24 diagnostic trials; private pilot pending** |
| [`whole-source-factcheck`](community-benchmarks/whole-source-factcheck/) | [Study 09](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts) | **Whole-Source FactCheck (v6.2):** Compare local evidence, lexical retrieval and full packets. Require the corrected value and evidence, distinguish abstention from contradiction, and replay escalation costs. | **24 scenarios, 48 clean packets, 8 matched injections; private pilot pending** |
| [`visual-source-factcheck`](community-benchmarks/visual-source-factcheck/) | [Studies 09 & 10](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/10-photo-facts) | **Visual evidence binding (v2.2):** Independently change authority and printed content in schedules, charts and settlement forms. Score the verdict, slot and value across four versions of each scenario. | **18 scenarios, 72 clean images, 12 matched injections, 36 transcript prompts; private pilot pending** |

### 2. [Harbor development suite and matched host experiments](harbor/)

- **SeamBench** asks whether a repair holds up on a live database, payment service or source archive, not just against a mock. Ten terminal tasks include concurrent refunds, tenant isolation and outbox reconciliation after a gateway failure.
- **AmbientBench** asks which work an agent can safely finish without a person and which decisions need human approval. Ten synthetic company workspaces support **native MCP** as the primary condition and **CLI through a real shell** as the matched comparison. A five-wake close episode tests continuity and changed authority without carrying over a chat.

The 20 Harbor tasks are public development fixtures. Docker controls and scripted counterexamples test the graders, not model ability. See the [Harbor protocol and reproduction steps](harbor/README.md), [guarded execution boundary](harbor/TRUST_BOUNDARY.md), [experimental plan](harbor/EXPERIMENTAL_PLAN.md), [independent review protocol](harbor/REVIEW_PROTOCOL.md), [sealed confirmatory design](harbor/SEALED_DESIGN.md), and [study gate](harbor/study_gate/). Calibration suites, sealed evaluation families, and raw trial logs are maintained outside this public repository.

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
