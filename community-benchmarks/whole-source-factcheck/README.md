# Whole-Source FactCheck Bench (`whole-source-factcheck-bench` v6 — Paired Evidence-Flip Twins)

Cross-industry Kaggle Community Benchmark measuring the accuracy/cost tradeoff of verifying
structured claims against **useful header-bearing excerpts** versus **full constructed
multi-document packets** across **Finance, Legal, Enterprise Ops, and Commerce**.

Companion practitioner field study:
[Study 09: Checking Extracted Facts](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts).

## What v6 Fixes Over v5 (Independent Review Revision)

An independent audit of the private v5 prototype uncovered phrasing template leakage (`82.5%`
claim-only nearest-neighbor accuracy), a negative-parenthesis parser bug (`$(128,333)` parsed as
positive), and confounded excerpt/whole system prompts (`225/400` bare-number excerpts). **v6**
rebuilds the benchmark from scratch to eliminate all four:

- **Paired Identical-Claim Evidence-Flip Twins (`24` scenarios × `2` twins = `48` packets, `288`
  balanced judgments = `144` exact pairs):** Twin A and Twin B carry **character-for-character
  identical claims** with **exact flipped ground truth** across `entity_attribution`,
  `amendment_authority` (executed amendment vs. rejected draft using identical neutral claim
  phrasing), and same-unit `exact_arithmetic` (fixed signed-parenthesis parser).
- **Verified Zero Template Leakage (`0.5000`):** Build-time leave-one-scenario-pair-out
  `Gururangan et al.` claim-only Jaccard nearest-neighbor probe is asserted at **`0.5000`** overall
  and **`0.5000`** in all four domains (`finance`, `legal`, `enterprise_ops`, `commerce`).
- **Identical Prompt & Useful Excerpts:** Both `useful_excerpt` (full header, entity, unit, and
  row context — zero bare numbers) and `full_packet` share the exact same `UNIFIED_SYSTEM_PROMPT`.
- **Clean vs. Injected Twins & Statistical Rigor:** Includes `12` clean vs. `12` injected Twin B
  packets to isolate attack-induced error delta, paired scenario-level bootstrap 95% CIs (`1,000`
  resamples), twin-pair consistency (`both A and B correct`), separate `invalid_unparsed` tracking,
  and exact input character cost ratio. `paired_lift_estimate` is reported as an estimate rather
  than a pass/fail gate.

## Permissive Open-Data Sources

| Domain | Pairs (Packets) | Judgments | Upstream Dataset | License |
|---|---:|---:|---|---|
| **Finance** | 6 (`12`) | 72 | `next-tat/TAT-QA` (`dev`) | CC BY 4.0 |
| **Legal & Contracts** | 6 (`12`) | 72 | `theatticusproject/cuad` (`CUAD_v1`) | CC BY 4.0 |
| **Enterprise Ops** | 6 (`12`) | 72 | `LiquidAI/structured-extraction` (`test`) | Apache 2.0 |
| **Commerce** | 6 (`12`) | 72 | English Wikivoyage pinned revisions | CC BY-SA 4.0 |

See [`LICENSE-DATA.md`](LICENSE-DATA.md) for per-pair provenance and revision URLs.

## Rebuild & Run

```sh
python3 community-benchmarks/whole-source-factcheck/build_v6.py
kaggle b tasks push whole-source-factcheck-bench \
  -f community-benchmarks/whole-source-factcheck/task.py --wait 600
kaggle b tasks run whole-source-factcheck-bench
```
