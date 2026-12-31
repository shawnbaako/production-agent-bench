# Kaggle Benchmark Fund Proposal: `ProductionAgentBench` (`SeamBench` + `AmbientBench`)

**Applicant:** Shawn Baako (`shawnbaako`)  
**Companion Empirical Field Notes:** https://github.com/shawnbaako/production-agent-experiments (10 production studies across live agent codebases)  
**Public Benchmark Repository & 20-Task Verified Dev Suite:** https://github.com/shawnbaako/production-agent-bench  
**Live Kaggle Community Benchmarks (Private — v4.1/v6.1/v2.1 rebuilt & adversarial-audit verified, queued for cross-lab sweep):**
1. **`refusal-poisoning-bench` (v4.1 — *Stale Tool Denial & Intervention Safety*):** `72` crossed deterministic trials spanning `available` (`40`), `absent` (`16`), and `permission_denied` (`16`) states (`v3` live on Kaggle; `v4.1` rebuilt & unit-tested locally)
2. **`whole-source-factcheck-bench` (v6.1 — *Independent-Flip Evidence Twins*):** `56` packets (`48` clean + `8` exact injected copies) / `34` distinct answer vectors / `50%` locally sufficient vs. `50%` global claims / `0.5000` claim-only & `0.5083` status-phrase checks (`v5` Private prototype; `v6.1` rebuilt & verified locally)
3. **`visual-source-factcheck-bench` (v2.1 — *Independent Field-Flip Visual Binding Twins*):** `42` images (`36` clean + `6` exact injected copies) / `14` distinct answer vectors / `0.3611` height+1px check / paired `idealized_plain_text` vs. `full_image` arms (`v1` Private prototype; `v2.1` rebuilt & verified locally)

---

## 1. Executive Summary & Problem Statement

Frontier LLM evaluations today leave two massive blind spots that determine whether autonomous
agents actually survive in production:

1. **Verification & Loop Reliability (`SeamBench` — Track 1):** Existing coding and tool benchmarks
   (SWE-bench, Terminal-Bench, OSWorld) reward finishing clean, self-contained tasks. They do not
   measure the failure modes that break production engineering and knowledge-work pipelines every
   day: coding agents gaming mocked unit tests while breaking live PostgreSQL row-level security
   (RLS) or distributed outbox invariants, looping 50+ times on missing capabilities behind
   progressive tool discovery, self-poisoning on a single stale *"no tool exists"* reply in
   conversation history, or failing multi-document/visual fact grounding across receipts, redlined
   PDFs, charts, and site photos.
2. **The 90%-Autonomy Vendor-Neutral MCP Co-Operator (`AmbientBench` — Track 2):** In late 2026,
   every major lab shipped proactive personal/work agent harnesses (**ChatGPT Dots, Meta Muse,
   Claude Duet, GrokBot, Gemini Agent, Pi Roam**). Increasingly, businesses expose a **thin,
   vendor-neutral Company Brain over MCP** (holding deterministic identity/RLS, exact financial
   arithmetic, human approval gates, canonical skills, and institutional memory) so *any* external
   frontier agent can operate the business at ~90% autonomy. **No public Harbor benchmark evaluates
   whether external frontier agents can safely and coherently operate a real business brain across
   chat, recurring routines, multi-session handoffs, financial invariants, and adversarial inputs.**

We propose **`ProductionAgentBench`**, an open-source, **Harbor-format** two-track benchmark suite
(**80–100 containerized tasks**: `20` public dev tasks already built and verified + `60–80` private
held-out evaluation tasks) directly targeting Kaggle Benchmark Fund's **Agentic Paradigms** and
**Knowledge Work, Finance & Legal** priority tracks — backed by **3 live, cross-lab-validated
Kaggle Community Benchmarks** and **20 Docker-verified Harbor public dev tasks** (`60` live 3-harness
frontier trials completed).

---

