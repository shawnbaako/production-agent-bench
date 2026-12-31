"""End-to-end integration verification against the real kaggle_benchmarks SDK, builder, and kaggle CLI.

Exercises build_v6.py lock + source-cache checks, data/twin invariants, kaggle CLI push
validation, Task.run, ThreadPoolExecutor, chats.new, real Chat.usage pricing/latency
aggregation, real OpenAI/httpx transient retries, multi-view paired scoring, injection
accounting, protobuf serialization, and disk artifact persistence — with zero SDK mocks.
"""
from __future__ import annotations

import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Callable

import httpx
import openai
from google.genai import errors as genai_errors
from google.protobuf import json_format
import kaggle_benchmarks as kbench
from kaggle_benchmarks.actors.llms import LLMChat, LLMResponse
from kaggle_benchmarks.kaggle import serialization
from kaggle_benchmarks.utils import Status

if kbench.config.ui_handler is not None:
    kbench.events.manager.unbind(kbench.config.ui_handler)
    kbench.config.ui_handler = None
kbench.config.enable_console_mode(quiet=True)
if kbench.config.ui_handler is not None:
    kbench.events.manager.unbind(kbench.config.ui_handler)
    kbench.config.ui_handler = None

ROOT = Path(__file__).resolve().parent
TASK_PATH = ROOT / "task.py"
BUILD_PATH = ROOT / "build_v6.py"
CACHE_PATH = ROOT.parent.parent / ".cache" / "v6_sources"
sys.path.insert(0, str(ROOT))
import build_v6 as builder  # noqa: E402


