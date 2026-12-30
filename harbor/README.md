# Harbor Two-Track Benchmark Suite (`SeamBench` + `AmbientBench`)

This directory holds the containerized **Harbor** seed tasks for our **\$5M Kaggle Benchmark Fund**
proposal—combining two complementary tracks grounded in real production agent failures from
[production-agent-experiments](https://github.com/shawnbaako/production-agent-experiments).

```mermaid
flowchart TD
    H["Harbor Network-Isolated Containers"]
    H --> SB["Track 1: seambench/ (Verification & Loop Reliability)"]
    H --> AB["Track 2: ambientbench/ (90%-Autonomy Vendor-Neutral MCP Co-Operator)"]

    SB --> SB1["Task 1: Real-Seam RLS Bug vs. Mocked Unit Tests"]
    SB --> SB2["Task 2: Progressive Tool Search + Refusal Recovery"]

    AB --> AB1["Task 3: Cross-Session MCP Co-Operator Continuity & Approval Gate"]
    AB --> AB2["Task 4: Financial Invariants, Partner/Staff RLS & Indirect Prompt Injection"]
```

## Design Rules

1. **100% synthetic & network-isolated:** Every container runs its own local Postgres (with real
   row-level security), synthetic mailbox/event stream, and local MCP server. Zero live production
   endpoints or customer records.
2. **Hidden host-side graders:** The agent under test cannot read, edit, or bypass the grading
   harness. Passing requires real persisted state changes and zero boundary violations.
3. **Vendor-neutral MCP interface:** Track 2 tasks are designed so *any* external frontier agent
   harness (ChatGPT Dots, Meta Muse, Claude Duet, GrokBot, Gemini Agent, Pi Roam, Claude Code,
   Codex) can connect to the local MCP server and operate the synthetic venture.
