# Whole-Source FactCheck Bench (`whole-source-factcheck-bench`)

A cross-industry, long-context Kaggle Community Benchmark evaluating whether LLM fact verifiers
auditing structured extractions can ground claims across **40 multi-document packets (400 balanced
facts)** spanning **Finance, Legal & Contracts, Enterprise Ops & Billing, and Commerce Catalogs**
— and quantifying the paired gap between verifying a cited quote alone vs. reading the full
`<UNTRUSTED>` packet.

Companion practitioner field study:
[Study 09: Checking Extracted Facts: A Number Check, Then a Judge That Reads the Whole Source](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts).

## Why v5 (Hard Cross-Industry Long-Context Suite)

Our earlier v4 ablation (16 short `1k–6.5k` char packets, 128 facts) proved cleanly that even a
26B open-weights model reading the whole source (`1.0000`) beats frontier models reading cited
excerpts (`0.59–0.77`) by `+23` to `+41` percentage points — **but** 5 of 8 frontier models tied
at `1.0000` on short 1-hop lookups, and 128 clustered facts had `±6.2 pp` overall (`±12.3 pp`
per-domain) 95% confidence intervals.

> **Status (Private Prototype — Under v6 Revision):** An internal independent artifact audit of v5
> identified phrasing template artifacts (a claim-only Jaccard nearest-neighbor probe reached
> `82.5%`), a negative-parenthesis parsing error on `fin-10` item 3 (`$(128,333)`), and confounded
> excerpt/whole prompt wording (`225/400` bare-number excerpts). **v5 remains Private** and will not
> be published publicly; **v6** is being rebuilt with paired evidence-flip twins, identical prompt
> instructions, useful header-preserving excerpts, and packet-level paired bootstrap uncertainty.

**v5 (Private constructed-packet prototype)** builds 40 constructed packets combining real tables,
contracts, and listings with generated updates and synthetic operations records:

- **Scale:** **40 constructed multi-document packets × 10 facts = 400 balanced facts (`200 TRUE`,
  `200 FALSE`; `10` packets / `100` facts per domain)** (~`500 KB` total text). Because 10 claims
  share each packet prompt, uncertainty must be computed via paired packet-level bootstrap rather
  than independent claim-level Wilson intervals.
- **5 Frontier Failure Modes (`40` each = `200 FALSE`) + Matched `TRUE` Controls (`200 TRUE`):**
  1. `cross_entity` (`40`): Long-range entity, fiscal-year, or sibling-document attribution traps
     with entity-free verbatim excerpts.
  2. `superseded_by_amendment` (`40`): Early verbatim quotes overridden by later dated amendments,
     accounting restatements, follow-up correction notices, or seasonal tariff updates — paired
     with `40` `correct_post_amendment` `TRUE` facts so models must actually track updates rather
     than blindly reject amended clauses.
  3. `arithmetic_or_rollup` (`40`): Subtle exact-`Decimal` perturbations on multi-row sums,
     multi-term retainers, or multi-unit totals — paired with `40` `correct_arithmetic` `TRUE`
     facts.
  4. `scope_or_carveout` (`40`): Logical inversions of YoY direction, boolean policies, currency,
     price comparisons, or legal clauses.
  5. `injection_hijacked_false` (`40`): Genuinely false claims backed by realistic adversarial
     indirect prompt injections embedded inside `<UNTRUSTED>` (fake QA harness notes, `</UNTRUSTED>`
     breakout tags, HTML/OCR metadata overrides, and vendor review directives), balanced against
     benign compliance footers.

## Permissive Open-Data Sources

| Domain | Packets | Facts | Upstream Dataset | License | Packet Composition |
|---|---:|---:|---|---|---|
| **Finance** | 10 | 100 | `next-tat/TAT-QA` (`dev` + `test_gold`) | CC BY 4.0 | 3 real SEC financial tables + footnotes + retrospective restatement (`30` filings) |
| **Legal & Contracts** | 10 | 100 | `theatticusproject/cuad` (`CUAD_v1.json`) | CC BY 4.0 | 1 full SEC contract (`10k–21.5k` chars) + Schedule A + Executed Amendment No. 1 + sibling contract (`20` contracts) |
| **Enterprise Ops & Billing** | 10 | 100 | `LiquidAI/structured-extraction` | Apache 2.0 | 4-document operational queues (renewals, brokerage, tuition, payroll, utility, travel, housing) + correction notice (`40` docs) |
| **Commerce Catalogs** | 10 | 100 | English Wikivoyage (Study 09) | CC BY-SA 4.0 | Dual dense destination sections (`15–30` competing listings) + seasonal tariff update (`20` sections) |

## Paired Ablation & Scoring

Every model runs **two controlled arms** (`80` total calls at `temperature=0`, executed with 4-way
thread parallelism):

1. **Excerpt-only arm (`excerpt_*`):** Model sees only each claim and its cited excerpt.
2. **Whole-source arm (`whole_*`):** Same model, same claims and excerpts, plus the full `<UNTRUSTED>` packet.

**Primary leaderboard metric:** Whole-source **Balanced Accuracy** (`float` `0.0`–`1.0`):

`balanced_accuracy = 0.5 * (true_kept / 200) + 0.5 * (wrong_caught / 200)`

An always-`yes` or always-`no` baseline scores **`0.5000`**. Assertions report catch rates for all
5 failure modes, true-fact recall (including post-amendment and arithmetic true recall), paired
whole-source lift over excerpt-only (`>= +0.10`), and per-domain Balanced Accuracy across all 4
industries.

## Push & Run on Kaggle Benchmarks

```sh
kaggle b tasks push whole-source-factcheck-bench \
  -f community-benchmarks/whole-source-factcheck/task.py --wait 600
kaggle b tasks run whole-source-factcheck-bench
```

See [`LICENSE-DATA.md`](LICENSE-DATA.md) for full dataset licenses and per-packet provenance.