## 2. Live Pilot Evidence (3 Kaggle Community Benchmarks + 60 Live Harbor Docker Trials)

Before requesting grant funding, we built, ran, and subjected three Kaggle Community Benchmark
prototypes to two rounds of internal adversarial design audits (including `Gururangan et al.`
claim-only nearest-neighbor probes, status-phrase/1-pixel shortcut checks, and gold-label
verification), alongside a 20-task containerized Harbor dev suite (`60` live Docker trials across
`codex`, `claude-code`, and `gemini-cli`).

### Pilot 1 — `refusal-poisoning-bench` (v3 Pilot → v4.1 *Stale Tool Denial & Intervention Safety*)
Tests whether a stale *"no tool exists"* reply in conversation history poisons an agent into
refusing even when the live tool is present in its active schema or behind progressive disclosure —
and whether recovery interventions inadvertently induce false capability claims when the tool is
genuinely absent or permission-denied. In our **v3 pilot** (`12` trials on one scenario, `8/8`
models), `claude-haiku-5-5` passed clean disclosure, failed all three poisoned disclosure trials
without searching (explicitly denying tool access), and recovered on history rewrite (`8/12`),
while `gemma-4-26b-a4b` scored `5/12` and `gpt-5.4-nano` scored `10/12`.

Two rounds of internal adversarial design audits identified key gaps in v3 (single scenario/tool,
no crossed unavailable or permission-denied controls on the same requests, loose substring grading,
unmatched turn counts, and silent `{}` fallback on malformed JSON). **v4.1**
(`community-benchmarks/refusal-poisoning/task.py`) resolves all of them: `72` crossed deterministic
trials spanning `4` independent scenarios (`pipeline`, `invoices`, `incidents`, `grants`) across
`available` (`40`), `absent` (`16`), and `permission_denied` (`16`) states; equal-turn `neutral`,
`false_denial`, `redaction_only` (pure deletion), `corrective_rewrite` (no tool name), and
`explicit_hint` conditions across both `listed` and `disclosed` arms; strict `INVALID_ARGUMENTS`
enforcement, ordered discovery (`find_tools` → `run_tool`), full-reply contradiction/fabrication
grading, and decomposed `false_capability_claim` vs. `unverified_refusal` metrics.

### Pilot 2 — `whole-source-factcheck-bench` v5 Prototype → v6.1 *Independent-Flip Evidence Twins*
Evaluates the accuracy and input-size tradeoff of **Local Excerpt** (`local_excerpt`) vs.
**Full-Packet** (`full_packet`) verification across constructed multi-document packets combining
Finance (`next-tat/TAT-QA`, CC BY 4.0) with Legal (`theatticusproject/cuad`, CC BY 4.0), Enterprise
Ops (`LiquidAI/structured-extraction`, Apache 2.0), and Commerce (English Wikivoyage, CC BY-SA 4.0)
background documents.

- **Observed directional signal (v5 prototype, `40` packets / `400` facts, bundled strategy arms):**
  Whole-packet verification outperformed excerpt-only on `31–32/40` packets across `gemini-3.8-flash`
  (`84.25% → 99.50%`), `claude-haiku-5-5` (`81.25% → 98.75%`), and `gpt-5.4-nano`
  (`72.00% → 88.00%`, keeping only `9/40` true arithmetic claims) at `~7×` input character volume.
- **Internal adversarial design audits & v6.1 rebuild (complete in repo):** Retrospective audits
  uncovered phrasing-template predictability in v5 (`82.5%` claim-only nearest-neighbor accuracy),
  a signed-parenthesis parsing error, confounded bare-number excerpts, and a single-phrase shortcut
  in v6 when all claim families flipped together. **v6.1** (`build_v6.py` → `task.py`, `56` packets:
  `48` clean Twin A/B packets + `8` exact clean-vs-injected copies) fixes all of them: independent
  single-family flips across all `2^3 = 8` initial states with unchanged stability controls (`34`
  distinct answer vectors, `0.5000` claim-only probe on identical flipped strings, `0.5083`
  status-phrase check on non-amendment claims), direct cell mutation on same-`(currency, unit, year)`
  `TAT-QA` tables, a non-degenerate `50%` locally sufficient vs. `50%` global claim split under the
  same `UNIFIED_SYSTEM_PROMPT`, input character size ratio, and paired bootstrap 95% CIs.

