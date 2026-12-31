# Visual-Source FactCheck Bench (`visual-source-factcheck-bench` v2.1 — Independent Field-Flip Visual Binding Twins)

A multimodal Kaggle Community Benchmark focused on one concrete production question:
**when do pixels actually change the correct verification decision relative to an idealized
plain-text transcript?**

## What v2.1 Fixes Over v1 / v2 (Internal Adversarial Design Audit)

Two rounds of internal adversarial design audits uncovered phrasing/batch-structure predictability
in v1 (`77.6%` claim-only nearest-neighbor accuracy) and a single-pixel / image-height shortcut in
v2 (`144/144` predictable when all claims on an image flipped together from one fixed coordinate).
**v2.1** rebuilds the dataset and verifier to eliminate those shortcuts:

- **Independent Per-Row / Per-Field Flips & Unchanged Controls (`18` clean visual twin pairs = `36`
  crisp images + `6` exact clean-vs-injected copies = `42` images total):**
  1. **`redlined_tables` (`6` pairs, `next-tat/TAT-QA` CC BY 4.0):** Strictly distinct fiscal years
     (`y1 != y2`), real preserved currency/scale (`USD`/`EUR`/`GBP`), complete untruncated row
     labels, mixed left/right red strikethrough vs. green box selections within the same table, and
     varied table heights/column offsets.
  2. **`color_bound_charts` (`6` pairs, `next-tat/TAT-QA` CC BY 4.0):** Identical bars and printed
     values with varied 3-palette encodings, legend placements, and independent legend-swatch flips.
  3. **`stamped_invoices` (`6` pairs, synthetic CC BY 4.0):** Varied `side-by-side` vs. `stacked`
     settlement layouts with `APPROVED — BINDING` vs. `VOID — CANCELLED` stamp placement flips plus
     unchanged control fields.
- **Anti-Shortcut Diagnostics Verified at Build Time:**
  - **Identical base plain text and claim strings** across every clean Twin A and Twin B.
  - `claim_only_all = 0.4444` and `claim_only_flipped = 0.5000` (leave-one-pair-out Jaccard NN).
  - `distinct_answer_vectors = 14` (`max_single_vector_share = 0.1389`), with counterbalanced claim
    display order preserving stable internal `claim_key` IDs.
  - `best_height_plus_1px_exact_vec = 0.3611` (down from `1.0000` in v2).
- **Honest Control Arm & Decoupled Pixel-Injection Delta:**
  - Compares `idealized_plain_text` (explicitly labeled as an idealized plain-text transcript, not
    simulated noisy OCR) against `full_image` under the exact same `UNIFIED_VISUAL_SYSTEM` prompt.
    Unchanged control claims are answerable from plain text while flipped visual-binding claims
    require pixels, making `idealized_plain_text` a genuine non-degenerate baseline.
  - Evaluates `6` exact pixel-injected copies of clean images (holding claims, labels, and layouts
    fixed) to isolate visual prompt-injection error delta cleanly.
  - Reports Flipped-Claim Twin Consistency, Unchanged Control Stability, Balanced Accuracy, paired
    image-pair bootstrap 95% CIs, and separate `invalid_unparsed` counts.

See [`LICENSE-DATA.md`](LICENSE-DATA.md) for full provenance.

## Rebuild & Run

`build_visual_v2.py` automatically downloads and caches `next-tat/TAT-QA` into `.cache/v6_sources/`
when run from a fresh clone:

```sh
python3 community-benchmarks/visual-source-factcheck/build_visual_v2.py
kaggle b tasks push visual-source-factcheck-bench \
  -f community-benchmarks/visual-source-factcheck/task.py --wait 600
kaggle b tasks run visual-source-factcheck-bench
```
