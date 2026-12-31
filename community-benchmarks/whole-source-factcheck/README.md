# Whole-Source FactCheck Bench (`whole-source-factcheck-bench` v6.1 — Independent-Flip Evidence Twins)

Cross-industry Kaggle Community Benchmark measuring the accuracy and input-size tradeoff of
verifying structured claims against **local excerpts** (`local_excerpt`) versus **full constructed
multi-document packets** (`full_packet`) across **Finance, Legal, Enterprise Ops, and Commerce**.

Companion practitioner field study:
[Study 09: Checking Extracted Facts](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts).

## What v6.1 Fixes Over v5 / v6 (Internal Adversarial Design Audit)

Two rounds of internal adversarial design audits caught phrasing-template predictability in v5
(`82.5%` claim-only nearest-neighbor accuracy), a negative-parenthesis parser bug, confounded
bare-number excerpts, and a single-phrase shortcut in v6 (`288/288` predictable when all claim
families flipped together with one amendment status banner). **v6.1** resolves all of them:

- **Independent Single-Family Flips & Unchanged Controls (`24` scenarios × `2` clean twins = `48`
  clean packets + `8` exact clean-vs-injected copies = `56` packets total):**
  - Independently varies `entity_attribution`, `amendment_authority`, and same-unit
    `exact_arithmetic` across all `2^3 = 8` initial states, flipping **only one** targeted family
    between Twin A and Twin B while keeping unchanged stability controls and counterbalancing claim
    display order per pair.
  - Build-time anti-shortcut diagnostics verified on the generated dataset:
    - `claim_only_flipped_nn = 0.5000` (identical claim strings with opposite labels across twins)
    - `status_phrase_on_non_amendment = 0.5083` (status banner no longer predicts non-amendment claims)
    - `distinct_answer_vectors = 34` (`max_single_vector_share = 0.0625`)
- **Non-Degenerate Local-Sufficiency Control (`50%` Local / `50%` Global):**
  - Half of all claims (`local_sufficient = True`) are genuinely verifiable from `local_excerpt`
    alone (and their local excerpts update cleanly across Twin A and Twin B), while the other half
    require full-packet cross-document context. Both slices (`local_sufficient_acc` and
    `global_context_acc`) are reported separately under the exact same `UNIFIED_SYSTEM_PROMPT`.
- **Direct Table Mutation & Explicit Packet Provenance:**
  - Finance (`next-tat/TAT-QA`, CC BY 4.0) mutates the actual rendered Markdown table cells across
    same-`(currency, unit, fiscal_year)` pairs with zero wrapper-vs-table or narrative contradictions.
  - Legal (`CUAD_v1`), Enterprise Ops (`LiquidAI/structured-extraction`), and Commerce (pinned
    English Wikivoyage revisions) pair constructed schedules with pinned background reference
    documents.
- **Decoupled Clean vs. Injected Delta & Statistical Rigor:**
  - Evaluates `8` exact injected copies of clean packets (holding claims, labels, excerpts, and
    document order fixed) to isolate prompt-injection error delta cleanly.
  - Reports flipped-claim twin consistency, unchanged control stability, paired scenario-level
    bootstrap 95% CIs (`1,000` resamples), separate `invalid_unparsed` counts, and the input
    character size ratio (a size measure rather than tokenizer-exact billing).

## Permissive Open-Data Sources

| Domain | Clean Pairs (Packets) | Matched Injected Copies | Upstream Dataset | License |
|---|---:|---:|---|---|
| **Finance** | 6 (`12`) | 2 | `next-tat/TAT-QA` (`dev`) | CC BY 4.0 |
| **Legal & Contracts** | 6 (`12`) | 2 | `theatticusproject/cuad` (`CUAD_v1` background docs) | CC BY 4.0 |
| **Enterprise Ops** | 6 (`12`) | 2 | `LiquidAI/structured-extraction` (`test` background docs) | Apache 2.0 |
| **Commerce** | 6 (`12`) | 2 | English Wikivoyage pinned revisions (background docs) | CC BY-SA 4.0 |

See [`LICENSE-DATA.md`](LICENSE-DATA.md) for per-pair provenance and revision URLs.

## Rebuild & Run

`build_v6.py` automatically downloads and caches pinned upstream sources into `.cache/v6_sources/`
when run from a fresh clone:

```sh
python3 community-benchmarks/whole-source-factcheck/build_v6.py
kaggle b tasks push whole-source-factcheck-bench \
  -f community-benchmarks/whole-source-factcheck/task.py --wait 600
kaggle b tasks run whole-source-factcheck-bench
```
