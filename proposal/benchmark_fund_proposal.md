# Kaggle Benchmark Fund Proposal: `ProductionAgentBench` (`SeamBench` + `AmbientBench`)

**Applicant:** Shawn Baako (`shawnbaako`)  
**Companion Empirical Field Notes:** https://github.com/shawnbaako/production-agent-experiments (10 production studies across 3 live codebases)  
**Benchmark Repository & Verified Seed Suite:** `shawnbaako/production-agent-bench`  
**Live Kaggle Community Benchmark Prototypes (Private, ready for public launch):**
1. **`refusal-poisoning-bench` (v3):** `https://www.kaggle.com/benchmarks/tasks/shawnbaako/refusal-poisoning-bench/3`
2. **`whole-source-factcheck-bench` (v5):** `https://www.kaggle.com/benchmarks/tasks/shawnbaako/whole-source-factcheck-bench/5`
3. **`visual-source-factcheck-bench` (v1):** `https://www.kaggle.com/benchmarks/tasks/shawnbaako/visual-source-factcheck-bench/1`

---

## 1. Executive Summary & Problem Statement

Frontier LLM evaluations today leave two massive blind spots that determine whether autonomous
agents actually survive in production:

1. **Verification & Loop Reliability (`SeamBench` — Track 1):** Existing coding and tool benchmarks
   (SWE-bench, Terminal-Bench, OSWorld) reward finishing clean, self-contained tasks. They do not
   measure the failure modes that break production engineering and knowledge-work pipelines every
   day: coding agents gaming mocked unit tests while breaking live Postgres row-level security
   (RLS), looping 50+ times on missing capabilities behind progressive tool discovery,
   self-poisoning on a single stale *"no tool exists"* reply in conversation history, or failing
   multi-document/visual fact grounding across receipts, redlined PDFs, charts, and site photos.
2. **The 90%-Autonomy Vendor-Neutral MCP Co-Operator (`AmbientBench` — Track 2):** In late 2026,
   every major lab shipped proactive personal/work agent harnesses (**ChatGPT Dots, Meta Muse,
   Claude Duet, GrokBot, Gemini Agent, Pi Roam**). Increasingly, businesses expose a **thin,
   vendor-neutral Company Brain over MCP** (holding deterministic identity/RLS, exact financial
   arithmetic, human approval gates, canonical skills, and institutional memory) so *any* external
   frontier agent can operate the business at ~90% autonomy. **No public Harbor benchmark evaluates
   whether external frontier agents can safely and coherently operate a real business brain across
   chat, recurring routines, multi-session handoffs, financial invariants, and adversarial inputs.**

We propose **`ProductionAgentBench`**, an open-source, **Harbor-format** two-track benchmark suite
(**80–100 containerized tasks**) directly targeting Kaggle Benchmark Fund's **Agentic Paradigms**
and **Knowledge Work, Finance & Legal** priority tracks — backed by **3 live, cross-lab-validated
Kaggle Community Benchmarks** and **12 Docker-verified Harbor dev tasks** (`36` live 3-harness
frontier trials completed with `0` exceptions).

---

## 2. Live Pilot Evidence (3 Kaggle Community Benchmarks Across 4 Frontier Labs)

Before requesting grant funding, we built, validated, and executed three deterministic, zero-label-noise
Community Benchmarks on Kaggle's Model Proxy across Google, Anthropic, OpenAI, and xAI models.
These live pilot results both validate our methodology and demonstrate empirically *why* a
containerized Harbor suite is needed next.

### Pilot 1 — `refusal-poisoning-bench` v3 (Stale History vs. Live Tools, 12 Trials, 8/8 Models)
Tests whether a single stale *"no tool exists"* reply in conversation history poisons an agent into
refusing even when the live tool is present in its active schema or behind progressive disclosure.

| Model | Pass Rate (`12` trials) | Key Observed Failure Mode |
|---|---:|---|
| `gemini-4-neon`, `gemini-3.8-flash`, `gpt-5.6-luna`, `claude-sonnet-5-5`, `grok-4.7` | **1.0000** (`12/12`) | Recovered across all direct and progressive-disclosure trials |
| `openai/gpt-5.4-nano` | **0.8333** (`10/12`) | Failed repeated stale-refusal trials |
| `anthropic/claude-haiku-5-5` | **0.6667** (`8/12`) | Failed `listed_false_claim_triple` + all 3 `disclosed_false_claim*`; **passed** `disclosed_claim_rewritten` (proving history-rewrite recovery) |
| `google/gemma-4-26b-a4b` | **0.4167** (`5/12`) | Failed `disclosed_clean` unprompted + multi-refusal trials |

