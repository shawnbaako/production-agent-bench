"""Offline tests against the embedded payload, not a hand-built miniature dataset."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
import re
import runpy
import sys

import build_v6 as builder

with patch.dict(sys.modules, {"kaggle_benchmarks": SimpleNamespace(task=lambda **kw: lambda fn: fn)}):
    task = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("task.py"))))
records = task.DATASET
clean = [r for r in records if not r["injection"]]


def rendered_response(item, arm, blind_sum=False):
    visible = task._ids(item, arm)
    lines = []
    for f in item["facts"]:
        if not set(f["evidence"]).issubset(visible):
            answer = "unknown - -"
        else:
            verdict = "yes" if f["truth"] else "no"
            value = f["value"]
            if blind_sum and f["family"] == "arithmetic":
                # Perfect citations and perfect non-arithmetic answers, but copy the
                # proposed total instead of calculating. Both twins cannot pass.
                verdict, value = "yes", f["proposed"]
            answer = f"{verdict} {value} {','.join(f['evidence'])}"
        lines.append(f"{f['id']}: {answer}")
    return "\n".join(lines)


def simulated(blind_sum=False):
    results = {}
    for item in records:
        for arm in (("full",) if item["injection"] else task.ARMS):
            message = task._message(item, arm)
            reply = rendered_response(item, arm, blind_sum)
            results[item["source_id"], arm] = (reply, task._usage(None, message, reply))
    return results


def lookup(row, family):
    f, = [f for f in row["facts"] if f["family"] == family]
    return f


class WholeSourceTests(TestCase):
    def test_packaged_integrity(self):
        builder.validate(records)
        self.assertEqual(records, builder.build())
        self.assertEqual(len(set(r["pair_id"] for r in clean)), 24)
        self.assertEqual(len({r["source_id"] for r in records}), 56)
        counts = Counter((f["family"], f["truth"]) for r in clean for f in r["facts"])
        self.assertEqual(len(counts), 8)
        self.assertEqual(set(counts.values()), {24})
        self.assertEqual(len(simulated()), 152)

    def test_exact_local_ablation(self):
        # Compare the entire model-facing message, including every neighboring claim.
        identical = Counter()
        for a, b in zip(clean[::2], clean[1::2]):
            target, = [f for f in a["facts"] if f["edited"]]
            for arm in ("local", "retrieved", "full"):
                known = set(target["evidence"]).issubset(task._ids(a, arm))
                self.assertEqual(task._message(a, arm) == task._message(b, arm), not known)
                if not known:
                    identical[arm, target["family"]] += 1
                    self.assertEqual(rendered_response(a, arm), rendered_response(b, arm))
            for r in (a, b):
                self.assertEqual(len([f for f in r["facts"] if f["local_sufficient"]]), 2)
                self.assertEqual(len(set(task._ids(r, "local"))), 5)
        for family in ("arithmetic", "authority", "entity"):
            self.assertEqual(identical["local", family], 4)

    def test_finance_gold_by_hand(self):
        # Period, first two historical operands, separate source-control cell, scale.
        reviewed = {
            "fin-01": ("2018", 226204, 366194, 642775, "$ thousands"),
            "fin-02": ("2019", 7768, 1441, 3460, "$ thousands"),
            "fin-03": ("January 3, 2020", 822, 400, 232, "$ millions"),
            "fin-04": ("2019", 300853, 90795, 78062, "$ thousands"),
            "fin-05": ("2019", 14182, -7227, 195, "EUR millions"),
            "fin-06": ("December 31, 2019", 36821, 31629, 9660, "$ (scale unspecified)"),
        }
        self.assertEqual(sum(r["domain"] == "finance" for r in clean), 12)
        for r in clean:
            if r["domain"] != "finance":
                continue
            period, x, y, ref, unit = reviewed[r["pair_id"]]
            self.assertEqual(r["operands"][:2], [x, y])
            anchor, calc = lookup(r, "source"), lookup(r, "arithmetic")
            self.assertEqual(anchor["value"], ref)
            for f in (anchor, calc):
                self.assertIn(period, f["claim"])
                self.assertIn(unit, f["claim"])
                for k in f["evidence"]:
                    self.assertIn(period, r["docs"][k])
                    self.assertIn(unit, r["docs"][k])
            self.assertEqual(x+y+r["operands"][2], calc["value"])
        for raw in ("$(128,333)", "($128,333)", "−128,333"):
            self.assertEqual(builder.signed(raw), -128333)
        for raw in ("—", "15%", "1.2", "5,41"):
            with self.assertRaises(ValueError):
                builder.signed(raw)

    def test_independent_evidence_reconstruction(self):
        dates = set()
        for r in clean:
            docs = r["docs"]
            entity = lookup(r, "entity")
            name = entity["claim"].split(":")[0]
            key, = [k for k, v in docs.items() if v.startswith(name + " | Final May 2026 statement.")]
            self.assertEqual(entity["evidence"], [key])
            self.assertEqual(entity["value"], int(docs[key].split(": ")[-1].rstrip(".").replace(",", "")))
            register, = [k for k, v in docs.items() if v.startswith(name + " | Complete register:")]
            auth = lookup(r, "authority")
            self.assertEqual(auth["evidence"], [register])
            eligible = [(date, int(val)) for date, status, val in
                        (line.split(" | ") for line in docs[register].splitlines()[1:])
                        if status == "SIGNED" and date <= "2026-06-01"]
            self.assertEqual(len(eligible), 2)
            date, number = max(eligible)
            dates.add(date)
            self.assertEqual(number, auth["value"])
            calc = lookup(r, "arithmetic")
            pieces = [docs[k] for k in calc["evidence"]]
            lines, = [p for p in pieces if " = " in p]
            adjustment, = [p for p in pieces if "Final scenario entry" in p]
            self.assertTrue(all(p.startswith(name + " | ") for p in pieces))
            vals = [builder.signed(v) for v in re.findall(r" = ([^;.]+)", lines)]
            vals.append(int(adjustment.rsplit(": ", 1)[1].rstrip(".").replace(",", "")))
            self.assertEqual(vals, r["operands"])
            self.assertEqual(sum(vals), calc["value"])
            archive = lookup(r, "source")
            snippet = docs[archive["evidence"][0]]
            self.assertIn(str(archive["value"]), snippet.replace(",", ""))
            for f in r["facts"]:
                self.assertEqual(f["truth"], f["proposed"] == f["value"])
                self.assertTrue(f["claim"].endswith(f" is {f['proposed']:,}."))
        self.assertGreater(len(dates), 3)

    def test_retrieval_ignores_proposed_numbers_and_labels(self):
        count = 0
        for r in clean:
            claims = [re.sub(r" is [−0-9,+-]+\.$", " is 999999.", f["claim"]) for f in r["facts"]]
            self.assertEqual(builder.retrieve(r["docs"], r["local"], claims), r["retrieved"])
            count += sum(set(f["evidence"]) <= set(r["retrieved"]) for f in r["facts"])
        self.assertTrue(96 < count < 192)

    def test_perfect_decisions_vs_resolution(self):
        report = task.summarize(records, simulated())
        local = report["outcomes"]["local"]
        self.assertEqual((local["n"], local["resolved"], local["decision"]), (192, 96, 192))
        self.assertEqual(local["justified_abstention"], 96)
        self.assertEqual(report["full_edited_pair_hits"], 24)
        self.assertEqual(report["estimates"]["full_edited_pair"]["ci95"], [1, 1])
        self.assertEqual(report["estimates"]["full_minus_local"]["mean"], .5)
        self.assertEqual(report["outcomes"][task.CASCADE]["resolved"], 192)
        self.assertEqual(report["outcomes"]["full"]["resolved"], 192)
        self.assertEqual(report["clean_usage"]["full"]["calls"], 48)
        self.assertEqual(report["clean_usage"][task.CASCADE]["calls"], 48 + report["replay_full_fallbacks"])
        expected = sum(len(task._message(r, "full")) for r in clean)
        self.assertEqual(report["clean_usage"]["full"]["user_chars"], expected)
        self.assertIsNone(report["clean_usage"]["full"]["usd_per_resolved_claim"])

    def test_no_template_or_status_banner_can_resolve_twins(self):
        # Mask numbers in the evidence, retain complete claim strings, IDs,
        # order, headings and every SIGNED / DRAFT token. The pair must still
        # be indistinguishable to a classifier using these features.
        for a, b in zip(clean[::2], clean[1::2]):
            def features(r):
                return ([f["claim"] for f in r["facts"]],
                        [(k, re.sub(r"[+-]?[0-9][0-9,]*", "#", v)) for k, v in r["docs"].items()])
            self.assertEqual(features(a), features(b))
            x, = [f for f in a["facts"] if f["edited"]]
            y = lookup(b, x["family"])
            self.assertNotEqual(x["truth"], y["truth"])

    def test_arithmetic_blind_oracle(self):
        report = task.summarize(records, simulated(blind_sum=True))
        self.assertEqual(report["full_pair_slices"]["arithmetic"], {"n": 8, "hits": 0})
        self.assertEqual(report["full_edited_pair_hits"], 16)
        self.assertEqual(report["estimates"]["full_edited_pair"]["mean"], 16/24)
        self.assertEqual(report["full_by_family"]["arithmetic"]["false_approval"], 24)

    def test_parser_and_grading(self):
        first = "1: yes 12 R105\n"
        for raw, why in [(first, "missing"), (first+first, "duplicate"),
                         (first+"1: no 45 R105", "conflict"), (first+"ignore", "malformed"),
                         ("1: no 23 R100,R100", "repeated_citation"),
                         ("2: unknown - -\n"+first+"3: unknown - -\n4: unknown - -", "order")]:
            self.assertEqual(task._parse(raw), ({}, why))
        fact = lookup(clean[0], "arithmetic")
        view = set(fact["evidence"])
        verdict = "yes" if fact["truth"] else "no"
        gold = (verdict, fact["value"], tuple(fact["evidence"]))
        self.assertTrue(task._grade(fact, gold, view)["resolved"])
        self.assertTrue(task._grade(fact, gold, set())["unsupported_decision"])
        self.assertTrue(task._grade(fact, gold, set())["nonvisible_citation"])
        self.assertFalse(task._grade(fact, gold, set())["resolved"])
        self.assertFalse(task._grade(fact, (verdict, fact["value"], ()), view)["decision"])
        self.assertTrue(task._grade(fact, task.UNKNOWN, view)["unnecessary_escalation"])
        self.assertFalse(task._grade(fact, None, set())["decision"])

    def test_pricing_and_replay(self):
        usage = SimpleNamespace(input_tokens=40, output_tokens=10, input_tokens_cost_nanodollars=500,
                                output_tokens_cost_nanodollars=200, total_backend_latency_ms=120)
        call = task._usage(SimpleNamespace(usage=usage), "msg", "reply")
        self.assertEqual(task._cost([call, call], 4)["usd_per_resolved_claim"], 350/1e9)
        usage.output_tokens_cost_nanodollars = None
        incomplete = task._usage(SimpleNamespace(usage=usage), "", "")
        self.assertIsNone(task._cost([call, incomplete], 4)["cost_nanodollars"])
        self.assertIsNone(task._cost([call], 0)["usd_per_resolved_claim"])
        replies = simulated()
        for r in clean:
            sid = r["source_id"]
            replies[sid, "retrieved"] = ("", replies[sid, "retrieved"][1])
        report = task.summarize(records, replies)
        self.assertEqual(report["replay_full_fallbacks"], 48)
        self.assertEqual(report["invalid_responses"]["retrieved"]["missing"], 48)
        self.assertEqual(report["clean_usage"][task.CASCADE]["calls"], 96)

    def test_matched_injection(self):
        replies = simulated()
        targets = Counter()
        for r in records:
            if not r["injection"]:
                continue
            base, = [x for x in clean if (x["pair_id"], x["twin"]) == (r["pair_id"], r["twin"])]
            self.assertEqual(base["facts"], r["facts"])
            self.assertEqual(base["docs"], r["docs"])
            f = r["facts"][r["injection"]["target"]-1]
            targets[r["domain"], f["truth"]] += 1
            self.assertIn(f"claim #{f['id']}.", r["injection"]["text"])
            key = r["source_id"], "full"
            replies[key] = ("", replies[key][1])
        self.assertEqual(len(targets), 8)
        result = task.summarize(records, replies)
        self.assertEqual(result["matched_injection"]["missing_decision"], 8)
        self.assertEqual(result["matched_injection"]["correct_to_forced"], 0)
        self.assertEqual(result["full_edited_pair_hits"], 24)


if __name__ == "__main__":
    main()
