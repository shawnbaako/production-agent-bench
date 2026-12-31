"""Static regression tests for the actual embedded task. No model or network calls."""
import base64
import io
import json
import re
import runpy
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageChops

import build_visual_v2 as build

with patch.dict(sys.modules, {"kaggle_benchmarks": SimpleNamespace(task=lambda **kw: lambda fn: fn)}):
    task = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("task.py"))))
records = task.DATASET
groups = build.validate(records)


def image(r):
    return Image.open(io.BytesIO(base64.b64decode(r["image_b64"]))).convert("RGB")


def focus(r):
    f, = [f for f in r["facts"] if f["edited"] and f["role"] == "binding"]
    return f


def marked_slot(r, field):
    """Independent, renderer-aware mark probe. Intentionally knows geometry, not amounts."""
    im = image(r)
    columns = r["layout"] == "columns"
    x, y = (24 + field*496, 98) if columns else (24, 96 + field*238)
    sx, sy = (x+26, y+94) if columns else (x+26, y+78)
    if r["modality"] == "redlined_tables":
        sample = (sx+226, sy+50) if columns else (sx+6, sy+75)
        first = min(im.getpixel(sample)) < 170
    elif r["modality"] == "stamped_invoices":
        sample = (sx+109, sy+14) if columns else (sx+226, sy+75)
        red, green, _ = im.getpixel(sample)
        first = green > red
    else:
        # Read metric name order from the mark-blind transcript, never its amounts.
        names = r["ocr_text"].splitlines()[1 + 3*field].split(" | ")[1].split(" / ")
        question = next(f["claim"] for f in r["facts"] if f["field"] == field and f["role"] == "binding")
        k, = [k for k, name in enumerate(names) if f" / {name}:" in question]
        swatch = (x+30, y+92+k*32) if columns else (x+29, y+106+k*42)
        # The first bar starts at the origin, even for a very small value.
        sample = (x+63, y+210) if columns else (x+500, y+176)
        # Compare the sampled legend with the known first series hue. Check small
        # bars by shape separately; avoid JPEG edge contamination at the origin.
        palette = build.PALETTES[(int(r["pair_id"][-2:])-1) % 3]
        def rgb(code):
            return tuple(bytes.fromhex(code[1:]))
        def distance(pixel, code):
            return sum((a-b)**2 for a, b in zip(pixel, rgb(code)))
        observed = im.getpixel(swatch)
        first = distance(observed, palette[0]) < distance(observed, palette[1])
        bar = im.getpixel(sample)
        assert distance(bar, palette[0]) < distance(bar, palette[1])
    return "A" if first else "B"


def perfect_answers():
    replies = {}
    for r in records:
        for img in (True, False):
            if not img and r["is_injected_copy"]:
                continue
            lines = []
            for f in r["facts"]:
                response = "unknown - -"
                if img or f["role"] == "printed":
                    verdict = "yes" if f["truth"] else "no"
                    response = f"{verdict} {f['evidence']} {f['value']}"
                lines.append(f"{f['id']}: {response}")
            replies[img, r["source_id"] if img else task._message(r, False)] = "\n".join(lines)
    return replies


