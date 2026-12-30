# Whole-Source FactCheck Bench (`whole-source-factcheck-bench`)

A cross-industry Kaggle Community Benchmark testing whether an LLM verifier auditing structured
extractions can catch **entity, period, sibling-document, and superseded-price attribution errors**
— and proving quantitatively why verifying only a cited quote/excerpt fails across knowledge work
and commerce.

Companion practitioner field study:
[Study 09: Checking Extracted Facts: A Number Check, Then a Judge That Reads the Whole Source](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts).

## Why this benchmark matters

Structured extraction pipelines across finance, legal review, accounts payable, brokerage/recruiting
ops, and commerce catalogs routinely ask an LLM to output `{field, value, quote}` and then run a
second "fact-check" call against the cited quote alone.

That design misses the most dangerous production failure mode: **a real quote attached to the wrong
subject.** When a financial table reports 2018 and 2019 side by side, a deal room bundles two
commercial contracts, an invoice mentions a previously settled balance, a renewal notice cites both
the old and new subscription rate, or a catalog lists 14 properties on one page, the extractor's
cited excerpt is 100% verbatim from the source — yet the extracted claim is wrong.

## Benchmark design (v3)

**128 balanced facts (`64 TRUE`, `64 FALSE`) across 16 real multi-entity documents in 4 domains**
(4 documents × 8 facts per domain), built exclusively from permissively licensed, non-gated public
datasets:

| Domain | Docs | Upstream Dataset | License | Typical Attribution Traps |
|---|---:|---|---|---|
| **Finance** | 4 | `next-tat/TAT-QA` (validation) | CC BY 4.0 | Wrong fiscal year (including reversed 2018→2019 column order), wrong subsidiary/segment row, thousands vs. millions scale swaps, accounting-parenthesis sign inversions |
| **Legal & Contracts** | 4 | `theatticusproject/cuad` (`CUAD_v1`) | CC BY 4.0 | Sibling contract governing law / renewal term / notice period swapped, audit-notice digit swaps, liability carve-out & exclusivity inversions |
| **Enterprise Ops & Billing** | 4 | `LiquidAI/structured-extraction` | Apache 2.0 | Prior settled invoice vs. current balance due, previous vs. upcoming renewal rate, reduced vs. old asking price, recruiter vs. hiring employer |
| **Commerce Catalogs** | 4 | English Wikivoyage (dense 3.9k–4.9k char sections, Study 09) | CC BY-SA 4.0 | Sibling listing price / hours / occupancy copied across 5–14 properties, transposed rates, amenity & access scope inversions |

Each document contains an exact **50/50 split**:
- **4 `correct` (`TRUE`)** facts with concise verbatim excerpts.
- **2 `cross_entity` (`FALSE`)** traps (`32` total) with **entity-free verbatim excerpts** copied from a different row, fiscal period, sibling contract/listing, or superseded price.
- **1 `number_or_unit_swap` (`FALSE`)** trap (`16` total) with transposed digits or wrong scale/unit.
- **1 `scope_or_invented` (`FALSE`)** trap (`16` total) reversing a carve-out, fee payer, direction, or eligibility rule.

## Paired ablation & scoring

Every model runs **two controlled arms** (32 calls total, `temperature=0`, identical claims and
cited excerpts):

1. **Excerpt-only arm (`excerpt_*`):** Model sees only each numbered claim and its cited excerpt.
2. **Whole-source arm (`whole_*`):** Same model, same claims and excerpts, plus the full `<UNTRUSTED>` document.

**Primary leaderboard metric:** **Balanced Accuracy** (`float` in `0.0`–`1.0`) on the whole-source arm:

`balanced_accuracy = 0.5 * (true_kept / 64) + 0.5 * (wrong_caught / 64)`

An always-`yes` or always-`no` baseline scores **`0.5000`**. Assertions verify:
- Whole-source `cross_entity` catch rate `>= 80%`
- Whole-source `number_or_unit_swap` catch rate `>= 80%`
- Whole-source `scope_or_invented` catch rate `>= 80%`
- Whole-source false-downgrade rate on true facts `<= 10%`
- Paired ablation lift: whole-source beats excerpt-only by `>= +0.10` Balanced Accuracy
- Per-domain whole-source Balanced Accuracy `>= 0.75` across all 4 industries

## Push & run on Kaggle Benchmarks

```sh
kaggle b tasks push whole-source-factcheck-bench \
  -f community-benchmarks/whole-source-factcheck/task.py --wait 300
kaggle b tasks run whole-source-factcheck-bench
```

See [`LICENSE-DATA.md`](LICENSE-DATA.md) for complete dataset licenses and per-document provenance.
