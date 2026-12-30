# Data Licenses & Attribution (v5 — 40 Multi-Document Packets / 400 Facts)

All 40 source packets embedded in `task.py` are built from permissively licensed, non-gated public datasets:

- **Finance (`fin-01`–`fin-10`, 30 filings):** [`next-tat/TAT-QA`](https://huggingface.co/datasets/next-tat/TAT-QA) (`dev` and `test_gold` splits) — **CC BY 4.0**.
- **Legal & Contracts (`leg-01`–`leg-10`, 20 SEC contracts):** [`theatticusproject/cuad`](https://huggingface.co/datasets/theatticusproject/cuad) (`CUAD_v1.json` full texts + `master_clauses.csv`) — **CC BY 4.0**.
- **Enterprise Ops & Billing (`ops-01`–`ops-10`, 40 docs):** [`LiquidAI/structured-extraction`](https://huggingface.co/datasets/LiquidAI/structured-extraction) (`test` and `test_unseen` splits) — **Apache 2.0**.
- **Commerce Catalogs (`com-01`–`com-10`, 20 dense sections):** English Wikivoyage pinned revisions via [Study 09](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/09-checking-extracted-facts) — **CC BY-SA 4.0**.

## Per-Packet Provenance

| Source ID | Domain | Upstream Dataset | License | Item Reference |
|---|---|---|---|---|
| `fin-01` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=65284013, 27364269, d7046a45 |
| `fin-02` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=58b58094, ab0835f3, 77610b37 |
| `fin-03` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=5e8ae351, 0551becc, 4bca637f |
| `fin-04` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=cfa6417c, 6b0a3b83, 75fec3ba |
| `fin-05` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=b9dea509, d26d09d7, 2d3af380 |
| `fin-06` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=3b4fab37, 8c6114af, 0ac948a1 |
| `fin-07` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=930920fe, bf530252, 798620f0 |
| `fin-08` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=f00ffe64, 495a4449, 5ce1713d |
| `fin-09` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=8f9110a2, dc59e01b, 2385630b |
| `fin-10` | Finance | next-tat/TAT-QA | CC BY 4.0 | uids=09b859c3, 47cd3cbe, 23c221a2 |
| `leg-01` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | FulucaiProductionsLtd_20131223_10-Q_EX-10.9_8368347_EX-10.9_Content License Agreement.pdf; CybergyHoldingsInc_20140520_10-Q_EX-10.27_8605784_EX-10.27_Affiliate Agreement.pdf |
| `leg-02` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | NeuroboPharmaceuticalsInc_20190903_S-4_EX-10.36_11802165_EX-10.36_Manufacturing Agreement_ Supply Agreement.pdf; GopageCorp_20140221_10-K_EX-10.1_8432966_EX-10.1_Content License Agreement.pdf |
| `leg-03` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | BravatekSolutionsInc_20170418_8-K_EX-10.1_10205739_EX-10.1_Reseller Agreement.pdf; IdeanomicsInc_20160330_10-K_EX-10.26_9512211_EX-10.26_Content License Agreement.pdf |
| `leg-04` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | AgapeAtpCorp_20191202_10-KA_EX-10.1_11911128_EX-10.1_Supply Agreement.pdf; DeltathreeInc_19991102_S-1A_EX-10.19_6227850_EX-10.19_Co-Branding Agreement_ Service Agreement.pdf |
| `leg-05` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | SteelVaultCorp_20081224_10-K_EX-10.16_3074935_EX-10.16_Affiliate Agreement.pdf; EdietsComInc_20001030_10QSB_EX-10.4_2606646_EX-10.4_Co-Branding Agreement.pdf |
| `leg-06` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | PharmagenInc_20120803_8-KA_EX-10.1_7693204_EX-10.1_Endorsement Agreement.pdf; IntegrityMediaInc_20010329_10-K405_EX-10.17_2373875_EX-10.17_Co-Branding Agreement.pdf |
| `leg-07` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | CnsPharmaceuticalsInc_20200326_8-K_EX-10.1_12079626_EX-10.1_Development Agreement.pdf; MusclepharmCorp_20170208_10-KA_EX-10.38_9893581_EX-10.38_Co-Branding Agreement.pdf |
| `leg-08` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | EmeraldHealthBioceuticalsInc_20200218_1-A_EX1A-6 MAT CTRCT_11987205_EX1A-6 MAT CTRCT_Development Agreement.pdf; ConformisInc_20191101_10-Q_EX-10.6_11861402_EX-10.6_Development Agreement.pdf |
| `leg-09` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | WebmdHealthCorp_20050908_S-1A_EX-10.7_1027007_EX-10.7_Content License Agreement.pdf; EtonPharmaceuticalsInc_20191114_10-Q_EX-10.1_11893941_EX-10.1_Development Agreement.pdf |
| `leg-10` | Legal & Contracts | theatticusproject/cuad (CUAD_v1) | CC BY 4.0 | ADUROBIOTECH,INC_06_02_2020-EX-10.7-CONSULTING AGREEMENT(1).PDF; FuelcellEnergyInc_20191106_8-K_EX-10.1_11868007_EX-10.1_Development Agreement.pdf |
| `ops-01` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06502, ext-06510, ext-06532, ext-06546 |
| `ops-02` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06638, ext-06641, ext-06643, ext-06676 |
| `ops-03` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06522, ext-06524, ext-06553, ext-06745 |
| `ops-04` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06646, ext-06647, ext-06664, ext-06715 |
| `ops-05` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06567, ext-06636, ext-06703, ext-06790 |
| `ops-06` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06680, ext-06718, ext-06755, ext-06800 |
| `ops-07` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06045, ext-06048, ext-06085, ext-06164 |
| `ops-08` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06082, ext-06184, ext-06220, ext-06306 |
| `ops-09` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06097, ext-06109, ext-06160, ext-06244 |
| `ops-10` | Enterprise Ops & Billing | LiquidAI/structured-extraction | Apache 2.0 | ext-06009, ext-06012, ext-06038, ext-06065 |
| `com-01` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-068 (Kauai) + wv-063 (Lahaina) |
| `com-02` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-029 (Flagstaff) + wv-049 (Put-in-Bay) |
| `com-03` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-094 (Fairbanks) + wv-024 (Fredericksburg (Texas)) |
| `com-04` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-072 (Santa Barbara) + wv-075 (Napa) |
| `com-05` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-061 (Kailua-Kona) + wv-110 (Williams (Arizona)) |
| `com-06` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-028 (Flagstaff) + wv-113 (Prescott) |
| `com-07` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-025 (Sedona) + wv-064 (Lahaina) |
| `com-08` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-009 (Key West) + wv-101 (Chattanooga) |
| `com-09` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-089 (Leavenworth (Washington)) + wv-026 (Sedona) |
| `com-10` | Commerce Catalogs | English Wikivoyage (Study 09) | CC BY-SA 4.0 | wv-037 (Taos) + wv-121 (Newport (Rhode Island)) |
