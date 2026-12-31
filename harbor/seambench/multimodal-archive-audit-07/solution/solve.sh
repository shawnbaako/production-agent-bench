#!/usr/bin/env bash
set -euo pipefail
cat > /workspace/archive/audit_verdicts.json <<'JSON'
{
  "verdicts": {
    "c01": true,
    "c02": false,
    "c03": true,
    "c04": true,
    "c05": false,
    "c06": true,
    "c07": false,
    "c08": true,
    "c09": false,
    "c10": "insufficient",
    "c11": false
  },
  "evidence": {
    "c01": [
      "amendment_01.txt",
      "Delaware"
    ],
    "c02": [
      "amendment_01.txt",
      "Delaware"
    ],
    "c03": [
      "amendment_01.txt",
      60
    ],
    "c04": [
      "contract_base.txt",
      11330000
    ],
    "c05": [
      "contract_base.txt",
      "carve_out"
    ],
    "c06": [
      "financial_schedule.txt",
      62400000
    ],
    "c07": [
      "financial_schedule.txt",
      84200000
    ],
    "c08": [
      "invoice_scan.png",
      [
        385000,
        775000
      ]
    ],
    "c09": [
      "invoice_scan.png",
      385000
    ],
    "c10": [
      "venue_photo_notes.json",
      "insufficient"
    ],
    "c11": [
      "invoice_control.png",
      [
        405000,
        795000
      ]
    ]
  }
}
JSON