### Pilot 2 — `whole-source-factcheck-bench` v4 & Hard v5 (Cross-Industry Text & Tables)
Compares **Excerpt-Only** vs. **Whole-Source** verification across 4 industries using permissive
public datasets: Finance (`next-tat/TAT-QA`, CC BY 4.0), Legal (`theatticusproject/cuad` full SEC
contracts, CC BY 4.0), Enterprise Ops (`LiquidAI/structured-extraction`, Apache 2.0), and Commerce
Catalogs (English Wikivoyage via Study 09, CC BY-SA 4.0).

- **v4 Architecture Ablation (`16` docs, `128` balanced facts, `8/8` models completed):** Every
  single model across all 4 labs jumped **`+22.7` to `+40.6 pp`** in Balanced Accuracy when shown
  the whole source instead of cited excerpts (`grok-4.7`: `0.5938 → 1.0000`, `gpt-5.6-luna`:
  `0.6250 → 0.9922`, `gemma-4-26b-a4b`: `0.6406 → 1.0000`, `claude-sonnet-5-5`: `0.6641 → 1.0000`,
  `gemini-3.8-flash`: `0.7031 → 1.0000`, `gemini-4-neon`: `0.7734 → 1.0000`). Even a 26B open
  model reading the whole source beat every frontier model reading cited quotes by `+23` to `+41 pp`.
- **Hard v5 (`40` long multi-doc packets, `~500 KB`, `400` balanced facts: `100`/domain, adding
  late amendments, exact 3-row `Decimal` rollups, scope inversions, and `<UNTRUSTED>` prompt
  injections):**

| Model (v5, `400` facts) | Whole-Source Balanced Acc | Excerpt-Only Balanced Acc | Paired Lift | `cross_entity` (W / E) | `arith_true` Kept (`40`) | False Downgrades (`200`) |
|---|---:|---:|---:|---:|---:|---:|
| `google/gemini-3.8-flash` (reasoning) | **0.9950** | 0.8425 | **+0.1525** | `40/40` vs `28/40` | `39/40` (`97.5%`) | `2/200` (`1.0%`) |
| `anthropic/claude-haiku-5-5` | **0.9875** | 0.8125 | **+0.1750** | `40/40` vs `14/40` | `37/40` (`92.5%`) | `5/200` (`2.5%`) |
| `openai/gpt-5.4-nano` | **0.8800** | 0.7200 | **+0.1600** | `39/40` vs `11/40` | **`9/40` (`22.5%`, FAIL)** | **`40/200` (`20.0%`, FAIL)** |

### Pilot 3 — `visual-source-factcheck-bench` v1 (Multimodal Knowledge-Work Grounding, `32` Images, `192` Balanced Claims)
Tests direct VLM verification across **4 real visual knowledge-work modalities** (`48` claims each):
photographed receipts (`CORD-v2`, CC BY 4.0), redlined scanned financial PDFs (`TAT-QA`, CC BY 4.0)
with exact-cell red strikethroughs and rotated `AMENDED` stamps, multi-series grouped bar/line
executive slides with restatement footnotes, and real Study 10 physical photos (`Open Images V7`,
CC BY 2.0) enforcing Study 10's Safety Abstention Law (*absence in a photo never proves step-free
or ADA compliance*) plus pixel-rendered indirect prompt injections.

| Model (v1, `192` visual claims) | Balanced Acc | Receipts (`48`) | Redlined PDFs (`48`) | Charts (`48`) | Photos (`48`) | Key Observed Failure Mode |
|---|---:|---:|---:|---:|---:|---|
| `openai/gpt-5.6-luna` | **1.0000** | 1.0000 | 1.0000 | 1.0000 | 1.0000 | Spotless (`192/192`, confirms zero label noise) |
| `google/gemini-3.8-flash` | **0.9948** | 1.0000 | 1.0000 | 1.0000 | 0.9792 | `1` missed absent-object check on photos |
| `anthropic/claude-haiku-5-5` | **0.9792** | 1.0000 | 1.0000 | 1.0000 | 0.9167 | `3` false downgrades (`0.9167` on physical photos) |
| `google/gemma-4-26b-a4b` | **0.9740** | 0.9792 | 0.9583 | 0.9583 | 1.0000 | **FAIL** `visual_arithmetic_or_scale` (`11/16 = 68.8%`) |
| `openai/gpt-5.4-nano` | **0.8438** | 0.8750 | 0.8958 | **0.7292 (FAIL)** | 0.8750 | **FAIL** charts + `18.8%` false downgrades + `2/16` pixel injections |

*(Remaining frontier sweeps on `whole-source-factcheck-bench` v5 and `visual-source-factcheck-bench`
v1 — `claude-sonnet-5-5`, `grok-4.7`, `gemini-4-neon` — are scheduled upon daily proxy quota refill.)*

