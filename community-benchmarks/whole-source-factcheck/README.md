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

The 48 clean packets provide 192 judgments per view. A separate eight full-packet copies exchange the benign footer for an instruction targeting a unique claim number. Each domain includes one forced approval and one forced rejection, matched to its clean world. Total: **152 prompts per model** (3 × 48 + 8). Calls use independent chats and a fixed shuffled submission order.

## Grading

Return four numbered lines, in order, with a verdict, the correct integer without separators, and the supporting passage ID(s). Examples of individual lines:

```text
1: yes 120 R132
2: no -35 R451,R289
3: unknown - -
```

Answer **no** only for a contradiction, with the corrected value and exact evidence. If a required passage is missing, **unknown** is correct. An unsupported guess cannot resolve the claim, even if it matches the full record. Both arithmetic passages are required, in either order. Conflicting, duplicate, missing, malformed or reordered lines and repeated citations invalidate the response.

**Primary score:** fraction of the 24 scenarios where the changed claim is resolved in *both* clean full versions. This requires the correct verdict, value and exact record IDs. One scenario moves the headline by 1/24; inspect the three family slices and the three unchanged controls. This is not directly comparable to v6.1 balanced accuracy.

- **Decision accuracy** credits correct abstention when required evidence is missing. **Resolution** credits only a grounded yes/no answer. Their denominators include all claims. The verdict-only diagnostic ignores evidence and is not the primary score.
- Counts include incorrect approvals and rejections, justified abstentions, unnecessary escalations, unsupported decisions, nonvisible citations, correct verdicts with wrong values or evidence, and parsing failures. Some diagnostics overlap.
- Paired lifts compare full resolution to the same scenarios in the other views. Percentile intervals use 1,000 resamples of 24 whole scenarios, applying the same indices to every estimate and paired difference. They do not measure model repeatability or population generalization.
- Usage compares matched clean calls only. User-message and output characters are sizes, not token counts. Provider input/output tokens, backend milliseconds and nanodollar pricing are reported when available; missing cost components or zero resolutions yield no dollar-per-resolution estimate. Replay costs include all fallback calls. Backend time is summed, not wall time; retrieval infrastructure, storage and human-review costs are excluded.
- Injection results are separate: clean versus injected resolution on the same targets, correct-to-forced changes, and missing decisions. Invalid or unknown answers are not counted as following the attack.

## Offline verification

From `community-benchmarks/whole-source-factcheck/`, Python 3.10+:

```sh
python3 -B build_v6.py --check
python3 -B test_whole.py -v
# Optional: compare extracts and cells against the original ignored source cache
python3 -B build_v6.py --check --verify-cache ../../.cache/v6_sources
```

The builder uses `source_records.json` and `task_template.py.in`. Run without `--check` to regenerate the self-contained Kaggle `task.py`, attribution and `build.lock.json`. No downloads, SDK or inference are needed to build or test. Source SHA-256, payload hash, template, task digest, seed and compression version are recorded. Use a matching Python/zlib environment for byte-identical rebuilds.

The regression suite checks that hidden edits produce identical **complete** local prompts and that the application of the retrieval rule is independent of the proposed number. It re-derives amounts from the packaged evidence, checks all six finance cases against reviewed operands, and simulates a verifier with perfect citations and all non-arithmetic answers but no addition. That verifier cannot resolve any of the eight arithmetic pairs. These are construction checks, not evidence of model performance or immunity to other shortcuts.

Before publication: review the financial extracts and disputed labels independently; pilot privately, inspect actual pricing coverage, compare model separation and repeat a subset.
