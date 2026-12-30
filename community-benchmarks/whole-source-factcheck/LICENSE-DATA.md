# Data Licenses & Attribution

All 16 source documents embedded in `task.py` come from permissively licensed, non-gated public datasets:

- **Finance (`fin-01`–`fin-04`):** [`next-tat/TAT-QA`](https://huggingface.co/datasets/next-tat/TAT-QA) (validation split) — **CC BY 4.0**.
- **Legal & Contracts (`leg-01`–`leg-04`):** [`theatticusproject/cuad`](https://huggingface.co/datasets/theatticusproject/cuad) (`CUAD_v1/master_clauses.csv`, SEC EDGAR public filings) — **CC BY 4.0**.
- **Enterprise Ops & Billing (`ops-01`–`ops-04`):** [`LiquidAI/structured-extraction`](https://huggingface.co/datasets/LiquidAI/structured-extraction) (`test` and `test_unseen` splits) — **Apache 2.0**.
- **Commerce Catalogs (`com-01`–`com-04`):** English Wikivoyage pinned revisions via [Study 09](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts) — **CC BY-SA 4.0**.

## Per-Document Provenance

| Source ID | Domain | Upstream Dataset | License | Item Reference |
|---|---|---|---|---|
| `fin-01` | Finance | next-tat/TAT-QA | CC BY 4.0 | table_uid=cbedfa7d1e1d0ba3aa51b369c3969f59 |
| `fin-02` | Finance | next-tat/TAT-QA | CC BY 4.0 | table_uid=658be0c705f43657a86f4182a9e524fd |
| `fin-03` | Finance | next-tat/TAT-QA | CC BY 4.0 | table_uid=d7046a455688707967b8cdc411c16b2d |
| `fin-04` | Finance | next-tat/TAT-QA | CC BY 4.0 | table_uid=b356c7d1cb958fd4522d0248f18290a2 |
| `leg-01` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | EuromediaHoldingsCorp_20070215_10SB12G_EX-10.B(01)_525118_EX-10.B(01)_Content License Agreement.pdf; GopageCorp_20140221_10-K_EX-10.1_8432966_EX-10.1_Content License Agreement.pdf |
| `leg-02` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | EdietsComInc_20001030_10QSB_EX-10.4_2606646_EX-10.4_Co-Branding Agreement.pdf; WaterNowInc_20191120_10-Q_EX-10.12_11900227_EX-10.12_Distributor Agreement.pdf |
| `leg-03` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | TomOnlineInc_20060501_20-F_EX-4.46_749700_EX-4.46_Co-Branding Agreement.pdf; EcoScienceSolutionsInc_20171117_8-K_EX-10.1_10956472_EX-10.1_Endorsement Agreement.pdf |
| `leg-04` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | FulucaiProductionsLtd_20131223_10-Q_EX-10.9_8368347_EX-10.9_Content License Agreement.pdf; GentechHoldingsInc_20190808_1-A_EX1A-6 MAT CTRCT_11776814_EX1A-6 MAT CTRCT_Distributor Agreement.pdf |
| `ops-01` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06075; ext-06095 |
| `ops-02` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06510; ext-06532 |
| `ops-03` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06522; ext-06524 |
| `ops-04` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06013; ext-06029 |
| `com-01` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-089 (Leavenworth (Washington) / Sleep) https://en.wikivoyage.org/w/index.php?oldid=5409165 |
| `com-02` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-121 (Newport (Rhode Island) / Sleep) https://en.wikivoyage.org/w/index.php?oldid=5412584 |
| `com-03` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-026 (Sedona / Sleep) https://en.wikivoyage.org/w/index.php?oldid=5417694 |
| `com-04` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-054 (Gettysburg / See) https://en.wikivoyage.org/w/index.php?oldid=5402758 |