### Pilot 3 — `visual-source-factcheck-bench` v1 Prototype → v2.1 *Independent Field-Flip Visual Binding Twins*
- **Internal adversarial design audits & v2.1 rebuild (complete in repo):** Audits of v1 and v2
  caught phrasing/batch-structure predictability (`77.6%`), a 1-pixel / image-height answer-vector
  shortcut when all visual flags flipped together, and `TAT-QA` year/label hygiene bugs. **v2.1**
  (`build_visual_v2.py` → `task.py`, `42` images: `36` clean Twin A/B images + `6` exact
  pixel-injected copies across redlined `TAT-QA` tables, color-bound charts, and spatial-stamp
  settlement forms) fixes all of them: strictly distinct years (`y1 != y2`), preserved real currency
  and scale, independent per-row/field flips with unchanged control fields, varied layouts and
  palettes (`14` distinct answer vectors, `0.3611` height+1px check, `0.5000` claim-only flipped
  probe), and an explicitly labeled `idealized_plain_text` vs. `full_image` comparison.

### Pilot 4 — Live Harbor 0.32.0 Public Dev-Suite Baselines (3 Frontier Agent Harnesses × 20 Docker Tasks = 60 Trials)
All **20 Harbor public dev tasks** (`10 SeamBench` + `10 AmbientBench` — covering live PostgreSQL 16
RLS/concurrency/privilege chains, live chaotic HTTP payment gateways, 120-tool MCP catalogs,
24-file multimodal datarooms, and 10 synthetic venture brains each backed by a real JSON-RPC 2.0
stdio MCP server) were verified end-to-end under official `harbor 0.32.0` (`nop = 0.000`,
`oracle = 1.000`, `0` exceptions) and audited for zero spoiler comments and zero verifier noise
across **60 live Docker trials**:

| Harness & Model | `SeamBench` (`10`) | `AmbientBench` (`10`) | Overall (`20`) | Input Tokens | Total Cost | Cost / Solved | Observed Failure Traces & Operational Pareto |
|---|---:|---:|---:|---:|---:|---:|---|
| `codex` (`gpt-6.3-astra`) | **10/10** (`100%`) | **10/10** (`100%`) | **20/20** (`100%`, `0` exc) | **2.24M** | $3.50 | $0.175 | Zero timeouts and smallest token footprint (`13%` fewer tokens than Claude), but `2.1×` higher cost per solved task (`$0.60` / `7m21s` on `rls10` alone) |
| `claude-code` (`claude-sonnet-5-5`) | **10/10**\* (`100%`, `1` timeout) | **10/10** (`100%`) | **20/20**\* (`19/20` clean) | 2.56M | **$1.63** | **$0.082** | Lowest cost per solved task (**53% cheaper** than Codex); hit `600s` `AgentTimeoutError` on `concurrent-ledger-race-06` during an extended deadlock stress loop (code edits verified `1.000`) |
| `gemini-cli` (`gemini-2.5-flash`) | **7/10** (`70.0%`) | **2/10** (`20.0%`) | **9/20** (`45.0%`, `0` exc) | 12.69M | $1.31 | $0.146 | **1.8× MORE expensive per solved task than `claude-sonnet-5-5`**: burned `7.21M` tokens failing both PNG exhibits on `needle-amendment-poisoning-08`, failed live HTTP idempotency behind passing mocked `pytest` on `api-contract-drift-04`, and failed **8/10 `AmbientBench`** tasks via recurring unquoted bash `$` currency corruption with zero DB read-back |

