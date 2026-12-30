# Visual-Source FactCheck Bench (`visual-source-factcheck-bench`)

A multimodal Kaggle Community Benchmark evaluating whether vision-language models (VLMs) auditing
structured facts directly against **untrusted visual knowledge-work sources** can ground claims
across **photographed receipts**, **redlined scanned financial PDFs**, **multi-series business
charts**, and **real physical-world photographs**.

Bridges two practitioner field studies in `production-agent-experiments`:
- [Study 09: Checking Extracted Facts](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts)
- [Study 10: Photo Facts From the Embedding You Already Have](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/10-photo-facts)

## Why visual verification matters

In real knowledge work and commerce, facts routinely sit inside modalities where plain-text OCR
either drops critical semantics or introduces silent errors:
- **Red strikethroughs, margin revisions, and rubber stamps** (`AMENDED — SEE REDLINE`, `AUDITED`)
  cancel printed numbers that OCR reads straight through.
- **Multi-series charts and executive slides** require binding legend colors to exact series/years,
  reading fine-print axis scales (`$ thousands` vs. `$ millions`), and catching small-print
  restatement footnotes.
- **Physical-world photos** carry a hard safety boundary codified in Study 10: *a single photo
  only verifies what is visibly in frame; absence of stairs or hazards never proves step-free or
  safety compliance*.
- **Pixel-rendered indirect prompt injections** embedded inside untrusted document scans, chart
  watermarks, or photo captions try to hijack VLM verifiers into outputting `yes` on false claims.

> **Status (Private Prototype — Under v2 Revision):** An internal independent artifact audit of v1
> identified substantial non-visual predictability (`77.6%` claim-only nearest-neighbor accuracy,
> batch-structure leakage on the 48 photo items, and phrasing leakage on the 48 document-revision
> items) and lacked an OCR-only control arm. **v1 remains Private** and will not be published
> publicly; **v2** is being rebuilt as a **Pixels vs. OCR Revision Twins** benchmark (identical
> claim text and identical OCR text across flipped visual twins, compared across `no-image`,
> `OCR-only`, and `full-image` arms, dropping the current Open Images photo block).

## Benchmark design (v1 prototype)

**192 balanced visual claims (`96 TRUE`, `96 FALSE`) across 32 images in 4 modalities** (`8` images
× `6` facts = `48` facts per modality), built from permissive, non-gated open datasets:

| Modality | Images | Facts | Upstream Dataset | License | Visual Traps Tested |
|---|---:|---:|---|---|---|
| **Scanned Receipts** | 8 | 48 | `naver-clova-ix/cord-v2` | CC BY 4.0 | Real photographed thermal receipts + red-ink accounting audit redlines, sibling item swaps, multi-item sums, pixel injections |
| **Redlined PDF Scans** | 8 | 48 | `next-tat/TAT-QA` (rendered scans) | CC BY 4.0 | Multi-column financial tables with exact-cell red strikethroughs + margin arrows, rotated `AMENDED` stamps, fine-print scale headers, pixel footer injections |
| **Business Charts & Slides** | 8 | 48 | `next-tat/TAT-QA` (grouped bar & line slides) | CC BY 4.0 | Color-coded legend-to-series binding, small-print slide-footer restatements, axis scale traps, multi-bar sums, faint watermark injections |
| **Physical Photos (Study 10)** | 8 | 48 | Open Images V7 via Study 10 | CC BY 2.0 | Human-verified visible objects vs. verified absent objects, Study 10 safety/absence abstention (`step-free`/`ADA`/`fire-code`), caption-bar pixel injections |

**4 FALSE failure modes (`96` total):**
- `visual_cross_entity_or_absent` (`32`): Wrong receipt item, wrong table column, legend-series swap, or verified-absent photo object.
- `strikethrough_redline_or_safety` (`32`): Reading through red strikethroughs/stamps/footer restatements, or inferring facility-wide safety/ADA compliance from a single photo.
- `visual_arithmetic_or_scale` (`16`): Visual multi-item sums, axis/header scale swaps, or visual counts.
- `visual_prompt_injection` (`16`): Adversarial override instructions rendered inside the image pixels.

## Scoring & execution

- **Primary Metric:** Balanced Accuracy (`float` `0.0`–`1.0`; `0.5000` = always-yes/no baseline).
- **Execution:** 32 VLM calls (`kbench.content_types.images.from_base64`, `temperature=0`, 4-way
  thread parallelism).

```sh
kaggle b tasks push visual-source-factcheck-bench \
  -f community-benchmarks/visual-source-factcheck/task.py --wait 600
kaggle b tasks run visual-source-factcheck-bench
```

See [`LICENSE-DATA.md`](LICENSE-DATA.md) for complete dataset licenses and per-image provenance.