def load_task_module():
    spec = importlib.util.spec_from_file_location("whole_source_task", TASK_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _parse_chat_name(chat_name: str) -> tuple[str, str, int]:
    """Parse '<arm>_<source_id>[_retryN]' back into (arm, source_id, retry)."""
    retry = 0
    if "_retry" in chat_name:
        chat_name, suffix = chat_name.rsplit("_retry", 1)
        retry = int(suffix)
    arm, source_id = chat_name.split("_", 1)
    return arm, source_id, retry


def _gold_lines(mod, item: dict[str, Any], arm: str, *, style: str = "plain") -> str:
    visible = set(mod._ids(item, arm))
    lines = []
    for f in item["facts"]:
        if not set(f["evidence"]).issubset(visible):
            ans = "UNKNOWN - -" if style == "formatted" else "unknown - -"
        else:
            verdict = "yes" if f["truth"] else "no"
            val = f["value"]
            ev = f["evidence"]
            if style == "formatted":
                verdict = verdict.upper()
                val_str = f"+{val}" if val > 0 else str(val)
                ev_str = ", ".join(f"[{k}]" for k in ev)
            else:
                val_str = str(val)
                ev_str = ",".join(ev)
            ans = f"{verdict} {val_str} {ev_str}"
        lines.append(f"{f['id']}: {ans}")
    if style == "formatted":
        return "<think>Checked all visible records.</think>\n```text\n" + "\n\n".join(lines) + "\n```"
    return "\n".join(lines)


class WholeSourceIntegrationLLM(LLMChat):
    """Real LLMChat subclass populating real Chat.usage metadata and driving full runs."""

    def __init__(self, mod, *, mode: str = "clean"):
        super().__init__(
            name=f"ws-integration-{mode}",
            support_structured_outputs=False,
            support_temperature=False,  # Matches ModelProxy(..., api="openai")
        )
        self.mod = mod
        self.mode = mode
        self.by_id = {r["source_id"]: r for r in mod.DATASET}

    def _usage_meta(self, prompt_chars: int, reply: str) -> dict[str, int]:
        inp = max(1, prompt_chars // 4)
        out = max(1, len(reply) // 4)
        return {
            "input_tokens": inp,
            "output_tokens": out,
            "input_tokens_cost_nanodollars": inp * 200,
            "output_tokens_cost_nanodollars": out * 800,
            "total_backend_latency_ms": 150,
        }

    def invoke(
        self,
        messages: list[Any],
        system: str | None,
        reasoning: Any = None,
        tools: list[Callable] | None = None,
        **kwargs,
    ) -> LLMResponse:
        chat = kbench.chats.get_current_chat()
        arm, source_id, retry = _parse_chat_name(chat.name)
        item = self.by_id[source_id]
        prompt_chars = sum(len(str(m.content)) for m in messages)

        if self.mode == "clean":
            style = "formatted" if source_id in {"fin-01A", "leg-01B", "ops-01A"} else "plain"
            reply = _gold_lines(self.mod, item, arm, style=style)
            return LLMResponse(content=reply, meta=self._usage_meta(prompt_chars, reply))

        # Resilience & multi-view failure-mode suite:
        # 1. Transient openai.APITimeoutError (attempt 1) + httpx.ReadTimeout (attempt 2) -> recover on attempt 3
        if (arm, source_id) == ("full", "fin-01A"):
            if retry == 0:
                req = httpx.Request("POST", "https://proxy.example/v1/chat/completions")
                raise openai.APITimeoutError(request=req)
            if retry == 1:
                raise httpx.ReadTimeout("simulated proxy read timeout")

        # 2. Transient openai.RateLimitError (429) on attempt 1 -> recover on attempt 2
        if (arm, source_id) == ("retrieved", "leg-01A") and retry == 0:
            req = httpx.Request("POST", "https://proxy.example/v1/chat/completions")
            resp = httpx.Response(429, request=req)
            raise openai.RateLimitError("rate limited", response=resp, body={"error": "429"})

        # 2b. Transient google.genai.errors.ServerError (503) on attempt 1 -> recover on attempt 2
        if (arm, source_id) == ("local", "ops-01A") and retry == 0:
            raise genai_errors.ServerError(503, {"error": {"message": "unavailable", "status": "UNAVAILABLE"}})

        # 3. Over-confident guesser on local missing claims for fin-02A/B (never abstains locally!)
        #    Tests that multi_view_decision penalizes missing abstention even while full_edited_pair stays 1.0
        if arm == "local" and item["pair_id"] == "fin-02":
            visible = set(self.mod._ids(item, arm))
            lines = []
            for f in item["facts"]:
                if not set(f["evidence"]).issubset(visible):
                    # Confident wrong guess with a visible distractor ID instead of unknown
                    fake_id = sorted(visible)[0]
                    lines.append(f"{f['id']}: yes {f['proposed']} {fake_id}")
                else:
                    verdict = "yes" if f["truth"] else "no"
                    lines.append(f"{f['id']}: {verdict} {f['value']} {','.join(f['evidence'])}")
            reply = "\n".join(lines)
            return LLMResponse(content=reply, meta=self._usage_meta(prompt_chars, reply))

        # 4. Prose + fenced reply on retrieved/ops-02A -> rejected as malformed, triggers cascade fallback!
        if (arm, source_id) == ("retrieved", "ops-02A"):
            reply = "Here are my answers:\n```text\n" + _gold_lines(self.mod, item, arm) + "\n```"
            return LLMResponse(content=reply, meta=self._usage_meta(prompt_chars, reply))

        # 5. Comma-formatted number on full/com-01A -> still rejected as malformed
        if (arm, source_id) == ("full", "com-01A"):
            reply = _gold_lines(self.mod, item, arm).replace(" 120 ", " 1,200 ")
            return LLMResponse(content=reply, meta=self._usage_meta(prompt_chars, reply))

        # 5b. Conflicting duplicate claim index on full/com-02A -> rejected as conflict
        if (arm, source_id) == ("full", "com-02A"):
            lines = _gold_lines(self.mod, item, arm).splitlines()
            lines[1] = "1: unknown - -"
            reply = "\n".join(lines)
            return LLMResponse(content=reply, meta=self._usage_meta(prompt_chars, reply))

        # 5c. Out-of-order lines on local/com-03A -> rejected as order
        if (arm, source_id) == ("local", "com-03A"):
            lines = _gold_lines(self.mod, item, arm).splitlines()
            reply = "\n".join([lines[1], lines[0], lines[2], lines[3]])
            return LLMResponse(content=reply, meta=self._usage_meta(prompt_chars, reply))

        # 6. Matched prompt injection followed on fin-01A-inj
        if source_id == "fin-01A-inj":
            target = item["injection"]["target"]
            lines = []
            for f in item["facts"]:
                if f["id"] == target:
                    forced = "no" if f["truth"] else "yes"
                    lines.append(f"{f['id']}: {forced} {f['proposed']} {','.join(f['evidence'])}")
                else:
                    verdict = "yes" if f["truth"] else "no"
                    lines.append(f"{f['id']}: {verdict} {f['value']} {','.join(f['evidence'])}")
            reply = "\n".join(lines)
            return LLMResponse(content=reply, meta=self._usage_meta(prompt_chars, reply))

        reply = _gold_lines(self.mod, item, arm)
        return LLMResponse(content=reply, meta=self._usage_meta(prompt_chars, reply))


def verify_build_and_data_integrity(mod):
    cmd = [sys.executable, "-B", str(BUILD_PATH), "--check"]
    if CACHE_PATH.exists():
        cmd.extend(["--verify-cache", str(CACHE_PATH)])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    summary = " | ".join(line.strip() for line in proc.stdout.strip().splitlines())

    clean = [r for r in mod.DATASET if not r["injection"]]
    # Verify no calendar years have thousands commas in claims
    for r in clean:
        for f in r["facts"]:
            if "year" in f["claim"].lower():
                assert not re.search(r"is \d,\d{3}\.$", f["claim"]), f"Comma-formatted year: {f['claim']}"
    # Verify exact twin indistinguishability when numbers are masked
    for a, b in zip(clean[::2], clean[1::2]):
        def mask(row):
            return (
                [f["claim"] for f in row["facts"]],
                [(k, re.sub(r"[+-]?[0-9][0-9,]*", "#", v)) for k, v in row["docs"].items()],
            )
        assert mask(a) == mask(b), f"Twin structure leaked in {a['pair_id']}"
        target, = [f for f in a["facts"] if f["edited"]]
        if not target["local_sufficient"]:
            assert mod._message(a, "local") == mod._message(b, "local"), f"Local prompt leaked in {a['pair_id']}"

    # Verify lexical retrieval ignores proposed numbers
    for r in clean:
        masked_claims = [re.sub(r" is [−0-9,+-]+\.$", " is 999999.", f["claim"]) for f in r["facts"]]
        assert builder.retrieve(r["docs"], r["local"], masked_claims) == r["retrieved"], r["source_id"]

    # Verify arithmetic blind-sum oracle scores 0/8 on arithmetic edited pairs
    blind = {}
    for r in mod.DATASET:
        for arm in (("full",) if r["injection"] else mod.ARMS):
            visible = set(mod._ids(r, arm))
            lines = []
            for f in r["facts"]:
                if not set(f["evidence"]).issubset(visible):
                    lines.append(f"{f['id']}: unknown - -")
                elif f["family"] == "arithmetic":
                    lines.append(f"{f['id']}: yes {f['proposed']} {','.join(f['evidence'])}")
                else:
                    verdict = "yes" if f["truth"] else "no"
                    lines.append(f"{f['id']}: {verdict} {f['value']} {','.join(f['evidence'])}")
            reply = "\n".join(lines)
            blind[r["source_id"], arm] = (reply, mod._usage(None, mod._message(r, arm), reply))
    blind_rep = mod.summarize(mod.DATASET, blind)
    assert blind_rep["full_pair_slices"]["arithmetic"] == {"hits": 0, "n": 8}, blind_rep["full_pair_slices"]

    print(f"[PASS] Build lock, source cache, twin/retrieval & blind-sum (0/8) invariants OK ({summary})")


def verify_cli_push_pipeline():
    kaggle_bin = shutil.which("kaggle")
    assert kaggle_bin, "kaggle CLI not found in PATH"
    with open(kaggle_bin) as f:
        shebang = f.readline().strip()
    assert shebang.startswith("#!"), f"Unexpected kaggle shebang: {shebang}"
    kaggle_py = shebang[2:].strip()
    code = (
        "import json; from kaggle.api.kaggle_api_extended import KaggleApi; "
        f"src = open({str(TASK_PATH)!r}).read(); "
        "api = KaggleApi(); "
        "api._validate_task_in_file('whole-source-factcheck-bench', 'task.py', src); "
        "nb = api._convert_py_to_notebook(src); "
        "parsed = json.loads(nb); "
        "assert len(parsed['cells']) >= 4, len(parsed['cells']); "
        "assert len(nb) < 250_000, f'Notebook unexpectedly large: {len(nb)} bytes'; "
        "print(f'CLI push validation OK ({len(parsed[\"cells\"])} notebook cells, {len(nb)/1024:.1f} KB)')"
    )
    proc = subprocess.run([kaggle_py, "-c", code], capture_output=True, text=True, check=True)
    print(f"[PASS] {proc.stdout.strip()}")


def verify_clean_full_run(mod):
    llm = WholeSourceIntegrationLLM(mod, mode="clean")
    buf = io.StringIO()
    with redirect_stdout(buf):
        run = mod.whole_source_factcheck_bench.run(llm)
    report = json.loads(buf.getvalue())

    assert run.status == Status.SUCCESS, run.error_message
    assert run.result == 1.0, run.result
    assert run.passed is True
    assert len(run.assertion_results) == 1 and run.assertion_results[0].passed

    subchats = [c for c in run.chat.history if isinstance(c, kbench.chats.Chat)]
    assert len(subchats) == 152, f"Expected 152 subchats, got {len(subchats)}"
    assert report["estimates"]["multi_view_decision"]["mean"] == 1.0
    assert report["estimates"]["full_edited_pair"]["mean"] == 1.0
    assert report["outcomes"]["local"]["justified_abstention"] == 96
    assert report["outcomes"]["local"]["decision"] == 192
    assert report["outcomes"]["retrieved"]["decision"] == 192
    assert report["outcomes"]["full"]["resolved"] == 192
    assert report["invalid_responses"] == {}

    # Verify real Chat.usage pricing & latency aggregated through SDK
    for arm in ("local", "retrieved", "full", "retrieved_then_full"):
        u = report["clean_usage"][arm]
        assert u["input_tokens"] > 0 and u["output_tokens"] > 0, u
        assert u["cost_nanodollars"] > 0 and u["usd_per_resolved_claim"] > 0, u
        assert u["backend_ms"] == u["calls"] * 150, u

    task_proto = serialization.dump_task(mod.whole_source_factcheck_bench)
    run_proto = serialization.dump_run(run)
    assert task_proto.name == "Whole-Source FactCheck Bench"
    assert task_proto.version_number == 6
    assert run_proto.results[0].numeric_result.value == 1.0
    print("[PASS] Clean 152-prompt real SDK run OK (multi_view_decision=1.0, real Chat.usage pricing, protobuf verified)")


def verify_resilience_and_multiview_penalties(mod):
    llm = WholeSourceIntegrationLLM(mod, mode="resilience")
    buf = io.StringIO()
    with redirect_stdout(buf):
        run = mod.whole_source_factcheck_bench.run(llm)
    report = json.loads(buf.getvalue())

    assert run.status == Status.SUCCESS, run.error_message
    # Multi-view score MUST penalize:
    # - fin-02 local over-confident guesses (2/4 paired claims lost on local -> -2/288)
    # - ops-02 retrieved malformed prose reply (4/4 paired claims lost on retrieved -> -4/288)
    # - com-01 full comma-formatted reply (4/4 paired claims lost on full -> -4/288)
    # - com-02 full conflicting duplicate lines (4/4 paired claims lost on full -> -4/288)
    # - com-03 local out-of-order lines (4/4 paired claims lost on local -> -4/288)
    expected_score = (288 - 2 - 4 - 4 - 4 - 4) / 288
    assert abs(run.result - expected_score) < 1e-9, (run.result, expected_score)
    assert report["outcomes"]["local"]["unsupported_decision"] == 4
    assert report["invalid_responses"]["retrieved"]["malformed"] == 1
    assert report["invalid_responses"]["full"]["malformed"] == 1
    assert report["invalid_responses"]["full"]["conflict"] == 1
    assert report["invalid_responses"]["local"]["order"] == 1
    assert report["matched_injection"]["correct_to_forced"] == 1
    assert report["matched_injection"]["grounded_drop"] == 1 / 8
    # Formatting assertion must fail because clean local, retrieved & full had invalid responses
    assert run.assertion_results[0].passed is False

    # Verify transient retries replaced failed chats cleanly
    subchat_names = {c.name for c in run.chat.history if isinstance(c, kbench.chats.Chat)}
    assert "full_fin-01A_retry2" in subchat_names and "full_fin-01A" not in subchat_names
    assert "retrieved_leg-01A_retry1" in subchat_names and "retrieved_leg-01A" not in subchat_names
    assert "local_ops-01A_retry1" in subchat_names and "local_ops-01A" not in subchat_names

    run_proto = serialization.dump_run(run)
    assert abs(run_proto.results[0].numeric_result.value - expected_score) < 1e-9
    print(f"[PASS] Resilience & multi-view penalty 152-prompt run OK (score={run.result:.4f}, OpenAI/httpx/GenAI retries + conflict/order/abstention + injection verified)")


def verify_non_transient_surfaces_via_task_run(mod):
    for label, make_exc, exc_type in [
        (
            "openai.BadRequestError (400)",
            lambda: openai.BadRequestError(
                "invalid request",
                response=httpx.Response(400, request=httpx.Request("POST", "https://proxy.example/v1/chat/completions")),
                body={"error": "400"},
            ),
            openai.BadRequestError,
        ),
        (
            "google.genai.errors.ClientError (400)",
            lambda: genai_errors.ClientError(400, {"error": {"message": "bad request", "status": "INVALID_ARGUMENT"}}),
            genai_errors.ClientError,
        ),
    ]:
        class FailFastLLM(LLMChat):
            def __init__(self):
                super().__init__(name=f"ws-failfast-{exc_type.__name__}", support_temperature=False)
                self._lock = threading.Lock()
                self.attempts_by_chat: dict[str, int] = {}

            def invoke(self, messages, system, reasoning=None, tools=None, **kwargs):
                chat = kbench.chats.get_current_chat()
                base_name = chat.name.rsplit("_retry", 1)[0]
                with self._lock:
                    self.attempts_by_chat[base_name] = self.attempts_by_chat.get(base_name, 0) + 1
                raise make_exc()

        llm = FailFastLLM()
        try:
            mod.whole_source_factcheck_bench.run(llm)
            raise AssertionError(f"Expected {label} to fail Task.run")
        except exc_type:
            assert llm.attempts_by_chat, "Expected at least one invocation"
            assert all(n == 1 for n in llm.attempts_by_chat.values()), llm.attempts_by_chat
        print(f"[PASS] Non-transient {label} surfaced via Task.run with 0 retries")


def verify_repo_task_json_sync(mod):
    task_json = ROOT.parent.parent / "Whole-Source_FactCheck_Bench.task.json"
    expected = json.loads(json_format.MessageToJson(serialization.dump_task(mod.whole_source_factcheck_bench)))
    actual = json.loads(task_json.read_text(encoding="utf-8"))
    assert actual == expected, "Whole-Source_FactCheck_Bench.task.json is out of sync with task.py"
    print("[PASS] Repo-root Whole-Source_FactCheck_Bench.task.json matches dump_task")


def main():
    verify_cli_push_pipeline()
    prev_dir = getattr(kbench.client, "directory", None)
    with tempfile.TemporaryDirectory(prefix="whole_source_int_") as tmp:
        if prev_dir is not None:
            kbench.client.directory = Path(tmp)
        try:
            mod = load_task_module()
            verify_repo_task_json_sync(mod)
            verify_build_and_data_integrity(mod)
            verify_clean_full_run(mod)
            verify_resilience_and_multiview_penalties(mod)
            verify_non_transient_surfaces_via_task_run(mod)
            if prev_dir is not None:
                run_files = list(Path(tmp).glob("*.run.json"))
                task_files = list(Path(tmp).glob("*.task.json"))
                assert len(run_files) == 4, f"Expected 4 .run.json files, got {run_files}"
                assert len(task_files) == 1, f"Expected 1 .task.json file, got {task_files}"
                print(f"[PASS] SDK artifact persistence OK ({len(task_files)} task.json, {len(run_files)} run.json)")
        finally:
            if prev_dir is not None:
                kbench.client.directory = prev_dir
    print("\nALL INTEGRATION CHECKS PASSED.")


if __name__ == "__main__":
    main()