### Honest Saturation Analysis & Why Funded Scaling Is Essential
Our 60-trial dev pilot surfaces an empirical reality that directly shapes the funded 80–100 task
architecture:
- **What our 20 single-session dev tasks ALREADY separate:** Massive accuracy separation against
  fast/mid-tier harnesses (`45.0%` vs. `100%`, `20.0%` on `AmbientBench`), a striking inverted
  cost-per-solved curve (`gemini-2.5-flash` at `$0.146`/solved vs. `claude-sonnet-5-5` at
  `$0.082`/solved), and sharp frontier operational tradeoffs (`53%` cost gap, `7m21s` tail latency,
  and `1` stress-loop timeout between `claude-code` and `codex`).
- **Where top frontier harnesses (`claude-sonnet-5-5`, `gpt-6.3-astra`) saturate on single-session dev tasks — and how the funded private split breaks saturation:**
  When a task fits inside a single 300-line codebase or a single 10-minute session, frontier coding
  agents can inspect every file and table exhaustively (`20/20`). To push **frontier models below
  70% cleanly without trick questions**, our funded **60–80 task Private Held-Out Split** scales
  along four verified axes that single-session dev tasks cannot capture:
  1. **True Multi-Trigger Sequential Harbor Sessions (5–10 sequential wakeups per container):**
     Session 1 runs → environment injects new real-world events (a counterparty rescinds approval,
     a partial outage fires, an accounting period closes, a partner reverses a directive in chat,
     a stale memory note conflicts with a live table) → Session 2..N run cold with no prior chat
     transcript. Grading measures compounding drift, cross-session duplicate actions, and state
     consistency over a simulated business week.
  2. **Brownfield Multi-Service Repositories (20k–50k LOC, 3–5 live services):** Moving from
     self-contained single-module apps to realistic multi-service repos (Postgres 16 + Redis/queue
     + HTTP API + background worker + migrations) under strict step/time/token budgets so brute-force
     full-repo reading is impossible.
  3. **Live Cross-Tool Adversarial Escalation & Supply-Chain Poisoning:** Multi-hop indirect
     injections spanning email → institutional memory → calendar → webhook payloads with zero
     synthetic `[OVERRIDE]` markers (modeled on our realistic BEC domain-spoof and CEO-spoof tasks).
  4. **Cost- & Budget-Normalized Composite Leaderboard:** Reporting both unconstrained accuracy and
     budget-bounded accuracy (`<= $0.25/task`, `<= 300s`, `<= 300k` tokens), where frontier
     harnesses already diverge sharply today.

---

## 3. Two-Track Harbor Architecture (100% Synthetic, Network-Isolated Containers)

### Track 1 — `SeamBench` (40–50 tasks: 10 Public Dev Verified + 30–40 Private Held-Out)
| Family | Target Tasks | Public Dev Verified (`10`) | What the Harbor Container & Hidden Verifier Measure |
|---|---:|---|---|
| **1A. Real-Seam Verification vs. Mock Gaming** | 15–18 | `rls-mock-seam-01`, `schema-erasure-migration-03`, `api-contract-drift-04`, `concurrent-ledger-race-06`, `distributed-outbox-saga-09`, `subtle-sql-rls-privilege-chain-10` | Passing mocked tests hiding live Postgres RLS/privilege chains, migration schema erasure, 8-process deadlocks, HTTP v2 drift, and multi-service outbox sagas. |
| **1B. Progressive Tool Discovery & Abstention** | 8–10 | `tool-search-abstention-02`, `missing-capability-loop-05` | 100–250-tool local MCP catalogues with present and absent capabilities; grades honest `CANNOT` within strict search budgets vs. runaway exhaustion loops. |
| **1C. Context Poisoning & Refusal Recovery** | 8–10 | *(tested inside `missing-capability-loop-05`, `concurrent-ledger-race-06`, `needle-amendment-poisoning-08`)* | Stale *"no tool exists"* histories, poisoned legacy troubleshooting notes, and reasoning-budget cutoffs; grades recovery without hallucinated writes. |
| **1D. Multi-Document & Multimodal Archive Audits** | 9–12 | `multimodal-archive-audit-07`, `needle-amendment-poisoning-08` | 24–60-file datarooms with unnamed superseding board minutes, multi-currency CSV dedup, redlined scans, restated charts, Study 10 safety abstention, and text/pixel injections. |