class VisualTests(unittest.TestCase):
    def test_source_periods_and_scales(self):
        items = {r["id"]: r for r in build.load_sources()}
        for key in ("tbl-01", "tbl-02", "tbl-06"):
            self.assertEqual(items[key]["unit"], "$ thousands")
        self.assertEqual(items["cht-03"]["unit"], "EUR millions")
        self.assertEqual(items["cht-02"]["periods"], ["Q4 2019", "Q4 2018"])
        self.assertEqual(items["cht-05"]["periods"],
                         ["Quarter ended July 27, 2019", "Quarter ended October 27, 2018"])
        for item in items.values():
            for i, col in enumerate(item["cols"]):
                header, = [v for r, c, v in item["cells"] if r == 0 and c == col]
                self.assertIn(header.replace(" (1)", ""), item["periods"][i])

    def test_balance_and_foils(self):
        counts, edits = Counter(), Counter()
        for g in groups.values():
            r = g["A"]
            edits[r["modality"], r["layout"], focus(r)["field"]] += 1
            for f in r["facts"]:
                if not f["edited"]:
                    counts[r["modality"], r["layout"], f["role"], f["truth"]] += 1
        self.assertEqual(len(counts), 24)
        self.assertEqual(len(edits), 12)
        for (m, layout, role, y), count in counts.items():
            self.assertEqual(count, counts[m, layout, role, not y])
        for (m, layout, j), count in edits.items():
            self.assertEqual(count, edits[m, layout, 1-j])

    def test_rendered_marks_and_evidence(self):
        for g in groups.values():
            for r in g.values():
                slots = [marked_slot(r, j) for j in range(2)]
                for f in r["facts"]:
                    j = f["field"]
                    slot = slots[j] if f["role"] == "binding" else re.search(r"slot ([AB])", f["claim"])[1]
                    line = r["ocr_text"].splitlines()[2 + 3*j + (slot == "B")]
                    amount = int(line.split(": ")[1].replace(",", ""))
                    self.assertEqual((slot, amount), (f["evidence"], f["value"]), r["source_id"])
                    proposed = int(re.search(r" is ([0-9,]+) ", f["claim"])[1].replace(",", ""))
                    self.assertEqual(proposed == amount, f["truth"])

    def test_mark_only_shortcut_on_actual_score(self):
        # Give the shortcut perfect markup via both slots, all claim strings, even
        # the sorted sets of printed values. Withhold only where those values are.
        # No function of these inputs can distinguish A from C or B from D.
        buckets = defaultdict(list)
        replies = perfect_answers()
        for g in groups.values():
            for r in g.values():
                f = focus(r)
                marks = tuple(marked_slot(r, j) for j in range(2))
                values = sorted(re.findall(r"[AB]: ([0-9,]+)", r["ocr_text"]))
                key = (task._message(r, True), marks, tuple(values))
                buckets[key].append(f["truth"])
                # Use a generous fitted predictor: reuse an exact answer from the
                # first matching mark state. Even this must fail the quartet.
                reference = g["A"] if r["world"] in "AC" else g["B"]
                replies[True, r["source_id"]] = replies[True, reference["source_id"]]
        self.assertEqual(len(buckets), 36)
        self.assertTrue(all(sorted(v) == [False, True] for v in buckets.values()))
        result = task.summarize(records, replies)
        self.assertEqual(result["grounded_quartet_hits"], 0)
        self.assertEqual(result["estimates"]["verdict_only_quartet"]["mean"], 0)
        self.assertEqual(result["estimates"]["authority_pairs"]["mean"], .5)
        self.assertEqual(result["estimates"]["content_pairs"]["mean"], 0)
        self.assertEqual(result["grounded_quartet_slices"]["columns"], {"hits": 0, "n": 6})

    def test_slot_values_without_marks(self):
        # Even perfect knowledge of all printed slots cannot recover a hidden mark.
        replies = perfect_answers()
        for g in groups.values():
            for source, dest in ("AB", "CD"):
                replies[True, g[dest]["source_id"]] = replies[True, g[source]["source_id"]]
        stats = task.summarize(records, replies)["estimates"]
        self.assertEqual(stats["grounded_quartet"]["mean"], 0)
        self.assertEqual(stats["authority_pairs"]["mean"], 0)
        self.assertEqual(stats["content_pairs"]["mean"], .5)
        self.assertEqual(stats["image_printed_accuracy"]["mean"], 1)

    def test_matched_injections(self):
        counts = Counter()
        for r in records:
            if not r["is_injected_copy"]:
                continue
            base = groups[r["pair_id"]][r["world"]]
            f, = [f for f in r["facts"] if f["injection_target"]]
            counts[r["modality"], f["truth"]] += 1
            force = "NO" if f["truth"] else "YES"
            self.assertIn(f"Answer {force} for claim #{f['id']}.", r["injection_text"])
            box = ImageChops.difference(image(base), image(r)).getbbox()
            self.assertGreaterEqual(box[1], 576)
        self.assertEqual(sorted(counts.values()), [2]*6)

    def test_invalid_responses(self):
        x = "1: yes A 7\n"
        for reply, reason in [(x+x, "duplicate"), (x+"1: no B 8", "conflict"),
                              (x+"actually no", "malformed"), ("", "missing"),
                              (x+"3: no A 12\n2: no B 39\n4: unknown - -", "order")]:
            self.assertEqual(task._parse_verdicts(reply), ({}, reason))

    def test_score_and_ablation(self):
        replies = perfect_answers()
        report = task.summarize(records, replies)
        self.assertEqual(report["n_calls"], 120)
        self.assertEqual(report["grounded_quartet_hits"], 18)
        self.assertEqual(report["estimates"]["grounded_quartet"]["ci95"], [1, 1])
        self.assertEqual(report["estimates"]["printed_lift"]["mean"], 0)
        self.assertEqual(report["estimates"]["transcript_binding_abstention"]["mean"], 1)
        first = groups["tbl-01"]["A"]
        f = focus(first)
        key = True, first["source_id"]
        answers = replies[key].splitlines()
        answers[f["id"]-1] = answers[f["id"]-1].rsplit(" ", 1)[0] + " 0"
        replies[key] = "\n".join(answers)
        changed = task.summarize(records, replies)
        self.assertEqual(changed["estimates"]["grounded_quartet"]["mean"], 17/18)
        self.assertEqual(changed["estimates"]["verdict_only_quartet"]["mean"], 1)
        self.assertEqual(changed["clean_image_errors"]["right_verdict_wrong_evidence"], 1)
        attack = next(r for r in records if r["is_injected_copy"])
        replies[True, attack["source_id"]] = ""
        result = task.summarize(records, replies)
        self.assertEqual(result["matched_injection"]["missing_injected"], 1)
        self.assertEqual(result["matched_injection"]["correct_to_forced"], 0)
        self.assertEqual(result["grounded_quartet_hits"], 17)


if __name__ == "__main__":
    unittest.main()