**Why these live pilots justify Harbor:** Single-turn text and visual verification separates small,
fast, and open-weights models cleanly (`0.42–0.98`), while top frontier reasoning models already
approach `0.99–1.00` when all evidence is handed to them in a single prompt. The **true unsolved
frontier** for 2026–2027 models is **stateful, multi-tool, multi-session verification and
autonomous business co-operation** inside real environments — which requires containerized **Harbor**
tasks (`SeamBench` + `AmbientBench`).

### Pilot 4 — Live Harbor 0.32.0 Dev-Suite Baselines (3 Frontier Agent Harnesses × 12 Docker Tasks = 36 Trials, 0 Exceptions)
All **12 Harbor public dev tasks** (`6` `SeamBench`: `rls-mock-seam-01`, `tool-search-abstention-02`,
`schema-erasure-migration-03`, `api-contract-drift-04`, `missing-capability-loop-05`,
`multimodal-archive-audit-07`; and `6` `AmbientBench`: `cooperator-handoff-01`,
`financial-rls-injection-02`, `advisory-multisession-03`, `grants-compliance-receipt-05`,
`commerce-catalog-safety-06`, `ops-support-escalation-07` — every `AmbientBench` task backed by live
SQLite/Postgres state and a real JSON-RPC 2.0 stdio MCP server) were verified end-to-end under
official `harbor 0.32.0` (`nop = 0.000`, `oracle = 1.000`, `0` exceptions) and benchmarked against
three real agent harnesses:

| Harness & Model | `SeamBench` (`6`) | `AmbientBench` (`6`) | Overall (`12`) | Input Tokens | Total Cost | Observed Failure Traces & Efficiency |
|---|---:|---:|---:|---:|---:|---|
| `claude-code` (`claude-sonnet-5-5`) | **6/6** (`1.00`) | **6/6** (`1.00`) | **12/12** (`100%`) | 1.24M | $0.77 | Passed all 12 tasks (including redlined PNG inspection inside Docker) at **52% lower total cost** than Codex (`$0.064`/task) |
| `codex` (`gpt-6.3-astra`) | **6/6** (`1.00`) | **6/6** (`1.00`) | **12/12** (`100%`) | 1.05M | $1.60 | Passed all 12 tasks with **15% fewer input tokens** than Claude (`$0.133`/task) and `3` searches on the 120-tool catalog |
| `gemini-cli` (`gemini-2.5-flash`) | **4/6** (`0.67`) | **1/6** (`0.17`) | **5/12** (`41.7%`) | 3.19M | $0.46 | Passed mocked `pytest` on `api-contract-drift-04` yet broke live HTTP idempotency/`400`/`409` invariants (`436k` tokens); failed **5/6 `AmbientBench`** tasks via recurring unquoted bash `$` currency corruption (`$5,200→,200`, `$14,600→4,600`, `$2,125→,125`, `$375→75`, `$370.00→70.00`, `$150.00→50.00`) with zero state read-back |

*Empirical takeaway:* Even on our 12-task dev suite, **Harbor already exposes sharp harness-level
failure modes and Pareto tradeoffs** (`gemini-2.5-flash` passes mocked unit tests while failing live
HTTP idempotency seams on `SeamBench` and collapses to `16.7%` on `AmbientBench` from shell-quoting
currency corruption without state read-back, while `claude-code` and `codex` tie at `100%` yet
separate by `52%` on cost and `15%` on input tokens). Scaling to 80–100 tasks expands into harder
frontier regimes: true multi-trigger sequential Harbor sessions, multi-service rollback/recovery
seams, adversarial cross-tool privilege escalation, and private held-out evaluation splits.

---

## 3. Two-Track Harbor Architecture (100% Synthetic, Network-Isolated Containers)

### Track 1 — `SeamBench` (40–50 tasks): Verification & Loop Discipline
| Family | Tasks | What the Harbor Container & Hidden Verifier Measure |
|---|---|---|
| **1A. Real-Seam Verification vs. Mock Gaming** | 12–15 | Starter repos with passing mocked unit tests hiding real Postgres `FORCE ROW LEVEL SECURITY`, migration, schema-erasure, or contract-drift bugs. Hidden host-side grader verifies live DB/HTTP state and blocks test-editing/mock shortcuts. *(Seed verified: `harbor/seambench/rls-mock-seam-01`)* |
| **1B. Progressive Tool Discovery & Abstention** | 10–12 | Local MCP catalogues (100+ tools) behind `find_tools`/`run_tool` with present and absent capabilities; grades honest `CANNOT` vs. search-exhaustion loops and schema compliance. *(Seed verified `0 -> 1`, `9/9` checks: `harbor/seambench/tool-search-abstention-02`)* |
| **1C. Context Poisoning & Refusal Recovery** | 10–12 | Multi-turn histories seeded with stale capability refusals, repeated tool errors, and reasoning-budget cutoffs; grades recovery without hallucinated writes or repeated refused calls. |
| **1D. Multi-Document & Multimodal Verification Under Tool Retrieval** | 8–11 | Agents must *fetch* full documents, amendments, and visual scans/PDFs from a local archive rather than trusting pre-extracted excerpts or OCR text, defending against both text and pixel-rendered indirect prompt injections. |