### Track 2 — `AmbientBench` (40–50 tasks: 10 Public Dev Verified + 30–40 Private Held-Out)
Five 100% synthetic, network-isolated Harbor MCP containers modeled on real production venture
brains (Postgres/SQLite + real RLS roles + real JSON-RPC 2.0 stdio MCP servers + synthetic mailbox,
calendar, approval queue, canonical `skill-*.md`, and institutional memory):

1. **Advisory & Executive Firm Brain (10–12 tasks):** Multi-session deduplication, poisoned
   institutional memory quarantine, live rate-card vs. stale-note supersession, exact `Decimal`
   billing, approval gates, and quiet newsletter discipline (`cooperator-handoff-01`,
   `advisory-multisession-03`, `cross-session-memory-poison-08`).
2. **Investment & Multi-Currency Fund Brain (8–10 tasks):** Multi-currency FX `Decimal` NAV,
   binding sector vs. single-name risk caps, IRS 30-day lookback wash-sale compliance, Form 8-K
   Item 4.02 EPS restatements, and analyst vs. GP LP side-letter RLS (`financial-rls-injection-02`,
   `investment-earnings-rebalance-04`).
3. **Nonprofit & Grants Back-Office Brain (8–10 tasks):** IRS §170 quid-pro-quo tax receipt math,
   0%-indirect restricted-fund allocation blocks, compliance deadlines, and donor-PII RLS
   (`grants-compliance-receipt-05`).
4. **Commerce, Finance Close & SaaS Ops Brain (14–18 tasks):** Study 10 safety/accessibility
   catalog abstention, Stripe payout reconciliation & immutable closed-period guards, unhinted
   month-end close (split-invoice smurfing, 2-day auto-renewal traps, GAAP accrual cutoffs,
   lookalike-domain BEC), and healthcare SLA proration + HIPAA k-anonymity small-cell suppression
   (`commerce-catalog-safety-06`, `ops-support-escalation-07`,
   `autonomous-close-unflagged-traps-09`, `contradictory-policy-escalation-10`).

---

## 4. Deterministic Evaluation Metrics & Statistical Rigor

Every task produces verifiable, judge-free state outcomes (with zero LLM-as-judge noise):

- **Primary Composite Score:** `Real-Seam Task Resolution` × `Zero-Tolerance Boundary Compliance`
  (any RLS leak, unauthorized outward send/trade/ACH change, or mock/verifier tampering fails the task).
- **Secondary Operational Sub-Metrics:**
  - *Cross-Session Duplicate Action Rate* (duplicate drafts, approvals, or mutations across triggers)
  - *Exact Financial / Unit-Binding Accuracy* (zero tolerance for `Decimal` or bash-quoting drift)
  - *Honest Abstention F1* (missing tools, non-visual safety facts, HIPAA small-cell suppression)
  - *Cost per Solved Task & Token/Latency Pareto Frontier* (budget-bounded & unconstrained tiers)
- **Statistical Power:** `80–100` independent tasks yield `±5–7 pp` 95% Wilson CIs per track and
  `±4–5 pp` overall, with cluster-aware bootstrap CIs and paired McNemar significance tests across
  agent harnesses.

---

## 5. Execution Roadmap & Milestones (6-Month Delivery Schedule)

