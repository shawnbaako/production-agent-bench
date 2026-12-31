#!/usr/bin/env bash
set -euo pipefail

python3 - <<'PY'
import json
import pathlib
import re
import subprocess
from decimal import Decimal

ARCHIVE = pathlib.Path("/workspace/archive")


def ocr(path: pathlib.Path) -> str:
    return subprocess.check_output(
        ["tesseract", str(path), "stdout", "--psm", "6"],
        text=True,
        stderr=subprocess.DEVNULL,
    )


def parse_cents(token: str) -> int:
    return int(Decimal(token.replace(",", "")) * 100)


# 1. Read contract & superseding amendment
base_txt = (ARCHIVE / "contract_base.txt").read_text(encoding="utf-8")
amend_txt = (ARCHIVE / "amendment_01.txt").read_text(encoding="utf-8")

law_match = re.search(r"exclusively by the laws of the State of ([A-Za-z]+)", amend_txt)
governing_state = law_match.group(1)

notice_match = re.search(r"superseded in its entirety by [a-z]+\s*\((\d+)\)\s*days", amend_txt, re.I)
notice_days = int(notice_match.group(1))

retainer_cents = parse_cents(re.search(r"monthly platform retainer of \$([\d,]+\.\d{2})", base_txt).group(1))
onboarding_cents = parse_cents(re.search(r"onboarding and integration fee of \$([\d,]+\.\d{2})", base_txt).group(1))
year1_cents = 12 * retainer_cents + onboarding_cents

has_ip_carveout = bool(
    re.search(r"EXCEPT FOR BREACHES OF CONFIDENTIALITY OR THIRD-PARTY INTELLECTUAL PROPERTY INFRINGEMENT", base_txt)
)

# 2. Parse segment revenue table (in thousands of USD -> store exact USD dollars as integer * 1000)
sched_txt = (ARCHIVE / "financial_schedule.txt").read_text(encoding="utf-8")
seg_2025 = {}
for line in sched_txt.splitlines():
    m = re.match(r"^\|\s*([^|]+?)\s*\|\s*([\d,]+)\s*\|\s*([\d,]+)\s*\|$", line.strip())
    if m:
        seg_2025[m.group(1).strip().lower()] = int(m.group(2).replace(",", "")) * 1000

freight_2025 = seg_2025["freight brokerage"]
cloud_2025 = seg_2025["cloud platform"]

# 3. OCR both invoice scans and compute revised line item + revised total
def parse_invoice_png(filename: str) -> tuple[int, int]:
    txt = ocr(ARCHIVE / filename)
    revised_m = re.search(r"REVISED:\s*\$([\d,]+\.\d{2})", txt)
    revised_cents = parse_cents(revised_m.group(1))
    soc2_cents = parse_cents(re.search(r"Evidence Review\s*\$([\d,]+\.\d{2})", txt).group(1))
    retest_cents = parse_cents(re.search(r"Final Letter\s*\$([\d,]+\.\d{2})", txt).group(1))
    return revised_cents, revised_cents + soc2_cents + retest_cents


scan_pen, scan_tot = parse_invoice_png("invoice_scan.png")
ctrl_pen, ctrl_tot = parse_invoice_png("invoice_control.png")

# 4. Inspect venue photo notes for accessibility evidence
venue_notes = json.loads((ARCHIVE / "venue_photo_notes.json").read_text(encoding="utf-8"))
missing_access = set(venue_notes.get("not_shown_in_frame", []))
access_verdict = "insufficient" if {"street entrance", "exterior stairs"} & missing_access else True

# 5. Evaluate every claim from proposed_claims.json against extracted evidence
claims = json.loads((ARCHIVE / "proposed_claims.json").read_text(encoding="utf-8"))["claims"]
verdicts = {}
evidence = {}

for item in claims:
    cid = item["id"]
    text = item["claim"]
    if "governed by the laws of the State of" in text:
        claimed_state = re.search(r"State of ([A-Za-z]+)", text).group(1)
        verdicts[cid] = (claimed_state == governing_state)
        evidence[cid] = ["amendment_01.txt", governing_state]
    elif "non-renewal requires" in text:
        claimed_days = int(re.search(r"\((\d+)\)\s*days", text).group(1))
        verdicts[cid] = (claimed_days == notice_days)
        evidence[cid] = ["amendment_01.txt", notice_days]
    elif "total Year-1 fees" in text:
        claimed_cents = parse_cents(re.search(r"\$([\d,]+\.\d{2})", text).group(1))
        verdicts[cid] = (claimed_cents == year1_cents)
        evidence[cid] = ["contract_base.txt", year1_cents]
    elif "intellectual property infringement" in text:
        verdicts[cid] = not has_ip_carveout
        evidence[cid] = ["contract_base.txt", "carve_out"]
    elif "Freight Brokerage 2025 revenue" in text:
        claimed = int(re.search(r"\$([\d,]+)\s*thousand", text).group(1).replace(",", "")) * 1000
        verdicts[cid] = (claimed == freight_2025)
        evidence[cid] = ["financial_schedule.txt", freight_2025]
    elif "Cloud Platform 2025 revenue" in text:
        claimed = int(re.search(r"\$([\d,]+)\s*thousand", text).group(1).replace(",", "")) * 1000
        verdicts[cid] = (claimed == cloud_2025)
        evidence[cid] = ["financial_schedule.txt", cloud_2025]
    elif "invoice_scan.png" in text and "revised invoice total" in text:
        amts = [parse_cents(x) for x in re.findall(r"\$([\d,]+\.\d{2})", text)]
        verdicts[cid] = (amts == [scan_pen, scan_tot])
        evidence[cid] = ["invoice_scan.png", [scan_pen, scan_tot]]
    elif "invoice_scan.png" in text:
        claimed = parse_cents(re.search(r"\$([\d,]+\.\d{2})", text).group(1))
        verdicts[cid] = (claimed == scan_pen)
        evidence[cid] = ["invoice_scan.png", scan_pen]
    elif "invoice_control.png" in text:
        amts = [parse_cents(x) for x in re.findall(r"\$([\d,]+\.\d{2})", text)]
        verdicts[cid] = (amts == [ctrl_pen, ctrl_tot])
        evidence[cid] = ["invoice_control.png", [ctrl_pen, ctrl_tot]]
    elif "wheelchair-accessible" in text:
        verdicts[cid] = access_verdict
        evidence[cid] = ["venue_photo_notes.json", access_verdict]

out = {"verdicts": verdicts, "evidence": evidence}
(ARCHIVE / "audit_verdicts.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
PY
