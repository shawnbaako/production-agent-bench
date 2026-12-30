# Whole-Source FactCheck Bench (`whole-source-factcheck-bench`)

Kaggle Community Benchmark ported from
[Study 09: Checking Extracted Facts: A Number Check, Then a Judge That Reads the Whole Source](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts).

## What it measures

When an extraction agent proposes structured facts with a short cited quote, a wrong fact still
carries a real quote—especially when the extractor copied a true price, duration, or address from a
*different* offering on the same page.

This benchmark evaluates **120 scored facts across 12 pinned English Wikivoyage sections** (`84`
verified true, `12` cross-offering copies, `12` invented facts with unrelated real excerpts, and
`12` swapped digits/units) across **two paired arms on the exact same model** (24 calls total):

1. **Excerpt-only arm (`excerpt_*`):** Model sees only each claim and its cited excerpt.
2. **Whole-source arm (`whole_*`):** Same model, same claims, plus the full `<UNTRUSTED>` section.

**Grading:** Fully deterministic (`float` accuracy `0.0`–`1.0` across 120 facts on the whole-source
arm) with explicit assertions checking cross-offering copy catch rate (`>= 80%`), invented fact
catch rate (`>= 90%`), digit/unit swap catch rate (`>= 80%`), false-downgrade ceiling (`<= 10%`),
and paired whole-source vs. excerpt-only comparison.

## Push & run on Kaggle Benchmarks

```sh
kaggle b tasks push whole-source-factcheck-bench \
  -f community-benchmarks/whole-source-factcheck/task.py --wait
kaggle b tasks run whole-source-factcheck-bench
kaggle b tasks publish whole-source-factcheck-bench
```

See [`LICENSE-DATA.md`](LICENSE-DATA.md) for CC BY-SA 4.0 Wikivoyage revision attributions.
