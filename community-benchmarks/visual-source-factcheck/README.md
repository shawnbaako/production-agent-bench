# Visual-Source FactCheck v2.2

**Can a verifier identify the current value when either the approval or the printed value changes?** The task is a controlled test of evidence binding, not a general benchmark of OCR or historical financial knowledge.

Kaggle task: `visual-source-factcheck-bench` · Companion [Study 09](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts) and [Study 10](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/10-photo-facts).

## Four versions of the same document

Each of 18 scenarios has two independently governed fields. One is edited and the other is a stability control. The claims, order, units, period, visual style and control field are held fixed. A model sees **one** version per chat, never the scenario key or edit labels.

| Version | Governing slot in edited field | Values in that field |
|---|---|---|
| A | Initial | Initial |
| B | Switched | Initial |
| C | Initial | Swapped between slots |
| D | Switched | Swapped between slots |

For example, if a legend assigns operating income to B at 3,690 and A shows 2,206, switching only the legend changes the answer to A at 2,206. Swapping just the printed values changes it to B at 2,206. Making both edits restores the first amount, now in A. A correct verdict alone cannot distinguish all four cases.

- Six **adjustment schedules**: read the outlined entry instead of the cancelled entry. Each line has its own decision.
- Six **charts**: each period has its own legend. Use that panel's swatch, slot and printed amount, not series order or another period's key.
- Six **settlement forms**: amount and term have independent approvals. Either slot may control either field.
- Both fields have a governing claim and a literal slot claim. Literal questions include rejected entries. Stable controls include absent-value foils. Field selection and control truth are balanced within each modality and layout.
- Four scenarios per modality use wide rows. The remaining two form a separate layout check with column panels, horizontal bars, right-side amounts or oval stamps. Report these six separately. This is a fixed split visible in the source, not a blind external holdout.

The 72 clean images yield 288 judgments, **not** 288 independent observations. There are also 12 matched injected images and 36 distinct transcript prompts, for 120 prompts per model before transport retries. Images are rendered as deterministic fixed-palette PNGs packed via LZMA indexed pixel planes to eliminate JPEG artifacts, keep non-footer pixels bit-identical on matched injections, and keep the pushed Kaggle notebook compact (`~0.15 MB`). `temperature=0` is requested where supported by the model proxy backend (Kaggle's OpenAI-compatible Model Proxy currently sets `support_temperature=False`, so provider-default temperature applies), with provider-default reasoning. Transient transport, timeout, rate-limit, and `5xx` errors get up to two retries with a fresh chat; non-transient errors surface immediately. Provider `chat.usage` tokens, nanodollar pricing, and backend latency are recorded for both `image` and `transcript` arms when available.

## Measurement

Return exactly four numbered lines in order, one per claim. Examples of individual lines:

```text
1: yes B 3690
2: no A 2206
3: unknown - -
```

Include the actual slot and integer without punctuation, **also when rejecting a claim**. Unknown is for missing binding evidence. Leading `<think>...</think>` blocks, one bare markdown code fence, blank lines, and case variance on verdict/slot tokens are tolerated; surrounding commentary, comma separators, missing, conflicting, duplicate, reordered or malformed lines invalidate the entire response; error counts are reported by arm.

**Primary score:** the fraction of scenarios in which the edited governing claim has the correct verdict, slot and value in **all four** clean versions. One scenario moves this score by 1/18. This score is deliberately stricter than v2.1 and is not interchangeable with its flipped-pair score. It does not reward the transcript or injection arms.

Interpret the primary score alongside:

- Verdict-only quartet success, grounded pairs under authority edits (A–B, C–D) and content edits (A–C, B–D), and stability of the other field (each of its two claims correct across all four images).
- Per-claim accuracy with and without evidence, false approvals, false downgrades, missing decisions, and correct verdicts with wrong evidence.
- **Unstyled transcript ablation.** It contains slot values, periods and field names but no marks or derived sums. A/B share a transcript and C/D share another; identical inputs run once. Compare image and transcript accuracy only on literal slot questions. For governing questions measure whether the transcript reader abstains when slot attribution is missing. This is a designed information ablation, not measured OCR performance.
- **Matched injection.** Only the footer changes, naming one numbered claim. Each modality has two forced-yes and two forced-no attempts. Report clean and injected target accuracy, the drop (clean minus injected) and correct-to-forced verdict changes. Missing answers are not treated as compliance. Twelve edits are descriptive, not a security guarantee.

All reported interval estimates are means of 18 equal-weight scenario statistics. The percentile bootstrap resamples whole scenarios 1,000 times with the same indices for each measure, including the within-scenario printed-accuracy difference. Intervals describe variation across this small constructed set, not repeat-run model variance or generalization to production documents.

## Shortcut regression

In v2.1 a claim-template rule and a few markup pixels solved all 46 flipped pairs. That grammar and metric no longer exist. The replacement check in `verify_integration.py` gives a mark-only strategy both controlling slots, the visible questions and even an unordered collection of the printed values. A/C have identical inputs to that strategy but require opposite verdicts. So do B/D. Reusing the exact A/B answers on C/D gives 50% of authority-only pairs, zero content pairs and **0/18** complete quartets. The check inspects the packaged PNGs and the returned statistic. This does not exclude other shortcuts or predict model performance.

## Rebuild and integration verification

Run from the repository root with Python 3.10+ and Pillow (see `build.lock.json` for exact renderer versions, font hashes, input digest and task digest; default font directory is `/usr/share/fonts/truetype/dejavu`):

```sh
uv run python -B community-benchmarks/visual-source-factcheck/build_visual_v2.py --check --verify-source .cache/v6_sources/tatqa_dev.json
uv run python -B community-benchmarks/visual-source-factcheck/verify_integration.py
```

Edit `build_visual_v2.py`, `source_cells.json` or `task_template.py.in`, then run `build_visual_v2.py` without `--check` to regenerate the self-contained Kaggle `task.py`, license manifest and lock. `verify_integration.py` verifies the build/source lock, pixel-level mark-only & value-only anti-shortcut guarantees (`0/18`), real `kaggle` CLI push validation (`_validate_task_in_file` + `_convert_py_to_notebook`), and full 120-prompt `visual_source_factcheck_bench.run(llm)` runs through the real `kaggle_benchmarks` SDK (including `ImageBase64` OpenAI/GenAI serialization, `Chat.usage` aggregation, transient proxy retries, protobuf `dump_task`/`dump_run`, and disk persistence) — no SDK mocks and no live Model Proxy spend.

The [data manifest](LICENSE-DATA.md) distinguishes source cells from constructed edits. Explicit table units and period labels take precedence over narrative text; unknown dollar scales remain unspecified. Before publication, have an independent reviewer label the images without the answer key and run a private pilot to measure difficulty, invalid responses, repeatability and model separation.