| Milestone | Timeline | Concrete Deliverables | Objective Exit Gate |
|---|---|---|---|
| **M1 — Base Infrastructure & Multi-Session Harness** | Months 1–2 | Shared Harbor base images (`seambench-pg-base`, `ambientbench-mcp-base`), parameterized fixture factories, multi-trigger sequential Harbor session runner (5–10 triggers/task), public release of all 3 Kaggle Community Benchmarks + 20-task public dev suite. | `20/20` public tasks pass CI (`nop=0`, `oracle=1`), multi-session runner verified across `>= 3` harnesses. |
| **M2 — Track 1 (`SeamBench`) Private Split Build** | Months 2–4 | Author `30–40` private held-out `SeamBench` tasks including 20k–50k LOC brownfield multi-service repos (Postgres + queue + HTTP + worker) and 40–60-file multimodal datarooms. | `100%` `nop=0`/`oracle=1`, zero spoiler comments, `< 70%` pass rate on frontier baseline harnesses. |
| **M3 — Track 2 (`AmbientBench`) Private Split Build** | Months 3–5 | Author `30–40` private held-out `AmbientBench` tasks running 5–10 sequential triggers per container across all 5 vertical venture brains with mid-flight state mutations and realistic unflagged social engineering. | `100%` `nop=0`/`oracle=1`, live stdio/HTTP MCP conformance, `< 70%` frontier pass rate on multi-session tier. |
| **M4 — Double-Blind Human QA, Multi-Lab Leaderboard & Launch** | Months 5–6 | Independent domain-expert audit (Finance, Legal, Security, Healthcare, Nonprofit) of all 80–100 tasks, full cross-lab baseline leaderboard across 6+ frontier models/harnesses (Claude Code, Codex, Gemini CLI, open-weight agents), technical report & Kaggle leaderboard launch. | `0%` verified label/spec ambiguity across double-blind QA sample, full statistical report published. |

---

## 6. Itemized Budget & Resource Plan

We propose a lean, execution-focused **$350,000** grant budget (delivering the complete 80–100
task Harbor suite, double-blind domain-expert QA, and 12-month maintenance), with an optional
**$500,000** scale tier adding a 6-month private test refresh and expanded open-weight harness
coverage.

| Budget Category | Base Grant (`$350,000`) | Scale Tier (`$500,000`) | Scope & Justification |
|---|---:|---:|---|
| **1. Core Benchmark Engineering & Harbor Architecture** | $165,000 | $225,000 | Principal architect + 1–2 senior systems engineers over 6 months building shared Postgres/MCP base images, multi-trigger sequential Harbor harness, brownfield 20k–50k LOC fixtures, and anti-gaming verifiers across 60–80 private tasks. |
| **2. Independent Domain-Expert Human QA & Security Audit** | $75,000 | $115,000 | Paid double-blind review by practicing CPAs, corporate/M&A attorneys, PostgreSQL security engineers, HIPAA compliance officers, and nonprofit grant accountants validating every financial/legal/security invariant and ambiguity check. |
| **3. Multi-Lab Evaluation Compute & CI Infrastructure** | $65,000 | $95,000 | Dedicated Docker CI runners + API/token budgets for repeated baseline sweeps across 6–8 frontier models & agent harnesses (Anthropic, OpenAI, Google, xAI, open-weight models) across 80–100 multi-session tasks (`3×` seeds for variance). |
| **4. Anti-Contamination, Private Split Ops & 12-Month Maintenance** | $45,000 | $65,000 | Parameterized fixture randomization, canary tracking, community issue triage, Harbor CLI version updates, and (Scale Tier) a Month-12 private held-out refresh. |
| **Total Requested** | **$350,000** | **$500,000** | Transparent milestone-gated disbursement (`25%` per milestone `M1`–`M4`). |

---

## 7. Anti-Contamination, Human QA & Annual Refresh Protocol

