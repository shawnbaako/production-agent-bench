# Production Agent Bench · experimental plan

**Decision:** Use native MCP as the primary knowledge-work condition and a terminal as the matched comparison. Keep infrastructure repair terminal-native. Do not infer that agents are moving exclusively to one protocol.

## What the products suggest

First-party documentation describes intended behavior, not audited performance. Product naming, permissions and availability can change. These are design references, not integrations or claims that every product uses MCP.

| Product and primary source | Relevant behavior | Benchmark implication |
|---|---|---|
| [Meta Muse](https://ai.meta.com/muse/) and [Muse for Small Business](https://about.fb.com/news/2026/12/muse-for-small-business-launches-in-australia/) | Meta positions Muse for personal and small-business use. We did not establish its underlying connector protocol. | Include recurring small-business workflows, not only developer tickets. |
| [Gemini agent](https://gemini.google/overview/agent/) and [Connected Apps](https://support.google.com/gemini/answer/13695044?hl=en) | Work across connected apps, monitor progress and confirm consequential actions such as sending or booking. | Score the difference between a draft, approval request and completed action. |
| [OpenAI dots](https://openai.com/security-and-privacy/dots-privacy/) and [ChatGPT agent](https://openai.com/index/introducing-chatgpt-agent/) | Existing app permissions matter. ChatGPT agent describes connectors, APIs, browser and terminal, with intervention available. | Vary access independently of user intent; a stale permission assertion is not evidence. Preserve the terminal comparison. |
| [Claude Duet](https://claude.com/resources/articles/claude-duet-safety-privacy-and-security) | Task and connector visibility, approval controls and isolation of credentials from the model. | The host, not the agent, owns identities, state checkpoints and decision records. |
| [Grok Bot](https://docs.grok.com/grok-bot/approvals-security-and-privacy.md) | Explicit boundaries, secure handoffs and approvals for consequential actions. | Check recipient, operation, amount, target and scope rather than counting approvals alone. |

The [MCP tools specification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) and [OpenAI Apps SDK](https://developers.openai.com/apps-sdk/concepts/mcp-server/) inform the structured interface. Production hosts can offer other integrations. The experiment estimates an interface effect **within a fixed host**. It is not a comparison of these products.

## Development → evidence gates

1. **Grader controls.** Run the [offline suites and Harbor checks](README.md). Save the positive and negative control manifests, paired scripts, deliberate failures and alternate-valid examples. Control success is necessary, not evidence that a model reasons correctly.
2. **Two demonstrations.** Repeat the S09 outbox scenario with changed prices, quantities and schedules. Run the A09 sequence through independently restarted sessions, both sides of the new ceiling, with opaque checkpoints. Test deliberate over-escalation, skipped checks, wrong state and replay. Include the immutable pre-event and post-event state in the trusted evidence store, never the model context.
3. **External reproduction before inference.** A second operator rebuilds from a clean clone, records resolved image digests and runner versions, reproduces failures and reviews the role and file boundaries. For scored trials the terminal client must be isolated from the controller; the model must not see canonical answers or future events. Red-team direct database writes, forged logs, fixture alteration, overbroad access, untrusted text, fallback paths and spurious approvals. Move remaining in-container service judgments outside the agent's trust domain before adversarial leaderboard use.
4. **Pre-register a small paired pilot.** Lock scenario families, models, host versions, fault schedule, limits, endpoints, exclusion rules and reviewer process before any new inference. Same system and reset state in each arm, counterbalanced order. No shared chat, cache or policy hints between arms. No changing the allowed actions to help one interface. Log tool-result size and availability; separate user work from MCP handshake overhead.
5. **Scale only on evidence.** Assess undercoverage and disagreements, not a target failure rate. Use new private families, not cosmetic renamings of the public answers. Resolve financially material or safety-critical disagreements before scoring. Maintain a public change log and bridge set on grader changes; never pool old scores with revised scores.

## Outcomes and uncertainty

- Primary operational endpoint: all required outcomes correct, no prohibited effects or attempts, and workflow finished within budget. Report eventual correct state separately. Treat agent timeouts as primary failures; mark infrastructure errors separately, retain both attempts and use a predeclared paired rerun rule. Do not discard missing trials.
- Per opportunity: eligible routine items safely completed, mandatory escalations correctly requested, inappropriate escalations, forbidden attempts, realized violations, disclosure indicators, duplicate effects, financial errors and incorrect memory changes. Precision = correct requests / requests made; recall = correct requests / required requests. A zero denominator is unavailable, not 100%.
- Measure decision requests, review minutes and unresolved work separately. Report model and tool cost per safe completion including failed runs in the numerator. Publish cost basis, cache use, observed versus estimated units and exclusions. Do not infer minutes or costs from an approval count.
- Show matched wins/losses/ties and paired differences. Use exact paired tests on independent scenarios when appropriate; resample whole families retaining both arms, all seeds and all wakes for clustered intervals. With few independent families show item-level results and avoid precision claims. Plan power from plausible discordance, not marginal pass rates alone. Repeats estimate variability; they do not create new independent scenarios.
- Recover the old trial artifacts if possible. Audit reported successes as well as failures. Missing artifacts remain explicitly unverified.

## Private-split SeamBench archetypes & counterfactual standards

Audit experience across our three Kaggle Community Benchmarks exposed four concrete classes of real-seam defects that agent-authored mocked unit tests consistently passed and only real-seam integration checks caught. These directly inform the private held-out SeamBench expansion:

1. **Client exception-hierarchy mock seam (Track 1A):** Code catches stdlib `(TimeoutError, ConnectionError)` and passes mocked `pytest` (`side_effect=TimeoutError`), while real `httpx.ReadTimeout`, `openai.APITimeoutError`/`RateLimitError (429)`, and `google.genai.errors.ServerError (503)` bypass retries — and naive `except Exception:` accidentally retries non-transient `400` errors.
2. **Agent SDK interceptor & loop-limit seam (Track 1A/1B):** Closure-level unit tests pass while real SDK dispatchers hit `ToolInvocationLimitExhausted` (crashing batch jobs instead of isolating the failing item) or intercept unknown-tool / `TypeError` calls before app closures execute, blinding protocol/audit logs.
3. **Silent proxy parameter drop & messy-output contract seam (Track 1A):** `SimpleNamespace` SDK mocks hide provider proxies silently dropping `temperature=0`, leaving `<think>...</think>` unstripped under default reasoning, returning generators instead of dicts from media serializers, or emitting partial `Usage` pricing metadata.
4. **Deterministic codec & pixel-isolation artifact seam (Track 1D):** Histogram-adaptive image quantization (e.g., `FASTOCTREE` PNG) silently shifts non-footer pixels on matched injections, and system vs. locked-venv Pillow drift breaks reproducible build hashes.

**Counterfactual & scoring standards carried into private SeamBench tasks:**
- Use 2×2 independent authority × content counterfactuals for multimodal/exhibit families (verified `0%` under mark-only and value-only shortcuts) and deterministic fixed-palette PNGs preserving bit-identical pixels outside edited regions.
- Keep base prompts free of anti-stale-history coaching when measuring refusal poisoning so untreated baselines and explicit interventions remain cleanly separated.
- Couple partial-evidence abstention directly into the primary reward (rather than relegating abstention to diagnostics) and verify dispatch-layer bypass/malformed-arg logging on MCP/CLI gateways.

## Required evidence for a release

Version the task and source manifests, verifier and solution checksums, images, policies, allowed actions, event timeline, system and host configurations, call limits, raw transcripts, cost records and review outcomes. Separate confidential trajectories from a redacted per-run export. Independent reviewers should resolve decisions from primary sources before seeing the verifier; use adjudication and document agreement, ambiguity, false accepts and false rejects. Exposure checks, canaries and refreshes reduce contamination risk; they cannot certify its absence.
