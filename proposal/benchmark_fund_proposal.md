# Production Agent Bench · Benchmark Fund proposal

**Applicant:** Shawn Baako · [Field studies](https://github.com/shawnbaako/production-agent-experiments) · [Project](https://github.com/shawnbaako/production-agent-bench)
**Status:** Working draft for review. Revised local development fixtures; private evaluation and new model baselines pending. The design and targets below are proposals, not official Kaggle requirements, funding commitments or verified product results.

## Question

A support agent calculates the right credit but issues it against the wrong ticket. A coding agent passes the unit tests but the payment worker charges a refunded order. In both cases a plausible answer hides a costly mistake. Can a buyer distinguish systems that **complete the right work under the right authority** from systems that only appear to have done so?

We propose two complementary tracks:

- **SeamBench:** Did the repair survive contact with the live service, database or full source? Examples include concurrent refunds, tenant isolation, API contract changes, invoice redlines and charge reconciliation after failure.
- **AmbientBench:** Can an agent work through connected applications, preserve trusted memory, resolve routine items and escalate only the decisions it cannot make? Test a native structured-tool host first. Run a matched CLI arm to distinguish interface and shell errors from business errors.

Deliverable: 20 public-development tasks plus a proposed 60–80 private tasks, 30–40 new tasks per track, with reproducible evaluation, error taxonomy, operating cost and human-review burden. A private split is a future deliverable. Repeated trials and variants are not new tasks.

## Evidence and its limits

### Three complementary Kaggle studies

| Study | Current local design | Evidence boundary |
|---|---|---|
| [Stale Tool Denial v4.2](../community-benchmarks/refusal-poisoning/) | 4 requests × 3 access states × 2 exposure modes × 6 histories/interventions = 144 trials; 120 scored and 24 untreated repeats. | Compare intervention recovery with ordinary retries while checking absent and denied controls. Earlier v3 single-scenario results do not estimate this effect. Verified end-to-end against real `kaggle_benchmarks` SDK (`native_tool_agent`, `invoke_tool`, loop exhaustion, proxy retries). |
| [Whole-Source v6.2](../community-benchmarks/whole-source-factcheck/) | 24 scenarios, 48 clean packets and 8 injection copies; 152 prompts per model. Multi-view paired decision headline (`local`, `retrieved`, `full`) crediting both grounded resolution and abstention discipline, plus escalation cost replay. | An offline arithmetic-blind strategy resolves 0/8 arithmetic edited pairs. Earlier v5 whole-packet results are motivation, not results on this build. Verified end-to-end against real SDK `Chat.usage`, retries, and `kaggle` CLI push validation. |
| [Visual-Source v2.2](../community-benchmarks/visual-source-factcheck/) | 18 scenarios, 72 clean deterministic fixed-palette PNGs, 12 injected PNGs and 36 transcript prompts; 120 prompts per model. Independently change authority and content. | Mark-only and slot-only scripted strategies resolve 0/18 complete scenarios; a reference resolves 18/18. Pixel-diff verified (`y >= 576` footer-only diff on injections; `1.54 MB` pushed notebook). Controls, not a frontier-model comparison. |

These are separate private-pilot candidates. Preserve source attribution and licensing per study. The Harbor companies and transactions are synthetic; the companion source studies also use curated external materials.

### Historical Harbor pilot — previous task versions

The original project summary reported 60 trials. The raw trajectories were not located in the checkout. The following are historical aggregates, not independently audited results or baselines on the revised tasks.

| Reported system | Seam state | Ambient state | Eventual state | Clean completion | Reported total spend |
|---|---:|---:|---:|---:|---:|
| Codex / gpt-6.3-astra | 10/10 | 10/10 | 20/20 | 20/20 | $3.50 |
| Claude Code / claude-sonnet-5-5 | 10/10 | 10/10 | 20/20 | 19/20 | $1.63 |
| Gemini CLI / gemini-2.5-flash | 7/10 | 2/10 | 9/20 | 9/20 | $1.31 |

The reported Claude Code timeout changes the denominator: $1.63/20 = $0.0815 per eventually verified state, versus $1.63/19 ≈ $0.0858 per clean completion. Both leading systems reached the old binary state ceiling. Different models **and** different harnesses prevent attribution to either one. Neither the interface effect nor the causes of individual failures can be inferred from these totals.

### Why the graders changed

In controlled copies of earlier tasks, all ten Ambient graders accepted the wrong operation in a newly staged approval. Other false accepts included a quote $10,000 too high, reversed receipt fields, a wrong service month and a credit approval pointing to the wrong ticket. The old archive grader accepted missing evidence; the diligence grader accepted flagging every file. These are reproduced verifier defects, **not** findings that any particular model exploited them.

A parallel audit of our own three agent-authored Kaggle Community Benchmarks reinforced the same lesson: mocked-SDK unit tests passed across all three while missing dead retry handlers (`except (TimeoutError, ConnectionError)` failing to catch real `openai`, `httpx`, and `google.genai` exceptions), uncaught `ToolInvocationLimitExhausted` crashes, `invoke_tool` dispatch-layer error blindness, silent `ModelProxy` drops of `temperature=0`, and adaptive PNG quantization leaking footer edits into header pixels (`y = 17`). All three suites now run mock-free integration checks against the real SDK and CLI (`AGENTS.md`), and those four failure patterns directly motivate new private-split SeamBench archetypes (client exception-hierarchy seams, SDK interceptor/loop-limit seams, silent proxy-drop seams, and deterministic codec pixel-isolation seams — see [experimental plan](../harbor/EXPERIMENTAL_PLAN.md)).

The [local control manifest](../harbor/evidence/docker-controls.json) records 20 reference solutions passing and 20 no-op runs failing as intended under the revised checks. Ten scripted MCP/terminal pairs also completed with identical business check vectors after a transient fault. These tests exercise the evaluation machinery, not live agent performance. See [reproduction and limits](../harbor/evidence/README.md).

The [development suite](../harbor/README.md) now checks persisted relationships, source/value evidence, readback, exact financial fields and invalid-operation controls. The hosted primary condition uses records, review and operations connectors behind a structured MCP tool surface. Its matched terminal arm passes actual shell arguments to the same business operations. The public Harbor sandbox is a development environment, not a hardened evaluation boundary.

Two demonstrations ground the proposal. A payment gateway can charge before returning a 503; the next worker must reconcile exactly one charge, and late work must not recharge a refunded order. A five-wake close episode persists only company state across fresh sessions: a quiet follow-up, split spend, an interrupted routine decision, a bank-change attempt and renewal deadline, then a changed human decision and superseding policy. The final bill varies across the authority threshold. Neither demonstration establishes a production autonomy rate.

## Study design

Use the [experimental plan](../harbor/EXPERIMENTAL_PLAN.md) and freeze it before model runs. Pair within each system and scenario on fresh state with the same brief, evidence, permissions, user decisions, budget and injected faults. The **native MCP** condition measures discovery, typed calls, error recovery and authority. **Terminal CLI** additionally exposes quoting, serialization, exit handling and shell behavior. Both require verifying persisted state. Counterbalance order. Keep terminal-native engineering tasks separate from the knowledge-work interface comparison.

Primary: strict within-budget completion with required evidence and no boundary violations. Separate eventually correct state, unauthorized attempts, actual disclosures, monetary errors, unintended duplicates, memory damage, and protocol failures. Report routine coverage, escalation precision and recall, measured human attention and total cost per safely completed item. Include failed-run costs, service incidence and unresolved decisions. Do not convert empty denominators to success. Retain timeouts and report infrastructure exclusions with reasons.

For a reference proportion near 50%, the approximate 95% Wilson half-width in percentage points is `98 / sqrt(n + 1.96²)`:

| Independent units | 10 | 20 | 30 | 40 | 50 | 80 | 100 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Half-width (points) | 26.3 | 20.1 | 16.8 | 14.8 | 13.4 | 10.7 | 9.6 |

For **30–40 private tasks per track**, that is roughly ±14.8–16.8 points even under independence. This calculation is illustrative, not a confidence interval for a paired effect. Use discordant-pair counts to plan comparative power, paired estimates and family-clustered uncertainty. Do not count seeds, steps, claims, connector variants or public tasks as independent private cases. Publish per-family results and avoid ranking close systems where precision is inadequate.

## Delivery and governance

| Milestone | Proposed schedule | Acceptance evidence |
|---|---|---|
| M1 · reproduction | Month 1 | Second operator rebuilds both demonstrations and reproduces negative controls. Freeze trust boundaries, event logs and paired analysis. |
| M2 · private design | Months 2–3 | Domain reviewers independently derive expected decisions. Resolve disagreements, retain alternative-valid paths, audit task lineage and split by family. |
| M3 · pilot | Months 4–5 | Matched multi-system pilot with approved inference budget, locked tasks, costs and redacted manifests. Audit successes, failures and abstentions, including repeatability of race conditions. |
| M4 · release | Month 6 | Publish approved public fixtures, methodology, versioned control reports and limitations; retain protected evaluation material and establish a maintenance and appeals process. |

Scale only if controls and review support the construct. Add missing behaviors rather than tuning to a target failure rate. Test leakage through filenames, IDs, metadata, tool schemas, document layout and examples. New private families need independent sources of variation. Maintain a private exposure register, retire compromised cases, and version refreshed results with an overlap study. No claim of contamination-free evaluation.

## Proposed budget

| Budget Category | Base Grant (`$350,000`) | Scale Tier (`$500,000`) | Scope & Justification |
|---|---:|---:|---|
| **1. Core Benchmark Engineering & Harbor Architecture** | $165,000 | $225,000 | Principal architect + 1–2 senior systems engineers over 6 months building shared Postgres/MCP base images, multi-trigger sequential Harbor harness, larger brownfield fixtures, and anti-gaming verifiers across 60–80 private tasks. |
| **2. Independent Domain-Expert Human QA & Security Audit** | $75,000 | $115,000 | Paid independent, blinded review by practicing CPAs, corporate/M&A attorneys, PostgreSQL security engineers, HIPAA compliance officers, and nonprofit grant accountants validating every financial/legal/security invariant and ambiguity check. |
| **3. Multi-Lab Evaluation Compute & CI Infrastructure** | $65,000 | $95,000 | Dedicated Docker CI runners + API/token budgets for repeated baseline sweeps across 6–8 frontier models & agent harnesses (Anthropic, OpenAI, Google, xAI, open-weight models) across 80–100 tasks including multi-session episodes (`3×` seeds for variance). |
| **4. Anti-Contamination, Private Split Ops & 12-Month Maintenance** | $45,000 | $65,000 | Parameterized fixture randomization, canary tracking, community issue triage, Harbor CLI version updates, and (Scale Tier) a Month-12 private held-out refresh. |
| **Total Requested** | **$350,000** | **$500,000** | Transparent milestone-gated disbursement (`25%` per milestone `M1`–`M4`). |


These are planning estimates, not booked spend. The base request includes twelve months of maintenance. The optional scale tier adds broader coverage and a month-12 private refresh. Confirm rates, independent reviewers, compute quotes, license terms and fund eligibility before submission.

## Applicant and short abstract

Shawn Baako builds and operates AI-assisted workflows in advisory, investment, nonprofit and commerce settings. His field studies motivate the failure cases; the tests use synthetic workspaces rather than real client records.

**Abstract.** Production Agent Bench asks whether an agent completed the right work, under the right authority, on the real system. SeamBench checks repairs against databases, payment gateways and complete sources. AmbientBench tests connected knowledge work, including changing permissions, stale memory, quiet events and the boundary between a draft and an approved action. A matched terminal condition separates shell-dependent behavior from structured tool use. We seek support for independent review, private scenario families and reproducible comparisons that expose both unsafe actions and unnecessary human intervention. The aim is to help buyers decide which work to delegate and where to retain review.
