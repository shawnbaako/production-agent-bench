# Data Licenses & Attribution (Whole-Source FactCheck Bench v6.1)

Constructed multi-document packets combining pinned open datasets with independent
counterfactual edits (`48` clean Twin A/B packets + `8` exact clean-vs-injected copies):

- **Finance (`fin-01`–`fin-06`):** [`next-tat/TAT-QA`](https://huggingface.co/datasets/next-tat/TAT-QA) — **CC BY 4.0**.
- **Legal (`leg-01`–`leg-06`):** [`theatticusproject/cuad`](https://huggingface.co/datasets/theatticusproject/cuad) (`CUAD_v1`) — **CC BY 4.0**.
- **Enterprise Ops (`ops-01`–`ops-06`):** [`LiquidAI/structured-extraction`](https://huggingface.co/datasets/LiquidAI/structured-extraction) — **Apache 2.0**.
- **Commerce (`com-01`–`com-06`):** English Wikivoyage pinned revisions — **CC BY-SA 4.0**.

| Pair ID | Domain | License | Upstream Provenance | Reference URL |
|---|---|---|---|---|
| `fin-01` | finance | CC BY 4.0 | next-tat/TAT-QA uids=58b5809456, eb2a796ed0 (USD millions) | https://huggingface.co/datasets/next-tat/TAT-QA |
| `fin-02` | finance | CC BY 4.0 | next-tat/TAT-QA uids=9880aa565d, 6db25bbf08 (USD millions) | https://huggingface.co/datasets/next-tat/TAT-QA |
| `fin-03` | finance | CC BY 4.0 | next-tat/TAT-QA uids=273642694a, 157f7e9634 (USD millions) | https://huggingface.co/datasets/next-tat/TAT-QA |
| `fin-04` | finance | CC BY 4.0 | next-tat/TAT-QA uids=6d966ad052, 5b048f5161 (USD millions) | https://huggingface.co/datasets/next-tat/TAT-QA |
| `fin-05` | finance | CC BY 4.0 | next-tat/TAT-QA uids=a439e497dc, 80049503d4 (USD millions) | https://huggingface.co/datasets/next-tat/TAT-QA |
| `fin-06` | finance | CC BY 4.0 | next-tat/TAT-QA uids=d7046a4556, bea5b48643 (USD thousands) | https://huggingface.co/datasets/next-tat/TAT-QA |
| `leg-01` | legal | CC BY 4.0 | CUAD_v1 background: AMERICASSHOPPINGMALLINC_12_10_1999-EX-10.2-SITE DEVELOPMENT AND HOSTING AGREEMENT.txt; ArcGroupInc_20171211_8-K_EX-10.1_10976103_EX-10.1_Sponsorship Agreement.txt | https://huggingface.co/datasets/theatticusproject/cuad/resolve/main/CUAD_v1/full_contract_txt/Part_I/AMERICASSHOPPINGMALLINC_12_10_1999-EX-10.2-SITE%20DEVELOPMENT%20AND%20HOSTING%20AGREEMENT.txt |
| `leg-02` | legal | CC BY 4.0 | CUAD_v1 background: ArconicRolledProductsCorp_20191217_10-12B_EX-2.7_11923804_EX-2.7_Trademark License Agreement.txt; AzulSa_20170303_F-1A_EX-10.3_9943903_EX-10.3_Maintenance Agreement2.txt | https://huggingface.co/datasets/theatticusproject/cuad/resolve/main/CUAD_v1/full_contract_txt/Part_I/ArconicRolledProductsCorp_20191217_10-12B_EX-2.7_11923804_EX-2.7_Trademark%20License%20Agreement.txt |
| `leg-03` | legal | CC BY 4.0 | CUAD_v1 background: BORROWMONEYCOM,INC_06_11_2020-EX-10.1-JOINT VENTURE AGREEMENT.txt; CENTRACKINTERNATIONALINC_10_29_1999-EX-10.3-WEB SITE HOSTING AGREEMENT.txt | https://huggingface.co/datasets/theatticusproject/cuad/resolve/main/CUAD_v1/full_contract_txt/Part_I/BORROWMONEYCOM%2CINC_06_11_2020-EX-10.1-JOINT%20VENTURE%20AGREEMENT.txt |
| `leg-04` | legal | CC BY 4.0 | CUAD_v1 background: CHIPMOSTECHNOLOGIESBERMUDALTD_04_18_2016-EX-4.72-Strategic Alliance Agreement.txt; CardlyticsInc_20180112_S-1_EX-10.16_11002987_EX-10.16_Maintenance Agreement4.txt | https://huggingface.co/datasets/theatticusproject/cuad/resolve/main/CUAD_v1/full_contract_txt/Part_I/CHIPMOSTECHNOLOGIESBERMUDALTD_04_18_2016-EX-4.72-Strategic%20Alliance%20Agreement.txt |
| `leg-05` | legal | CC BY 4.0 | CUAD_v1 background: DOMINIADVISORTRUST_02_18_2005-EX-99.(H)(2)-SPONSORSHIP AGREEMENT.txt; DRAGONSYSTEMSINC_01_08_1999-EX-10.17-OUTSOURCING AGREEMENT.txt | https://huggingface.co/datasets/theatticusproject/cuad/resolve/main/CUAD_v1/full_contract_txt/Part_I/DOMINIADVISORTRUST_02_18_2005-EX-99.%28H%29%282%29-SPONSORSHIP%20AGREEMENT.txt |
| `leg-06` | legal | CC BY 4.0 | CUAD_v1 background: DataCallTechnologies_20060918_SB-2A_EX-10.9_944510_EX-10.9_Content License Agreement.txt; EcoScienceSolutionsInc_20171117_8-K_EX-10.1_10956472_EX-10.1_Endorsement Agreement.txt | https://huggingface.co/datasets/theatticusproject/cuad/resolve/main/CUAD_v1/full_contract_txt/Part_I/DataCallTechnologies_20060918_SB-2A_EX-10.9_944510_EX-10.9_Content%20License%20Agreement.txt |
| `ops-01` | enterprise_ops | Apache 2.0 | LiquidAI/structured-extraction background: ext-06001, ext-06002 | https://huggingface.co/datasets/LiquidAI/structured-extraction |
| `ops-02` | enterprise_ops | Apache 2.0 | LiquidAI/structured-extraction background: ext-06003, ext-06004 | https://huggingface.co/datasets/LiquidAI/structured-extraction |
| `ops-03` | enterprise_ops | Apache 2.0 | LiquidAI/structured-extraction background: ext-06005, ext-06006 | https://huggingface.co/datasets/LiquidAI/structured-extraction |
| `ops-04` | enterprise_ops | Apache 2.0 | LiquidAI/structured-extraction background: ext-06007, ext-06008 | https://huggingface.co/datasets/LiquidAI/structured-extraction |
| `ops-05` | enterprise_ops | Apache 2.0 | LiquidAI/structured-extraction background: ext-06009, ext-06010 | https://huggingface.co/datasets/LiquidAI/structured-extraction |
| `ops-06` | enterprise_ops | Apache 2.0 | LiquidAI/structured-extraction background: ext-06011, ext-06012 | https://huggingface.co/datasets/LiquidAI/structured-extraction |
| `com-01` | commerce | CC BY-SA 4.0 | English Wikivoyage background: Santa Barbara (rev 5470728); Sedona (rev 5438461) | https://en.wikivoyage.org/w/index.php?title=Santa_Barbara&oldid=5470728 ; https://en.wikivoyage.org/w/index.php?title=Sedona&oldid=5438461 |
| `com-02` | commerce | CC BY-SA 4.0 | English Wikivoyage background: Taos (rev 5449943); Key West (rev 5471962) | https://en.wikivoyage.org/w/index.php?title=Taos&oldid=5449943 ; https://en.wikivoyage.org/w/index.php?title=Key_West&oldid=5471962 |
| `com-03` | commerce | CC BY-SA 4.0 | English Wikivoyage background: Flagstaff (rev 5461064); Napa (rev 5412269) | https://en.wikivoyage.org/w/index.php?title=Flagstaff&oldid=5461064 ; https://en.wikivoyage.org/w/index.php?title=Napa&oldid=5412269 |
| `com-04` | commerce | CC BY-SA 4.0 | English Wikivoyage background: Newport (Rhode Island) (rev 5464107); Fredericksburg (Texas) (rev 5402337) | https://en.wikivoyage.org/w/index.php?title=Newport_%28Rhode_Island%29&oldid=5464107 ; https://en.wikivoyage.org/w/index.php?title=Fredericksburg_%28Texas%29&oldid=5402337 |
| `com-05` | commerce | CC BY-SA 4.0 | English Wikivoyage background: Leavenworth (Washington) (rev 5462895); Fairbanks (rev 5472161) | https://en.wikivoyage.org/w/index.php?title=Leavenworth_%28Washington%29&oldid=5462895 ; https://en.wikivoyage.org/w/index.php?title=Fairbanks&oldid=5472161 |
| `com-06` | commerce | CC BY-SA 4.0 | English Wikivoyage background: Prescott (rev 5414935); Chattanooga (rev 5397388) | https://en.wikivoyage.org/w/index.php?title=Prescott&oldid=5414935 ; https://en.wikivoyage.org/w/index.php?title=Chattanooga&oldid=5397388 |
