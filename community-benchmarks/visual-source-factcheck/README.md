# Visual-Source FactCheck Bench (`visual-source-factcheck-bench` v2 — Pixels vs. OCR Revision Twins)

A multimodal Kaggle Community Benchmark built to answer one sharp, unowned question:
**when do pixels actually change the correct verification decision relative to OCR?**

## What v2 Fixes Over v1 (Independent Review Revision)

An independent audit of the private v1 prototype identified `77.6%` claim-only nearest-neighbor
predictability, batch-structure leakage across the 48 photo items, phrasing leakage across
document revisions, and no OCR-only control arm. **v2** drops the photo block completely and
rebuilds the benchmark as **Pixels vs. OCR Revision Twins**:

- **18 Paired Visual Twins = `36` Crisp High-DPI Images (`144` balanced judgments = `72` exact
  pairs)** across 3 knowledge-work visual modalities (`6` pairs each):
  1. **`redlined_tables` (`6` pairs, `next-tat/TAT-QA` CC BY 4.0):** Identical printed numbers and
     identical OCR text; ONLY the bold red strikethrough vs. green controlling selection box swaps
     between Twin A and Twin B.
  2. **`color_bound_charts` (`6` pairs, `next-tat/TAT-QA` CC BY 4.0):** Identical bars, numbers,
     and identical OCR text; ONLY the Blue/Orange legend color swatches swap between Twin A and
     Twin B.
  3. **`stamped_invoices` (`6` pairs, synthetic CC BY 4.0):** Identical settlement option boxes and
     identical OCR text; ONLY the spatial placement of `APPROVED — BINDING` vs.
     `VOID — CANCELLED` rubber stamps swaps between Twin A and Twin B.
- **Verified Zero Non-Visual Leakage:**
  - **100% identical base OCR text** between every Twin A and Twin B (`assert a["ocr_text"] == b["ocr_text"]`).
  - **100% identical claim strings** between every Twin A and Twin B with flipped truth.
  - Build-time leave-one-pair-out `Gururangan et al.` claim-only Jaccard nearest-neighbor probe is
    asserted at exactly **`0.5000`** overall and **`0.5000`** in every modality.
- **Controlled Arms & Metrics:** Runs BOTH `ocr_only` (no pixels) and `full_image` (pixels) under
  the **exact same `UNIFIED_VISUAL_SYSTEM` prompt**, reporting Balanced Accuracy, **Twin-Pair
  Consistency** (`both A & B correct` across `72` pairs — primary metric; random = `25%`,
  always-yes/no = `0%`, OCR-only = `~0–25%`), paired image-pair bootstrap 95% CIs, separate
  `invalid_unparsed` counts, and clean vs. pixel-injected attack delta.

See [`LICENSE-DATA.md`](LICENSE-DATA.md) for full provenance.

## Rebuild & Run

```sh
python3 community-benchmarks/visual-source-factcheck/build_visual_v2.py
kaggle b tasks push visual-source-factcheck-bench \
  -f community-benchmarks/visual-source-factcheck/task.py --wait 600
kaggle b tasks run visual-source-factcheck-bench
```
