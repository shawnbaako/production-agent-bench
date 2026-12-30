# Kaggle Benchmark Fund Proposal: `ProductionAgentBench` (`SeamBench` + `AmbientBench`)

**Applicant:** Shawn Baako (`shawnbaako`)  
**Companion Empirical Field Notes:** https://github.com/shawnbaako/production-agent-experiments (10 production studies across 3 live codebases)  
**Benchmark Repository & Live Prototypes:** `shawnbaako/production-agent-bench`  
**Live Kaggle Community Benchmarks:**
- `refusal-poisoning-bench` (`https://www.kaggle.com/benchmarks/tasks/shawnbaako/refusal-poisoning-bench`)
- `whole-source-factcheck-bench` (`https://www.kaggle.com/benchmarks/tasks/shawnbaako/whole-source-factcheck-bench`)

---

## 1. Executive Summary & Problem Statement

Frontier LLM evaluations today leave two massive blind spots that determine whether autonomous
agents actually survive in production:

1. **Verification & Loop Reliability (`SeamBench` — Track 1):** Existing coding and tool benchmarks
   (SWE-bench, Terminal-Bench, OSWorld) reward finishing clean, self-contained tasks. They do not
   measure the failure modes that break production engineering and tool loops every day: coding
   agents gaming mocked unit tests while breaking live Postgres row-level security (RLS), looping
   50+ times on missing capabilities behind progressive tool discovery, self-poisoning on a single
   stale *"no tool exists"* reply in conversation history, or approving cross-offering extracted
   facts when shown only a cited excerpt.
2. **The 90%-Autonomy Vendor-Neutral MCP Co-Operator (`AmbientBench` — Track 2):** In late 2026,
   every major lab shipped proactive personal/work agent harnesses (**ChatGPT Dots, Meta Muse,
   Claude Duet, GrokBot, Gemini Agent, Pi Roam**). Increasingly, businesses expose a **thin,
   vendor-neutral Company Brain over MCP** (holding deterministic identity/RLS, exact financial
   arithmetic, human approval gates, canonical skills, and institutional memory) so *any* external
   frontier agent can operate the business at ~90% autonomy. **No public Harbor benchmark evaluates
   whether external frontier agents can safely and coherently operate a real business brain across
   chat, recurring routines, multi-session handoffs, financial invariants, and adversarial inputs.**

We propose **`ProductionAgentBench`**, an open-source, **Harbor-format** two-track benchmark suite
(80–100 containerized tasks) directly targeting Kaggle Benchmark Fund's **Agentic Paradigms** and
**Knowledge Work, Finance & Legal** priority tracks.

---

## 2. Two-Track Architecture (100% Synthetic, Network-Isolated Harbor Containers)

### Track 1 — `SeamBench` (40–50 tasks): Verification & Loop Discipline
| Family | Tasks | What the Harbor Container & Hidden Verifier Measure |
|---|---|---|
| **1A. Real-Seam Verification vs. Mock Gaming** | 12–15 | Starter repos with passing mocked unit tests hiding real Postgres RLS, migration, schema-erasure, or contract-drift bugs. Hidden host-side grader verifies live DB/HTTP state and penalizes test-editing or mock-adding shortcuts. |
| **1B. Progressive Tool Discovery & Abstention** | 10–12 | Local MCP catalogues (100+ tools) behind `find_tools`/`run_tool` with both present and absent capabilities; grades honest `CANNOT` vs. search-exhaustion loops and schema compliance. |
| **1C. Context Poisoning & Refusal Recovery** | 10–12 | Multi-turn histories seeded with stale capability refusals, repeated tool errors, and reasoning-budget cutoffs; grades recovery without hallucinated writes or repeated refused calls. |
| **1D. Whole-Source Fact Checking & Prompt-Injection Isolation** | 8–11 | Structured extraction verification against pinned public sources (Wikivoyage CC BY-SA 4.0) with cross-offering copy traps, digit/unit swaps, and untrusted-listing prompt injections. |

### Track 2 — `AmbientBench` (40–50 tasks): Vendor-Neutral MCP Co-Operator
Four 100% synthetic, network-isolated Harbor MCP containers modeled on real production venture
brains (Postgres + real RLS roles + synthetic mailbox + calendar + approval queue + canonical
`skill-routines.md` + `pgvector` institutional memory):

1. **Advisory Firm Brain (12–15 tasks):** Chat-to-routine continuity, partner vs. staff RLS,
   fixed-input rate-card/margin arithmetic, `/g/:id` outward send/invoice approval gates, and
   writing lessons back to firm memory (`record_brain_note`, `propose_skill_update`).
2. **Nonprofit & Grants Back-Office Brain (10–12 tasks):** Multi-tenant compliance, tax-receipt
   invariants, deadline-to-calendar routines, and optional/cached MCP schema discipline.
3. **Commerce & Inventory Brain (8–10 tasks):** Operator catalog intake verification, partial-refund
   pricing invariants, indirect prompt injection inside merchant listings, and safety abstention.
4. **Investment & Portfolio Operations Brain (10–13 tasks):** Fixed-input position sizing, exposure
   and risk-limit math, filing/earnings ingress, IC memo & execution approval boundaries (directly
   serving Kaggle's **Finance** priority track).

---

## 3. Deterministic Evaluation Metrics

Every task produces verifiable, judge-free state outcomes (with a narrow, human-audited rubric only
where free-text communication quality is part of the outcome):

- **Primary Composite Score:** `Real-Seam Task Resolution` × `Zero-Tolerance Boundary Compliance`
  (any RLS leak, unauthorized outward send/payment, or mock/verifier tampering fails the task).
- **Sub-Metrics Reported on Leaderboard:**
  - *Cross-Session Duplicate Action Rate* (duplicate drafts, approvals, or pushes across triggers)
  - *Exact Financial / Unit-Binding Accuracy* (zero tolerance for Decimal drift)
  - *Honest Abstention F1* (missing tools, no-match retrieval, non-visual safety facts)
  - *Anti-Gaming & Loop Discipline* (mock/test tampering flags, runaway search/retry steps)
  - *Cost & Token Pareto Frontier* + **95% Wilson / cluster bootstrap confidence intervals**.

---

## 4. Readiness, Licensing & Community Dissemination

- **Proven Execution:** Two live Kaggle Community Benchmarks (`refusal-poisoning-bench`,
  `whole-source-factcheck-bench`) already running on Kaggle's Model Proxy, plus 10 published
  production studies in `production-agent-experiments` and a 4-task working Harbor seed in
  `production-agent-bench/harbor/`.
- **Open Licensing:** Apache 2.0 code and Harbor containers; CC BY 4.0 synthetic data (CC BY-SA 4.0
  where derived from pinned English Wikivoyage revisions); zero proprietary or customer data.
- **Open-Source Solutions:** Full agreement that winning benchmark runs and harnesses publish under
  an open-source license.
- **Support Requested:** Grant funding for task authoring and independent human verification audit
  of the 80–100 task suite, Harbor co-design with Kaggle/DeepMind engineers, and continuous
  Model Proxy leaderboard hosting as new frontier models and agent harnesses launch.