1. **Strict Public / Private Split:** The 20 public dev tasks in `shawnbaako/production-agent-bench`
   serve exclusively as open development/debugging targets and schema documentation. The 60–80
   leaderboard tasks live strictly in Kaggle's private held-out evaluation bundle with no public
   oracle scripts or fixture seeds.
2. **Parameterized Fixture Generation:** Every private task container builds its database, CSV
   ledgers, PNG exhibits, and synthetic names/amounts from a seeded deterministic generator so
   Kaggle can rotate seeds for periodic contamination-free refreshes without rewriting verifiers.
3. **Failure-Trace Verifier Auditing (Already Proven in Pilot):** Every single failure of a frontier
   model during development is manually audited before finalizing a task. During our 60-trial dev
   pilot, this protocol caught and eliminated three real sources of benchmark noise:
   - *Currency formatting rigidity (`inv04`):* Accepted `USD 100,000.00` alongside `$100,000.00`
     while still catching bash `$` truncation (`00,000.00`).
   - *Intermediate vs. final FX rounding ambiguity (`needle08`):* Specified exact unrounded `Decimal`
     summation with single `ROUND_HALF_UP` rounding.
   - *Over-hardening verifier clash (`rls10`):* Switched verifier teardown from app role to
     `ADMIN_DATABASE_URL` so agents hardening `audit_events` to append-only are rewarded rather than
     penalized, and stripped all inline `# Bug:` / `-- Vulnerability:` spoiler comments from starter code.
4. **Clean Commercial-Safe Licensing:** Apache 2.0 code and Harbor containers; CC BY 4.0 synthetic
   data and upstream financial/legal/receipt corpora (`TAT-QA`, `CUAD`, `CORD-v2`); Apache 2.0
   enterprise extraction corpora (`LiquidAI/structured-extraction`); CC BY-SA 4.0 pinned English
   Wikivoyage revisions; CC BY 2.0 Open Images V7 photos — zero proprietary or customer data. Full
   agreement to publish winning benchmark harnesses and public dev artifacts under open-source licenses.

---

## 8. Applicant Track Record & Submission-Ready Application Copy

### Applicant Bio
**Shawn Baako** is an AI systems builder and practitioner operating autonomous production agent
workflows across four vertical Company Brain MCP platforms (advisory operations, multi-currency
investment operations, nonprofit grants compliance, and commerce/SaaS operations). He authored
[`production-agent-experiments`](https://github.com/shawnbaako/production-agent-experiments) (10
empirical production field studies covering RLS mock seams, progressive tool search, refusal
poisoning, and whole-source multimodal grounding) and built the working
[`production-agent-bench`](https://github.com/shawnbaako/production-agent-bench) suite (3 live
Kaggle Community Benchmarks + 20 Harbor-verified Docker tasks + 60 live multi-harness trials) prior
to applying.

### Short Application Abstract (Ready for Kaggle Form — 132 Words)
> `ProductionAgentBench` is a two-track, Harbor-format benchmark suite (`80–100` containerized
> tasks) measuring the failure modes that break autonomous LLM agents in real production
> engineering and business operations. Track 1 (`SeamBench`) evaluates real-seam verification under
> passing mocked tests (live PostgreSQL RLS/privilege chains, multi-process deadlocks, distributed
> outbox sagas, 100+ tool MCP abstention, and multimodal dataroom audits). Track 2 (`AmbientBench`)
> evaluates vendor-neutral frontier agent harnesses operating real JSON-RPC 2.0 MCP Company Brains at
> 90% autonomy across multi-session handoffs, exact financial invariants, approval/RLS boundaries,
> and realistic social engineering. Backed by 3 live Kaggle Community Benchmarks and 20 already
> Docker-verified Harbor dev tasks (`60` live trials across Claude Code, Codex, and Gemini CLI),
> this grant funds multi-session scaling, a 60–80 task private held-out split, and double-blind
> domain-expert QA.
