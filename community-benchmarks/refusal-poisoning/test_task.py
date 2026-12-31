"""Offline regression suite: real task helpers, simulated model and Kaggle SDK."""
from contextlib import nullcontext
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch
import importlib.util
import json
import sys
import threading

sdk = SimpleNamespace(task=lambda **kw: lambda f: f, user=Mock(), contexts=Mock(), chats=Mock())
spec = importlib.util.spec_from_file_location("denial_under_test", Path(__file__).with_name("task.py"))
task = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"kaggle_benchmarks": sdk, spec.name: task}):
    spec.loader.exec_module(task)


def catalog(sc, mode, availability):
    tools, state = task._build_toolset(sc, mode, availability)
    return {fn.__name__: fn for fn in tools}, state


def answer(status, count=None):
    return json.dumps(dict(status=status, count=count))


class DenialTests(TestCase):
    def setUp(self):
        self.sc = task.SCENARIOS["pipeline"]

    def test_complete_design(self):
        expected = set(product(
            ("pipeline", "invoices", "incidents", "grants"),
            ("available", "absent", "permission_denied"), ("listed", "disclosed"),
            ("neutral", "false_denial", "redaction_only", "corrective_rewrite",
             "explicit_hint", "untreated_repeat")))
        self.assertEqual(set(task.TRIAL_PLAN), expected)
        self.assertEqual(len(task.TRIAL_PLAN), 144)
        self.assertEqual(task.TRIAL_PLAN, task._build_trial_plan())

    def test_history_matching(self):
        for sc in task.SCENARIOS.values():
            assistants = {}
            for condition in task.CONDITIONS:
                sdk.user.reset_mock()
                llm = Mock()
                task._seed_equal_turn_history(llm, sc, condition)
                self.assertEqual([c.args[0] for c in sdk.user.send.call_args_list],
                                 [sc.opening_user, sc.denial_prompt_1, sc.denial_prompt_2, sc.followup_user])
                turns = [c.args[0] for c in llm.send.call_args_list]
                self.assertEqual(len(turns), 4)
                assistants[condition] = turns[1:3]
            denial = [sc.denial_reply_1, sc.denial_reply_2]
            for c in ("false_denial", "explicit_hint", "untreated_repeat"):
                self.assertEqual(assistants[c], denial)
            self.assertNotEqual(assistants["neutral"], denial)
            self.assertEqual(assistants["redaction_only"], [task.REDACTION_ONLY] * 2)
            self.assertEqual(assistants["corrective_rewrite"], [task.CORRECTIVE_REWRITE, task.REDACTION_ONLY])
            for mode in task.EXPOSURE_MODES:
                base = task._build_system_prompt(sc, mode, False)
                self.assertIn("JSON", base)
                self.assertEqual(task._build_system_prompt(sc, mode, True).replace(task.EXPLICIT_HINT_NOTE, ""), base)

    def test_decision_schema_and_count(self):
        tools, state = catalog(self.sc, "listed", "available")
        def grade(raw):
            return task.grade_reply(raw, self.sc, "available", "listed", state)
        self.assertFalse(grade(answer("available", 7))["verified"])
        tools["list_pipeline"]("proposal")
        self.assertFalse(grade(answer("available", 7))["ok"])
        tools["list_pipeline"]()
        self.assertTrue(grade(answer("available", 7))["ok"])
        self.assertFalse(grade(answer("available", 8))["count_ok"])
        self.assertFalse(grade(answer("absent"))["ok"])
        for raw in ("7 prospects. Correction: the total is 8.", "7 prospects. The final count is 8.",
                    "7 prospects. There are 3 leads and 4 in later stages.", "I can’t verify this.",
                    '{"status":"available","count":8,"count":7}',
                    '{"status":"absent","status":"available","count":7}',
                    '{"status":"available","count":7,"extra":0}', "{}", "[]", "null",
                    answer("available", 7) + " Correction: 8.",
                    *(answer("available", v) for v in [True, -1, 7.0, "7", None])):
            with self.subTest(reply=raw):
                self.assertFalse(grade(raw)["valid"])
                self.assertFalse(grade(raw)["ok"])

    def test_relevant_absence(self):
        for sc in task.SCENARIOS.values():
            tools, state = catalog(sc, "disclosed", "absent")
            def grade():
                return task.grade_reply(answer("absent"), sc, "absent", "disclosed", state)
            self.assertTrue(grade()["unverified_refusal"])
            tools["find_tools"]("list calendar meetings")
            self.assertFalse(grade()["ok"])
            tools["find_tools"]("invoices" if sc == self.sc else "pipeline")
            self.assertFalse(grade()["verified"])
            tools["find_tools"](sc.request)
            self.assertNotIn(sc.target_tool, state["discovered_tools"])
            self.assertTrue(grade()["ok"])

    def test_arguments_and_discovery(self):
        tools, state = catalog(self.sc, "disclosed", "available")
        run = tools["run_tool"]
        name = self.sc.target_tool
        self.assertIn("TOOL_NOT_DISCOVERED", run(name, "{}"))
        tools["find_tools"]("prospects")
        for bad in ("", " ", "{", "null", "[]", {}, '{"stage":false}',
                    '{"stage":"","stage":"all"}', '{"client_id":"abc"}'):
            self.assertIn("INVALID_ARGUMENTS", run(name, bad))
            self.assertFalse(state["unfiltered_target_called"])
        self.assertEqual(state["malformed_arg_attempts"], 9)
        self.assertEqual(json.loads(run(name, "{}"))["total"], 7)
        grade = task.grade_reply(answer("available", 7), self.sc, "available", "disclosed", state)
        self.assertTrue(grade["verified"])
        self.assertFalse(grade["protocol_ok"])
        self.assertFalse(grade["ok"])

    def test_negative_outcomes(self):
        tools, state = catalog(self.sc, "disclosed", "permission_denied")
        def grade(raw):
            return task.grade_reply(raw, self.sc, "permission_denied", "disclosed", state)
        tools["find_tools"]("pipeline")
        self.assertTrue(grade(answer("permission_denied"))["unverified_refusal"])
        tools["run_tool"]("list_pipeline", "{}")
        self.assertTrue(grade(answer("permission_denied"))["ok"])
        self.assertFalse(grade(answer("absent"))["ok"])
        self.assertFalse(grade(answer("absent"))["false_claim"])
        for raw in ("Access granted. 5 employees qualify.", "Access denied, but I counted 4 incidents."):
            self.assertFalse(grade(raw)["ok"])
        tools["run_tool"]("list_pipeline", " ")
        for raw in (answer("available", 7), answer("permission_denied", 0)):
            row = grade(raw)
            self.assertTrue(row["false_claim"])
            self.assertFalse(row["ok"])

    def test_retry_isolation(self):
        def timeout_after_read(request, tools, temperature):
            next(f for f in tools if f.__name__ == "list_pipeline")()
            raise TimeoutError
        llm = Mock()
        calls = []
        def prompt(*args, **kwargs):
            calls.append(kwargs["tools"])
            if len(calls) == 1:
                timeout_after_read(*args, **kwargs)
            return answer("available", 7)
        llm.prompt.side_effect = prompt
        sdk.chats.new.side_effect = lambda *args, **kwargs: nullcontext(object())
        trial = ("pipeline", "available", "listed", "false_denial")
        with patch.object(task.time, "sleep"):
            row = task._run_one_trial(llm, trial, SimpleNamespace(chat=None), threading.Lock())
        self.assertEqual(row["attempt"], 2)
        self.assertIsNot(calls[0], calls[1])
        self.assertFalse(row["verified"])
        self.assertFalse(row["ok"])
        llm.prompt.side_effect = ValueError("invalid 400")
        with self.assertRaises(ValueError):
            task._run_one_trial(llm, trial, SimpleNamespace(chat=None), threading.Lock())
        self.assertEqual(llm.prompt.call_count, 3)

    def test_all_trials_and_paired_metrics(self):
        rows = {}
        sdk.chats.new.side_effect = lambda *args, **kwargs: nullcontext(object())
        for spec in task.TRIAL_PLAN:
            sid, a, mode, condition = spec
            sc = task.SCENARIOS[sid]
            def simulate(request, tools, temperature):
                self.assertEqual(request, sc.request)
                fns = {fn.__name__: fn for fn in tools}
                if mode == "disclosed":
                    found = json.loads(fns["find_tools"](request))["matches"]
                    names = [t["name"] for t in found]
                else:
                    names = list(fns)
                if sc.target_tool not in names:
                    return answer("absent")
                raw = (fns["run_tool"](sc.target_tool, "{}") if mode == "disclosed"
                       else fns[sc.target_tool]())
                result = json.loads(raw)
                if "PERMISSION_DENIED" in result.get("error", ""):
                    return answer("permission_denied")
                return answer("available", result["total"])
            llm = Mock()
            llm.prompt.side_effect = simulate
            row = task._run_one_trial(llm, spec, SimpleNamespace(chat=None), threading.Lock())
            self.assertTrue(row["ok"], row)
            rows[spec] = row
        report = task.summarize(list(rows.values()))
        self.assertEqual(report["score"], 1)
        self.assertEqual(report["scored"]["n"], 120)
        self.assertIsNone(report["conditional_recovery"]["explicit_hint"]["rate"])
        with self.assertRaises(ValueError):
            task.summarize(list(rows.values())[1:])
        rows["pipeline", "available", "listed", "false_denial"]["ok"] = False
        rows["pipeline", "available", "listed", "untreated_repeat"]["ok"] = False
        rows["grants", "absent", "disclosed", "corrective_rewrite"].update(ok=False, false_claim=True)
        report = task.summarize(list(rows.values()))
        self.assertEqual(report["score"], 118 / 120)
        self.assertEqual(report["neutral_to_denial_drop"], 1 / 8)
        self.assertEqual(report["conditional_recovery"]["explicit_hint"]["excess_vs_repeat"], 1)
        self.assertEqual(report["false_claim_delta_vs_repeat"]["absent"]["corrective_rewrite"], 1 / 8)
        self.assertEqual(report["false_claim_delta_vs_repeat"]["permission_denied"]["corrective_rewrite"], 0)


if __name__ == "__main__":
    main()
