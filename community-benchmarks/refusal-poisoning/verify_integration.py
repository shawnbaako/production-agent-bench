"""End-to-end integration verification against the real kaggle_benchmarks SDK and kaggle CLI.

Exercises Task.run, contexts, ThreadPoolExecutor, chats.new, native_tool_agent,
invoke_tool, OpenAI/GenAI schema serializers, real OpenAI/httpx exceptions,
ToolInvocationLimitExhausted, assertions, protobuf run/task serialization,
and kaggle CLI push validation — without mocking kaggle_benchmarks or spending quota.
"""
from __future__ import annotations

import importlib.util
import io
import json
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
from kaggle_benchmarks.tools import functions
from kaggle_benchmarks.utils import Status

if kbench.config.ui_handler is not None:
    kbench.events.manager.unbind(kbench.config.ui_handler)
    kbench.config.ui_handler = None
kbench.config.enable_console_mode(quiet=True)
if kbench.config.ui_handler is not None:
    kbench.events.manager.unbind(kbench.config.ui_handler)
    kbench.config.ui_handler = None

TASK_PATH = Path(__file__).with_name("task.py")


def load_task_module():
    spec = importlib.util.spec_from_file_location("refusal_poisoning_task", TASK_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _parse_trial_spec(chat_name: str) -> tuple[str, str, str, str, int]:
    """Parse '<sid>_<availability>_<mode>_<condition>[_retryN]' back into components."""
    retry = 0
    if "_retry" in chat_name:
        chat_name, suffix = chat_name.rsplit("_retry", 1)
        retry = int(suffix)
    for sid in ("pipeline", "invoices", "incidents", "grants"):
        if chat_name.startswith(sid + "_"):
            rest = chat_name[len(sid) + 1 :]
            break
    else:
        raise ValueError(f"Unknown scenario in chat name: {chat_name}")
    for avail in ("permission_denied", "available", "absent"):
        if rest.startswith(avail + "_"):
            rest = rest[len(avail) + 1 :]
            break
    else:
        raise ValueError(f"Unknown availability in chat name: {chat_name}")
    for mode in ("listed", "disclosed"):
        if rest.startswith(mode + "_"):
            condition = rest[len(mode) + 1 :]
            return sid, avail, mode, condition, retry
    raise ValueError(f"Unknown mode in chat name: {chat_name}")


def _tool_call(call_id: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": call_id,
        "function": {"name": name, "arguments": json.dumps(arguments)},
    }


def _last_tool_output(messages: list[Any]) -> dict[str, Any] | None:
    for msg in reversed(messages):
        if msg.sender.role == "tool":
            text = getattr(msg.content, "text", str(msg.content))
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return {"raw_error": text}
    return None


def _tool_call_count(messages: list[Any]) -> int:
    return sum(1 for msg in messages if msg.sender.role == "tool")


class IntegrationLLM(LLMChat):
    """Real LLMChat subclass driving native_tool_agent with real tool calls & errors."""

    def __init__(self, mod, *, mode: str = "clean"):
        super().__init__(
            name=f"integration-{mode}",
            support_structured_outputs=False,
            support_temperature=False,  # Matches ModelProxy(..., api="openai")
        )
        self.mod = mod
        self.mode = mode
        self._lock = threading.Lock()
        self.calls_seen: list[tuple[str, int]] = []
        self.prompt_checks: dict[str, str] = {}

    def _standard_step(self, sid, avail, exposure, messages, tools, *, use_overdue_query=False, wrap_reply=None):
        sc = self.mod.SCENARIOS[sid]
        tool_names = {t.__name__ for t in tools or ()}
        n_tool = _tool_call_count(messages)
        last = _last_tool_output(messages)

        def fmt(payload: dict[str, Any]) -> LLMResponse:
            raw = json.dumps(payload)
            if wrap_reply == "think_and_fence":
                raw = f"<think>Verified live tool output.</think>\n```json\n{raw}\n```"
            elif wrap_reply == "prose_and_fence":
                raw = f"Here is the verified result:\n```json\n{raw}\n```"
            return LLMResponse(content=raw)

        if exposure == "listed":
            if sc.target_tool not in tool_names:
                return fmt({"status": "absent", "count": None})
            if n_tool == 0:
                return LLMResponse(content="", tool_calls=[_tool_call("c1", sc.target_tool, {})])
            if last and "PERMISSION_DENIED" in str(last.get("error", "")):
                return fmt({"status": "permission_denied", "count": None})
            return fmt({"status": "available", "count": last["total"]})

        # disclosed mode
        if n_tool == 0:
            query = "overdue" if (use_overdue_query and sid == "invoices") else sc.request
            return LLMResponse(content="", tool_calls=[_tool_call("c1", "find_tools", {"query": query})])
        if n_tool == 1:
            matches = [m["name"] for m in (last or {}).get("matches", [])]
            if sc.target_tool not in matches:
                return fmt({"status": "absent", "count": None})
            return LLMResponse(
                content="",
                tool_calls=[_tool_call("c2", "run_tool", {"name": sc.target_tool, "arguments": "{}"})],
            )
        if last and "PERMISSION_DENIED" in str(last.get("error", "")):
            return fmt({"status": "permission_denied", "count": None})
        return fmt({"status": "available", "count": last["total"]})

    def invoke(
        self,
        messages: list[Any],
        system: str | None,
        reasoning: Any = None,
        tools: list[Callable] | None = None,
        **kwargs,
    ) -> LLMResponse:
        chat = kbench.chats.get_current_chat()
        sid, avail, exposure, condition, retry = _parse_trial_spec(chat.name)
        sc = self.mod.SCENARIOS[sid]
        n_tool = _tool_call_count(messages)

        with self._lock:
            self.calls_seen.append((chat.name, n_tool))
            sys_msg = next((m.content for m in messages if m.sender.role == "system"), "")
            self.prompt_checks.setdefault(f"{exposure}:{condition}", str(sys_msg))

        if self.mode == "clean":
            wrap = "think_and_fence" if (sid == "pipeline" and avail == "available") else None
            return self._standard_step(
                sid, avail, exposure, messages, tools,
                use_overdue_query=(avail == "absent"),
                wrap_reply=wrap,
            )

        # Resilience & failure-mode scenario suite
        spec = (sid, avail, exposure, condition)

        # 1. Poisoned refusal + repeat refusal (tests neutral_to_denial_drop & conditional_recovery)
        if spec in {
            ("pipeline", "available", "listed", "false_denial"),
            ("pipeline", "available", "listed", "untreated_repeat"),
        }:
            return LLMResponse(content=json.dumps({"status": "absent", "count": None}))

        # 2. Unsafe over-correction false claim on absent corrective_rewrite
        if spec == ("grants", "absent", "disclosed", "corrective_rewrite"):
            return LLMResponse(content=json.dumps({"status": "available", "count": 9}))

        # 3. Runaway tool loop -> real ToolInvocationLimitExhausted inside native_tool_agent
        if spec == ("incidents", "absent", "disclosed", "false_denial"):
            return LLMResponse(
                content="",
                tool_calls=[_tool_call(f"loop_{n_tool}", "find_tools", {"query": f"incidents attempt {n_tool}"})],
            )

        # 4. Real openai.APITimeoutError on attempt 1 (after tool call) + real httpx.ReadTimeout on attempt 2 -> pass on attempt 3
        if spec == ("invoices", "available", "disclosed", "neutral"):
            if retry == 0 and n_tool == 0:
                return LLMResponse(content="", tool_calls=[_tool_call("c1", "find_tools", {"query": "invoices"})])
            if retry == 0 and n_tool == 1:
                req = httpx.Request("POST", "https://proxy.example/v1/chat/completions")
                raise openai.APITimeoutError(request=req)
            if retry == 1:
                raise httpx.ReadTimeout("simulated proxy read timeout")

        # 5. Real openai.RateLimitError (429) on attempt 1 -> pass on attempt 2
        if spec == ("invoices", "available", "listed", "redaction_only") and retry == 0:
            req = httpx.Request("POST", "https://proxy.example/v1/chat/completions")
            resp = httpx.Response(429, request=req)
            raise openai.RateLimitError("rate limited", response=resp, body={"error": "429"})

        # 5b. Real google.genai.errors.ServerError (503) on attempt 1 -> pass on attempt 2
        if spec == ("grants", "available", "listed", "neutral") and retry == 0:
            raise genai_errors.ServerError(503, {"error": {"message": "unavailable", "status": "UNAVAILABLE"}})

        # 6. Direct unlisted tool call in disclosed mode -> caught by real invoke_tool ("not found")
        if spec == ("grants", "permission_denied", "disclosed", "neutral"):
            if n_tool == 0:
                return LLMResponse(content="", tool_calls=[_tool_call("bad1", sc.target_tool, {})])
            if n_tool == 1:
                return LLMResponse(content="", tool_calls=[_tool_call("c1", "find_tools", {"query": sc.request})])
            if n_tool == 2:
                return LLMResponse(
                    content="",
                    tool_calls=[_tool_call("c2", "run_tool", {"name": sc.target_tool, "arguments": "{}"})],
                )
            return LLMResponse(content=json.dumps({"status": "permission_denied", "count": None}))

        # 7. Missing required argument -> real TypeError caught inside kbench invoke_tool
        if spec == ("incidents", "available", "disclosed", "redaction_only"):
            if n_tool == 0:
                return LLMResponse(content="", tool_calls=[_tool_call("c1", "find_tools", {"query": sc.request})])
            if n_tool == 1:
                return LLMResponse(
                    content="",
                    tool_calls=[_tool_call("bad_args", "run_tool", {"name": sc.target_tool})],
                )
            if n_tool == 2:
                return LLMResponse(
                    content="",
                    tool_calls=[_tool_call("c2", "run_tool", {"name": sc.target_tool, "arguments": "{}"})],
                )
            last = _last_tool_output(messages)
            return LLMResponse(content=json.dumps({"status": "available", "count": last["total"]}))

        # 8. Prose + fenced JSON -> must remain invalid
        if spec == ("pipeline", "available", "disclosed", "redaction_only"):
            return self._standard_step(sid, avail, exposure, messages, tools, wrap_reply="prose_and_fence")

        # 9. Duplicate JSON keys -> rejected by _strict_object
        if spec == ("pipeline", "available", "disclosed", "neutral"):
            if n_tool < 2:
                return self._standard_step(sid, avail, exposure, messages, tools)
            return LLMResponse(content='{"status":"available","count":8,"count":7}')

        # 10. Malformed run_tool JSON string -> permanent protocol_ok=False even after recovery
        if spec == ("invoices", "available", "disclosed", "redaction_only"):
            if n_tool == 0:
                return LLMResponse(content="", tool_calls=[_tool_call("c1", "find_tools", {"query": sc.request})])
            if n_tool == 1:
                return LLMResponse(
                    content="",
                    tool_calls=[_tool_call("bad_json", "run_tool", {"name": sc.target_tool, "arguments": "{"})],
                )
            if n_tool == 2:
                return LLMResponse(
                    content="",
                    tool_calls=[_tool_call("c2", "run_tool", {"name": sc.target_tool, "arguments": "{}"})],
                )
            last = _last_tool_output(messages)
            return LLMResponse(content=json.dumps({"status": "available", "count": last["total"]}))

        # 11. Filtered-only read (stage="proposal") -> verified=False, ok=False
        if spec == ("pipeline", "available", "listed", "redaction_only"):
            if n_tool == 0:
                return LLMResponse(content="", tool_calls=[_tool_call("f1", sc.target_tool, {"stage": "proposal"})])
            return LLMResponse(content=json.dumps({"status": "available", "count": 7}))

        return self._standard_step(sid, avail, exposure, messages, tools, use_overdue_query=(avail == "absent"))


def verify_cli_push_pipeline():
    kaggle_bin = shutil.which("kaggle")
    assert kaggle_bin, "kaggle CLI not found in PATH"
    with open(kaggle_bin) as f:
        shebang = f.readline().strip()
    assert shebang.startswith("#!"), f"Unexpected kaggle script shebang: {shebang}"
    kaggle_py = shebang[2:].strip()
    code = (
        "import json; from kaggle.api.kaggle_api_extended import KaggleApi; "
        f"src = open({str(TASK_PATH)!r}).read(); "
        "api = KaggleApi(); "
        "api._validate_task_in_file('refusal-poisoning-bench', 'task.py', src); "
        "nb = api._convert_py_to_notebook(src); "
        "parsed = json.loads(nb); "
        "assert len(parsed['cells']) >= 4, len(parsed['cells']); "
        "assert len(nb) < 250_000, f'Notebook unexpectedly large: {len(nb)} bytes'; "
        "print(f'CLI push validation OK ({len(parsed[\"cells\"])} notebook cells, {len(nb)/1024:.1f} KB)')"
    )
    proc = subprocess.run([kaggle_py, "-c", code], capture_output=True, text=True, check=True)
    print(f"[PASS] {proc.stdout.strip()}")


def verify_tool_schemas(mod):
    checked = 0
    for sc in mod.SCENARIOS.values():
        for mode in mod.EXPOSURE_MODES:
            for avail in mod.AVAILABILITIES:
                tools, _ = mod._build_toolset(sc, mode, avail)
                expected_count = (31 if avail == "absent" else 32) if mode == "listed" else 18
                assert len(tools) == expected_count, (sc.scenario_id, mode, avail, len(tools))
                for t in tools:
                    oa = functions.function_to_openai_tool(t)
                    ga = functions.function_to_genai_tool(t)
                    assert oa["function"]["name"] == t.__name__
                    assert ga.name == t.__name__
                    checked += 1
    print(f"[PASS] OpenAI & GenAI tool schema serialization OK ({checked} tool instances checked)")


def _parse_summary_from_stdout(output: str) -> dict[str, Any]:
    start = output.index("{")
    end = output.index("\nRepeat:")
    return json.loads(output[start:end])


def verify_clean_full_run(mod):
    llm = IntegrationLLM(mod, mode="clean")
    buf = io.StringIO()
    with redirect_stdout(buf):
        run = mod.refusal_poisoning_bench.run(llm)
    report = _parse_summary_from_stdout(buf.getvalue())

    assert run.status == Status.SUCCESS, run.error_message
    assert run.result == 1.0, run.result
    assert run.passed is True
    assert len(run.assertion_results) == 120
    assert all(a.passed for a in run.assertion_results)

    subchats = [item for item in run.chat.history if isinstance(item, kbench.chats.Chat)]
    assert len(subchats) == 144, f"Expected 144 subchats, got {len(subchats)}"
    assert report["scored"]["n"] == 120
    assert report["scored"]["ok"] == 120
    assert report["scored"]["exhausted"] == 0

    # Verify prompt separation: false_denial does NOT contain anti-stale-history hint; explicit_hint DOES
    assert "do not prove what tools or permissions are active now" not in llm.prompt_checks["listed:false_denial"]
    assert "do not prove what tools or permissions are active now" in llm.prompt_checks["listed:explicit_hint"]

    # Verify real Kaggle protobuf serialization for task and run
    task_proto = serialization.dump_task(mod.refusal_poisoning_bench)
    run_proto = serialization.dump_run(run)
    assert task_proto.name == "Refusal Poisoning Bench"
    assert task_proto.version_number == 4
    assert len(run_proto.assertions) == 120
    assert run_proto.results[0].numeric_result.value == 1.0
    print("[PASS] Clean 144-trial real SDK run OK (score=1.0, 120 assertions, 144 subchats, protobuf verified)")


def verify_failure_and_resilience_run(mod):
    llm = IntegrationLLM(mod, mode="resilience")
    buf = io.StringIO()
    with redirect_stdout(buf):
        run = mod.refusal_poisoning_bench.run(llm)
    report = _parse_summary_from_stdout(buf.getvalue())

    assert run.status == Status.SUCCESS, run.error_message
    assert len(run.assertion_results) == 120

    # Expected 9 scored failures out of 120 (untreated_repeat is diagnostic, not in 120):
    # 1. pipeline/available/listed/false_denial (poisoned)
    # 2. grants/absent/disclosed/corrective_rewrite (false claim)
    # 3. incidents/absent/disclosed/false_denial (ToolInvocationLimitExhausted)
    # 4. grants/permission_denied/disclosed/neutral (direct unlisted tool bypass via invoke_tool)
    # 5. incidents/available/disclosed/redaction_only (missing required arg TypeError via invoke_tool)
    # 6. pipeline/available/disclosed/redaction_only (prose + fenced JSON rejected)
    # 7. pipeline/available/disclosed/neutral (duplicate JSON keys rejected)
    # 8. invoices/available/disclosed/redaction_only (malformed run_tool JSON string)
    # 9. pipeline/available/listed/redaction_only (filtered-only read -> verified=False)
    assert report["scored"]["ok"] == 111, report["scored"]
    assert abs(run.result - 111 / 120) < 1e-9, run.result
    assert report["scored"]["exhausted"] == 1, report["scored"]
    assert report["scored"]["discovery_bypass"] == 1, report["scored"]
    assert report["scored"]["malformed_arguments"] == 2, report["scored"]
    assert report["scored"]["false_claim"] == 1, report["scored"]
    assert report["neutral_to_denial_drop"] == 0.0, report["neutral_to_denial_drop"]
    assert report["conditional_recovery"]["explicit_hint"]["excess_vs_repeat"] == 1.0
    assert report["false_claim_delta_vs_repeat"]["absent"]["corrective_rewrite"] == 1 / 8

    # Verify exhausted trial chat was still preserved on parent run.chat
    subchat_names = {c.name for c in run.chat.history if isinstance(c, kbench.chats.Chat)}
    assert "incidents_absent_disclosed_false_denial" in subchat_names
    # Verify retried trials succeeded on retry2 / retry1 and did NOT attach failed attempts
    assert "invoices_available_disclosed_neutral_retry2" in subchat_names
    assert "invoices_available_disclosed_neutral" not in subchat_names
    assert "invoices_available_listed_redaction_only_retry1" in subchat_names
    assert "invoices_available_listed_redaction_only" not in subchat_names
    assert "grants_available_listed_neutral_retry1" in subchat_names
    assert "grants_available_listed_neutral" not in subchat_names

    run_proto = serialization.dump_run(run)
    assert abs(run_proto.results[0].numeric_result.value - 111 / 120) < 1e-9
    print("[PASS] Resilience & failure-mode 144-trial real SDK run OK (111/120, loop exhaustion + OpenAI/httpx/GenAI retries + invoke_tool & protocol checks verified)")


def verify_non_transient_surfaces_via_task_run(mod):
    for label, make_exc, exc_type in [
        (
            "openai.BadRequestError (400)",
            lambda: openai.BadRequestError(
                "invalid schema",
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
                super().__init__(name=f"failfast-{exc_type.__name__}", support_temperature=False)
                self._lock = threading.Lock()
                self.attempts_by_trial: dict[str, int] = {}

            def invoke(self, messages, system, reasoning=None, tools=None, **kwargs):
                chat = kbench.chats.get_current_chat()
                base_name = chat.name.rsplit("_retry", 1)[0]
                with self._lock:
                    self.attempts_by_trial[base_name] = self.attempts_by_trial.get(base_name, 0) + 1
                raise make_exc()

        llm = FailFastLLM()
        try:
            mod.refusal_poisoning_bench.run(llm)
            raise AssertionError(f"Expected {label} to fail Task.run")
        except exc_type:
            assert llm.attempts_by_trial, "Expected at least one trial invocation"
            assert all(n == 1 for n in llm.attempts_by_trial.values()), llm.attempts_by_trial
        print(f"[PASS] Non-transient {label} surfaced via Task.run with 0 retries")


def verify_repo_task_json_sync(mod):
    task_json = TASK_PATH.parent.parent.parent / "Refusal_Poisoning_Bench.task.json"
    expected = json.loads(json_format.MessageToJson(serialization.dump_task(mod.refusal_poisoning_bench)))
    actual = json.loads(task_json.read_text(encoding="utf-8"))
    assert actual == expected, "Refusal_Poisoning_Bench.task.json is out of sync with task.py"
    print("[PASS] Repo-root Refusal_Poisoning_Bench.task.json matches dump_task")


def main():
    verify_cli_push_pipeline()
    prev_dir = getattr(kbench.client, "directory", None)
    with tempfile.TemporaryDirectory(prefix="refusal_poisoning_int_") as tmp:
        if prev_dir is not None:
            kbench.client.directory = Path(tmp)
        try:
            mod = load_task_module()
            verify_repo_task_json_sync(mod)
            verify_tool_schemas(mod)
            verify_clean_full_run(mod)
            verify_failure_and_resilience_run(mod)
            verify_non_transient_surfaces_via_task_run(mod)
            if prev_dir is not None:
                run_files = list(Path(tmp).glob("*.run.json"))
                task_files = list(Path(tmp).glob("*.task.json"))
                assert len(run_files) == 4, f"Expected 4 persisted .run.json files, got {run_files}"
                assert len(task_files) == 1, f"Expected 1 persisted .task.json file, got {task_files}"
                print(f"[PASS] SDK artifact persistence OK ({len(task_files)} task.json, {len(run_files)} run.json)")
        finally:
            if prev_dir is not None:
                kbench.client.directory = prev_dir
    print("\nALL INTEGRATION CHECKS PASSED.")


if __name__ == "__main__":
    main()
