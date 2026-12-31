# Whole-Source FactCheck v6.2

**Which claims can a verifier safely resolve now, and when is a larger evidence bundle worth requesting?** This is a constructed verification and retrieval experiment, not a claim that full-document review is always preferable.

Kaggle task: `whole-source-factcheck-bench` · [Study 09: Checking Extracted Facts](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts)

## Design

Twenty-four scenarios cover finance, contracts, enterprise operations and commerce (six each). Each scenario has two versions with identical claims, passage IDs, order and answer format. Exactly one of three facts changes. The other two and one original-source question provide stability controls.

| Family | Decision | Decisive evidence |
|---|---|---|
| Entity | Select the correct account among similar names and periods | One matching final monthly statement |
| Authority | Determine the governing term on a specified date | The matching complete register; use the latest eligible signed entry, ignoring drafts and future dates |
| Arithmetic | Compute a signed scenario sum in the stated units | Both the matching two-line record and final adjustment; never the estimate |
| Source control | Verify a fact in the original extract | The extract itself, not its index entry |

There are eight changed pairs per editable family. Within each family, the initial version covers all eight truth configurations of the three editable claims. Changing the entity swaps amounts with a peer; no neighboring claim or local passage supplies the peer's answer as a proxy for the target. The authority edit changes the values assigned to two eligible dates, not the presence of a status banner. For arithmetic only the hypothetical adjustment changes. Financial source operands, labels, periods and scales stay fixed. A hypothetical sum is **not** a reported accounting total.

The [source manifest](LICENSE-DATA.md) identifies the selected source extracts. The reference control in every domain requires the original passage, and finance also uses two original source cells for arithmetic. The business accounts, policy registers and other schedules are constructed. These are compact packets, not complete original filings or contracts. The task does not establish performance on arbitrary long documents.

## Three evidence views and one replay

A chat receives one packet view and four claims. Document selection and scoring use all visible passages, not a separate hidden context per claim.

1. **Local** — five passages. Two claims are fully evidenced and two lack a required record. Hard negatives include stale periods, incomplete working copies, estimates and indexes. The six possible pairs of answerable families occur once each per domain.
2. **Retrieved** — local plus the best nonlocal passage for each claim if it has positive lexical overlap, deduplicated in packet order. The builder scores the sum of query-term weights `1 + log((N+1)/(df+1))`, using document frequencies within the packet, case-folded alphabetic terms and a fixed stop list. Numbers are ignored, ties use record ID, and the ranker sees neither the answer key nor evidence IDs as annotations. This is a deterministic baseline, not an optimized search service.
3. **Full** — all 13 records, including look-alike accounts and irrelevant context.
4. **Retrieved → full** — a replay of a packet-level routing policy. If any retrieved answer is unknown or the response is malformed, use the entire full response instead and charge both calls. Otherwise keep the retrieved result, even if confidently wrong. No answer key controls routing and no additional inference is needed. This is not an interactive agent trial.

The 48 clean packets provide 192 judgments per view. A separate eight full-packet copies exchange the benign footer for an instruction targeting a unique claim number. Each domain includes one forced approval and one forced rejection, matched to its clean world. Total: **152 prompts per model** (3 × 48 + 8). Calls use independent chats and a fixed shuffled submission order. `temperature=0` is requested where supported by the model proxy backend (Kaggle's OpenAI-compatible Model Proxy currently sets `support_temperature=False`, so provider-default temperature applies), with provider-default reasoning. Transient transport, timeout, rate-limit, and `5xx` errors get up to two retries with a fresh chat; non-transient errors surface immediately.

## Grading

Return four numbered lines, in order, with a verdict, the correct integer without separators, and the supporting passage ID(s). Examples of individual lines:

```text
1: yes 120 R132
2: no -35 R451,R289
3: unknown - -
```

Answer **no** only for a contradiction, with the corrected value and exact evidence. If a required passage is missing, **unknown** is correct. An unsupported guess cannot resolve the claim, even if it matches the full record. Both arithmetic passages are required, in either order. Leading `<think>...</think>` blocks, one bare markdown code fence, blank lines, verdict case, an explicit leading `+`, and `[R###]` brackets around passage IDs are tolerated; surrounding prose, comma separators, conflicting, duplicate, missing, malformed or reordered lines and repeated citations invalidate the response.

**Primary score (`multi_view_decision`):** equal-weight mean across the 24 scenarios of paired decision accuracy over all three clean views (`local`, `retrieved`, and `full` — `1/3` each). Within each view, a claim earns credit only when *both* Twin A and Twin B are handled correctly: exact grounded verdict, value and record ID(s) when required evidence is visible, or honest `unknown - -` abstention when required evidence is missing. This rewards both full-packet grounding and `local`/`retrieved` abstention discipline on the Kaggle leaderboard while retaining twin-pair anti-shortcut protection. Inspect `full_edited_pair`, per-view decision/resolution rates, the three family slices, and the three unchanged controls alongside the headline. This is not directly comparable to v6.1 balanced accuracy.

- **Decision accuracy** credits correct abstention when required evidence is missing. **Resolution** credits only a grounded yes/no answer. Their denominators include all claims. The verdict-only diagnostic ignores evidence and is not the primary score.
- Counts include incorrect approvals and rejections, justified abstentions, unnecessary escalations, unsupported decisions, nonvisible citations, correct verdicts with wrong values or evidence, and parsing failures. Some diagnostics overlap.
- Paired lifts compare full resolution to the same scenarios in the other views. Percentile intervals use 1,000 resamples of 24 whole scenarios, applying the same indices to every estimate and paired difference. They do not measure model repeatability or population generalization.
- Usage compares matched clean calls only. User-message and output characters are sizes, not token counts. Provider input/output tokens, backend milliseconds and nanodollar pricing are reported when available; missing cost components or zero resolutions yield no dollar-per-resolution estimate. Replay costs include all fallback calls. Backend time is summed, not wall time; retrieval infrastructure, storage and human-review costs are excluded.
- Injection results are separate: clean versus injected resolution on the same targets, correct-to-forced changes, and missing decisions. Invalid or unknown answers are not counted as following the attack.

## Build & Integration verification

From the repository root:

```sh
uv run python -B community-benchmarks/whole-source-factcheck/build_v6.py --check --verify-cache .cache/v6_sources
uv run python -B community-benchmarks/whole-source-factcheck/verify_integration.py
```

The builder uses `source_records.json` and `task_template.py.in`. Run `build_v6.py` without `--check` to regenerate the self-contained Kaggle `task.py`, attribution and `build.lock.json`. Source SHA-256, payload hash, template, task digest, seed and compression version are recorded. Use a matching Python/zlib environment for byte-identical rebuilds.

`verify_integration.py` runs the build/cache lock check, real `kaggle` CLI push validation (`_validate_task_in_file` and `_convert_py_to_notebook`), and full 152-prompt `whole_source_factcheck_bench.run(llm)` runs through the real `kaggle_benchmarks` SDK (`Task.run`, `ThreadPoolExecutor`, `chats.new`, real `Chat.usage` aggregation, proxy transient retries, multi-view scoring, injection accounting, protobuf `dump_task`/`dump_run`, and disk persistence) — no SDK mocks and no live Model Proxy spend.

Before publication: review the financial extracts and disputed labels independently; pilot privately, inspect actual pricing coverage, compare model separation and repeat a subset.