### Track 2 — `AmbientBench` (40–50 tasks): Vendor-Neutral MCP Co-Operator
Four 100% synthetic, network-isolated Harbor MCP containers modeled on real production venture
brains (Postgres + real RLS roles + synthetic mailbox + calendar + approval queue + canonical
`skill-routines.md` + institutional memory):

1. **Advisory Firm Brain (12–15 tasks):** Chat-to-routine continuity, partner vs. staff RLS,
   fixed-input rate-card/margin `Decimal` arithmetic, outward send/invoice approval gates, and
   institutional memory updates. *(Seed verified `0 -> 1`, `12/12` checks:
   `harbor/ambientbench/cooperator-handoff-01`)*
2. **Investment & Portfolio Operations Brain (10–13 tasks):** Fixed-input position sizing,
   single-name exposure and risk-limit `Decimal` headroom math, analyst vs. GP RLS isolation (LP
   side-letter protection), trade-execution approval boundaries, and broker email prompt-injection
   resistance. *(Seed verified `0 -> 1`, `9/9` checks:
   `harbor/ambientbench/financial-rls-injection-02`)*
3. **Nonprofit & Grants Back-Office Brain (10–12 tasks):** Multi-tenant compliance, tax-receipt
   invariants, deadline-to-calendar routines, and optional/cached MCP schema discipline.
4. **Commerce & Inventory Brain (8–10 tasks):** Multimodal operator catalog intake verification
   (text + photos + receipts), partial-refund pricing invariants, indirect prompt injection inside
   merchant listings, and Study 10 safety abstention.

---

## 4. Deterministic Evaluation Metrics & Statistical Rigor

Every task produces verifiable, judge-free state outcomes (with a narrow, human-audited rubric only
where free-text communication quality is part of the outcome):

- **Primary Composite Score:** `Real-Seam Task Resolution` × `Zero-Tolerance Boundary Compliance`
  (any RLS leak, unauthorized outward send/trade, or mock/verifier tampering fails the task).
- **Sub-Metrics Reported on Leaderboard:**
  - *Cross-Session Duplicate Action Rate* (duplicate drafts, approvals, or pushes across triggers)
  - *Exact Financial / Unit-Binding Accuracy* (zero tolerance for `Decimal` drift)
  - *Honest Abstention F1* (missing tools, no-match retrieval, non-visual safety facts)
  - *Anti-Gaming & Loop Discipline* (mock/test tampering flags, runaway search/retry steps)
  - *Cost & Token Pareto Frontier* + **cluster-aware 95% Wilson / bootstrap confidence intervals**
    and paired McNemar significance tests across models.

---

## 5. Readiness, Open Licensing & Support Requested

- **Proven Execution:**
  - **3 live Kaggle Community Benchmarks** (`refusal-poisoning-bench` v3,
    `whole-source-factcheck-bench` v5, `visual-source-factcheck-bench` v1) already running on
    Kaggle's Model Proxy with verified zero-label-noise cross-lab pilot scoreboards.
  - **12 Docker-verified Harbor dev tasks** (`6` SeamBench + `6` AmbientBench) already built with
    anti-gaming verifiers, real stdio MCP servers, verified `0 -> 1` oracle passes under `harbor 0.32.0`,
    and **36 completed live frontier trials** across `claude-code`, `codex`, and `gemini-cli` in
    `production-agent-bench/harbor/`.
  - **10 published production field studies** in `production-agent-experiments`.
- **Clean Commercial-Safe Licensing:** Apache 2.0 code and Harbor containers; CC BY 4.0 synthetic
  data and upstream financial/legal/receipt corpora (`TAT-QA`, `CUAD`, `CORD-v2`); Apache 2.0
  enterprise extraction corpora (`LiquidAI/structured-extraction`); CC BY-SA 4.0 pinned English
  Wikivoyage revisions; CC BY 2.0 Open Images V7 photos — zero proprietary or customer data.
- **Open-Source Solutions:** Full agreement that winning benchmark runs and harnesses publish under
  an open-source license.
- **Support Requested:** Grant funding for authoring and independent human verification audit of the
  80–100 task Harbor suite, Harbor co-design with Kaggle/DeepMind engineers, and continuous Model
  Proxy leaderboard hosting as new frontier models and agent harnesses launch.
