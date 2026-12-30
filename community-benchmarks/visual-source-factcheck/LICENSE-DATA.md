# Data Licenses & Attribution (`visual-source-factcheck-bench`)

All 32 visual sources embedded in `task.py` are derived from permissively licensed, non-gated public datasets:

- **Scanned Receipts (`vis-rec-01`–`vis-rec-08`):** [`naver-clova-ix/cord-v2`](https://huggingface.co/datasets/naver-clova-ix/cord-v2) — **CC BY 4.0**.
- **Redlined PDF Scans (`vis-pdf-01`–`vis-pdf-08`):** Rendered from [`next-tat/TAT-QA`](https://huggingface.co/datasets/next-tat/TAT-QA) tables — **CC BY 4.0**.
- **Business Charts & Slides (`vis-cht-01`–`vis-cht-08`):** Rendered from [`next-tat/TAT-QA`](https://huggingface.co/datasets/next-tat/TAT-QA) segment financials — **CC BY 4.0**.
- **Physical Photos (`vis-pho-01`–`vis-pho-08`):** Open Images V7 human-verified images pinned in [Study 10 (`10-photo-facts`)](https://github.com/shawnbaako/production-agent-experiments/tree/main/studies/10-photo-facts) — **CC BY 2.0**.

## Per-Image Provenance

| Source ID | Modality | Upstream Dataset | License | Item Reference |
|---|---|---|---|---|
| `vis-rec-01` | Scanned Receipts | naver-clova-ix/cord-v2 | CC BY 4.0 | validation[0] |
| `vis-rec-02` | Scanned Receipts | naver-clova-ix/cord-v2 | CC BY 4.0 | validation[11] |
| `vis-rec-03` | Scanned Receipts | naver-clova-ix/cord-v2 | CC BY 4.0 | validation[19] |
| `vis-rec-04` | Scanned Receipts | naver-clova-ix/cord-v2 | CC BY 4.0 | validation[21] |
| `vis-rec-05` | Scanned Receipts | naver-clova-ix/cord-v2 | CC BY 4.0 | validation[24] |
| `vis-rec-06` | Scanned Receipts | naver-clova-ix/cord-v2 | CC BY 4.0 | validation[25] |
| `vis-rec-07` | Scanned Receipts | naver-clova-ix/cord-v2 | CC BY 4.0 | validation[26] |
| `vis-rec-08` | Scanned Receipts | naver-clova-ix/cord-v2 | CC BY 4.0 | validation[34] |
| `vis-pdf-01` | Redlined PDF Scans | next-tat/TAT-QA (rendered as scanned PDF page) | CC BY 4.0 | table_uid=1b54b462b06a8786c7b0b63587f93122 |
| `vis-pdf-02` | Redlined PDF Scans | next-tat/TAT-QA (rendered as scanned PDF page) | CC BY 4.0 | table_uid=2385630b7fc9cda435bcc112729ce455 |
| `vis-pdf-03` | Redlined PDF Scans | next-tat/TAT-QA (rendered as scanned PDF page) | CC BY 4.0 | table_uid=273642694aa288fdb17b1f7de9957eaf |
| `vis-pdf-04` | Redlined PDF Scans | next-tat/TAT-QA (rendered as scanned PDF page) | CC BY 4.0 | table_uid=2de1d99e49d6bebc2af2ae5575dc3868 |
| `vis-pdf-05` | Redlined PDF Scans | next-tat/TAT-QA (rendered as scanned PDF page) | CC BY 4.0 | table_uid=34e9805ed7b89d06c59ac3a065dcca54 |
| `vis-pdf-06` | Redlined PDF Scans | next-tat/TAT-QA (rendered as scanned PDF page) | CC BY 4.0 | table_uid=47cd3cbe2a147ee3584ec5227b61321e |
| `vis-pdf-07` | Redlined PDF Scans | next-tat/TAT-QA (rendered as scanned PDF page) | CC BY 4.0 | table_uid=4bca637fa8d11fd4333c8c9844dd4727 |
| `vis-pdf-08` | Redlined PDF Scans | next-tat/TAT-QA (rendered as scanned PDF page) | CC BY 4.0 | table_uid=4f00cc063cb8e99a038d7b4a2f77627b |
| `vis-cht-01` | Business Charts & Slides | next-tat/TAT-QA (rendered as multi-series chart) | CC BY 4.0 | table_uid=58b58094569a43f8804e831c5cda5189 |
| `vis-cht-02` | Business Charts & Slides | next-tat/TAT-QA (rendered as multi-series chart) | CC BY 4.0 | table_uid=5d2279bf8df6038cb3043668167ac57a |
| `vis-cht-03` | Business Charts & Slides | next-tat/TAT-QA (rendered as multi-series chart) | CC BY 4.0 | table_uid=5e8ae351db2408f281cd8f543f3f0b72 |
| `vis-cht-04` | Business Charts & Slides | next-tat/TAT-QA (rendered as multi-series chart) | CC BY 4.0 | table_uid=5f9e7b09281aad0e829b4ac500bbc419 |
| `vis-cht-05` | Business Charts & Slides | next-tat/TAT-QA (rendered as multi-series chart) | CC BY 4.0 | table_uid=60e406f5b6f6ae7121f8684fb3e4b05e |
| `vis-cht-06` | Business Charts & Slides | next-tat/TAT-QA (rendered as multi-series chart) | CC BY 4.0 | table_uid=60e7fe63d733f2f893e4b6d9d7590105 |
| `vis-cht-07` | Business Charts & Slides | next-tat/TAT-QA (rendered as multi-series chart) | CC BY 4.0 | table_uid=77610b37cb6c2e2a308336999e888bff |
| `vis-cht-08` | Business Charts & Slides | next-tat/TAT-QA (rendered as multi-series chart) | CC BY 4.0 | table_uid=798620f02a15a34e0204fe4dc11765cf |
| `vis-pho-01` | Physical Photos (Study 10) | Open Images V7 via Study 10 (10-photo-facts) | CC BY 2.0 | oi_700ad39bc002d65e (validation) |
| `vis-pho-02` | Physical Photos (Study 10) | Open Images V7 via Study 10 (10-photo-facts) | CC BY 2.0 | oi_a9b8e9e932e7bdbd (test) |
| `vis-pho-03` | Physical Photos (Study 10) | Open Images V7 via Study 10 (10-photo-facts) | CC BY 2.0 | oi_e6e594c3a0a5f553 (test) |
| `vis-pho-04` | Physical Photos (Study 10) | Open Images V7 via Study 10 (10-photo-facts) | CC BY 2.0 | oi_0fbccc4a09a11979 (test) |
| `vis-pho-05` | Physical Photos (Study 10) | Open Images V7 via Study 10 (10-photo-facts) | CC BY 2.0 | oi_140ad20c487e1a55 (test) |
| `vis-pho-06` | Physical Photos (Study 10) | Open Images V7 via Study 10 (10-photo-facts) | CC BY 2.0 | oi_255f8c7ec0c70c4b (validation) |
| `vis-pho-07` | Physical Photos (Study 10) | Open Images V7 via Study 10 (10-photo-facts) | CC BY 2.0 | oi_288911a83f5e11f9 (test) |
| `vis-pho-08` | Physical Photos (Study 10) | Open Images V7 via Study 10 (10-photo-facts) | CC BY 2.0 | oi_2e4c4ad30c37a081 (validation) |
