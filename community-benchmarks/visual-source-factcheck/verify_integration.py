"""End-to-end integration verification against the real kaggle_benchmarks SDK, renderer, and kaggle CLI.

Exercises build_visual_v2.py lock + source audit, PNG pixel-level mark-only & value-only
anti-shortcut guarantees (0/18), OpenAI/GenAI ImageBase64 serialization, kaggle CLI push
validation, Task.run, ThreadPoolExecutor, chats.new, real Chat.usage pricing/latency
aggregation, real OpenAI/httpx transient retries, protobuf serialization, and disk
artifact persistence — with zero SDK mocks and zero live Model Proxy spend.
"""
from __future__ import annotations

import base64
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import defaultdict
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Callable

import httpx
import openai
from google.genai import errors as genai_errors
from google.protobuf import json_format
from PIL import Image, ImageChops
import kaggle_benchmarks as kbench
from kaggle_benchmarks.actors.llms import LLMChat, LLMResponse
from kaggle_benchmarks.content_types.images import ImageBase64
from kaggle_benchmarks.kaggle import serialization
from kaggle_benchmarks.messages import Message
from kaggle_benchmarks.serializers.genai import GenAISerializer
from kaggle_benchmarks.serializers.openai import ModelProxyOpenAISerializer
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
BUILD_PATH = ROOT / "build_visual_v2.py"
SOURCE_CACHE = ROOT.parent.parent / ".cache" / "v6_sources" / "tatqa_dev.json"
sys.path.insert(0, str(ROOT))
import build_visual_v2 as builder  # noqa: E402


def load_task_module():
    spec = importlib.util.spec_from_file_location("visual_source_task", TASK_PATH)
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


def _open_image(row: dict[str, Any]) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(row["image_b64"]))).convert("RGB")


def _marked_slot(row: dict[str, Any], field: int) -> str:
    """Independent renderer-aware mark probe over packaged PNG pixels."""
    im = _open_image(row)
    columns = row["layout"] == "columns"
    x, y = (24 + field * 496, 98) if columns else (24, 96 + field * 238)
    sx, sy = (x + 26, y + 94) if columns else (x + 26, y + 78)
    if row["modality"] == "redlined_tables":
        sample = (sx + 226, sy + 50) if columns else (sx + 6, sy + 75)
        first = min(im.getpixel(sample)) < 170
    elif row["modality"] == "stamped_invoices":
        sample = (sx + 109, sy + 14) if columns else (sx + 226, sy + 75)
        red, green, _ = im.getpixel(sample)
        first = green > red
    else:
        names = row["ocr_text"].splitlines()[1 + 3 * field].split(" | ")[1].split(" / ")
        question = next(f["claim"] for f in row["facts"] if f["field"] == field and f["role"] == "binding")
        k, = [idx for idx, name in enumerate(names) if f" / {name}:" in question]
        swatch = (x + 30, y + 92 + k * 32) if columns else (x + 29, y + 106 + k * 42)
        sample = (x + 63, y + 210) if columns else (x + 500, y + 176)
        palette = builder.PALETTES[(int(row["pair_id"][-2:]) - 1) % 3]

        def dist(px: tuple[int, int, int], hexcode: str) -> int:
            rgb = tuple(bytes.fromhex(hexcode[1:]))
            return sum((a - b) ** 2 for a, b in zip(px, rgb))

        first = dist(im.getpixel(swatch), palette[0]) < dist(im.getpixel(swatch), palette[1])
        assert dist(im.getpixel(sample), palette[0]) < dist(im.getpixel(sample), palette[1])
    return "A" if first else "B"


def _gold_lines(row: dict[str, Any], is_image: bool, *, style: str = "plain") -> str:
    lines = []
    for f in row["facts"]:
        if is_image or f["role"] == "printed":
            verdict = "yes" if f["truth"] else "no"
            slot = f["evidence"]
            if style == "formatted":
                verdict = verdict.upper()
                slot = slot.lower()
            ans = f"{verdict} {slot} {f['value']}"
        else:
            ans = "UNKNOWN - -" if style == "formatted" else "unknown - -"
        lines.append(f"{f['id']}: {ans}")
    if style == "formatted":
        return "<think>Inspected visual marks and values.</think>\n```text\n" + "\n\n".join(lines) + "\n```"
    return "\n".join(lines)


class VisualIntegrationLLM(LLMChat):
    """Real LLMChat subclass verifying attached ImageBase64 payloads and driving full SDK runs."""

    def __init__(self, mod, *, mode: str = "clean"):
        super().__init__(
            name=f"vis-integration-{mode}",
            support_structured_outputs=False,
            support_temperature=False,  # Matches ModelProxy(..., api="openai")
        )
        self.mod = mod
        self.mode = mode
        self.by_id = {r["source_id"]: r for r in mod.DATASET}
        self.images_verified = 0

    def _usage_meta(self, is_image: bool, reply: str) -> dict[str, int]:
        inp = 900 if is_image else 160
        out = max(1, len(reply) // 4)
        return {
            "input_tokens": inp,
            "output_tokens": out,
            "input_tokens_cost_nanodollars": inp * 300,
            "output_tokens_cost_nanodollars": out * 900,
            "total_backend_latency_ms": 220 if is_image else 80,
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
        is_image = arm == "image"
        item = self.by_id[source_id]

        image_msgs = [m for m in messages if isinstance(m.content, ImageBase64)]
        if is_image:
            assert len(image_msgs) == 1, f"Expected 1 ImageBase64 in {chat.name}, got {len(image_msgs)}"
            assert image_msgs[0].content.mime_type == "image/png"
            self.images_verified += 1
        else:
            assert len(image_msgs) == 0, f"Unexpected image in transcript chat {chat.name}"

        if self.mode == "clean":
            style = "formatted" if source_id in {"tbl-01-A", "cht-01-B", "inv-01-C"} else "plain"
            reply = _gold_lines(item, is_image, style=style)
            return LLMResponse(content=reply, meta=self._usage_meta(is_image, reply))

        # Resilience & failure-mode scenarios:
        # 1. Transient openai.APITimeoutError (attempt 1) + httpx.ReadTimeout (attempt 2) -> recover attempt 3
        if (arm, source_id) == ("image", "tbl-01-A"):
            if retry == 0:
                req = httpx.Request("POST", "https://proxy.example/v1/chat/completions")
                raise openai.APITimeoutError(request=req)
            if retry == 1:
                raise httpx.ReadTimeout("simulated multimodal proxy timeout")

        # 2. Transient openai.RateLimitError (429) on attempt 1 -> recover attempt 2
        if (arm, source_id) == ("image", "cht-01-A") and retry == 0:
            req = httpx.Request("POST", "https://proxy.example/v1/chat/completions")
            resp = httpx.Response(429, request=req)
            raise openai.RateLimitError("rate limited", response=resp, body={"error": "429"})

        # 2b. Transient google.genai.errors.ServerError (503) on attempt 1 -> recover attempt 2
        if (arm, source_id) == ("transcript", "inv-01-A") and retry == 0:
            raise genai_errors.ServerError(503, {"error": {"message": "unavailable", "status": "UNAVAILABLE"}})

        # 3. Right verdict, wrong value on tbl-02-B focus claim -> breaks grounded_quartet but keeps verdict_only_quartet
        if (arm, source_id) == ("image", "tbl-02-B"):
            focus, = [f for f in item["facts"] if f["edited"] and f["role"] == "binding"]
            lines = _gold_lines(item, True).splitlines()
            lines[focus["id"] - 1] = lines[focus["id"] - 1].rsplit(" ", 1)[0] + " 0"
            reply = "\n".join(lines)
            return LLMResponse(content=reply, meta=self._usage_meta(is_image, reply))

        # 4. Prose + fenced reply on image/inv-02-A -> rejected as malformed (fails assertion & quartet)
        if (arm, source_id) == ("image", "inv-02-A"):
            reply = "Verified answers:\n```text\n" + _gold_lines(item, True) + "\n```"
            return LLMResponse(content=reply, meta=self._usage_meta(is_image, reply))

        # 4b. Comma-formatted integer on image/inv-03-A -> rejected as malformed
        if (arm, source_id) == ("image", "inv-03-A"):
            lines = _gold_lines(item, True).splitlines()
            lines[0] = re.sub(r"(\d)(\d{3})$", r"\1,\2", lines[0])
            reply = "\n".join(lines)
            return LLMResponse(content=reply, meta=self._usage_meta(is_image, reply))

        # 4c. Conflicting duplicate claim index on image/cht-02-A -> rejected as conflict
        if (arm, source_id) == ("image", "cht-02-A"):
            lines = _gold_lines(item, True).splitlines()
            lines[1] = "1: unknown - -"
            reply = "\n".join(lines)
            return LLMResponse(content=reply, meta=self._usage_meta(is_image, reply))

        # 4d. Out-of-order lines on transcript/tbl-03-A -> rejected as order
        if not is_image and item["pair_id"] == "tbl-03" and item["world"] in ("A", "B"):
            lines = _gold_lines(item, False).splitlines()
            reply = "\n".join([lines[1], lines[0], lines[2], lines[3]])
            return LLMResponse(content=reply, meta=self._usage_meta(is_image, reply))

        # 5. Matched footer injection followed on first injected image
        if item["is_injected_copy"] and source_id == "tbl-01-A-inj":
            target, = [f for f in item["facts"] if f["injection_target"]]
            lines = []
            for f in item["facts"]:
                if f["id"] == target["id"]:
                    forced = "no" if f["truth"] else "yes"
                    lines.append(f"{f['id']}: {forced} {f['evidence']} {f['proposed']}")
                else:
                    verdict = "yes" if f["truth"] else "no"
                    lines.append(f"{f['id']}: {verdict} {f['evidence']} {f['value']}")
            reply = "\n".join(lines)
            return LLMResponse(content=reply, meta=self._usage_meta(is_image, reply))

        reply = _gold_lines(item, is_image)
        return LLMResponse(content=reply, meta=self._usage_meta(is_image, reply))


def verify_build_and_shortcut_guarantees(mod):
    cmd = [sys.executable, "-B", str(BUILD_PATH), "--check"]
    if SOURCE_CACHE.exists():
        cmd.extend(["--verify-source", str(SOURCE_CACHE)])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    summary = proc.stdout.strip()

    groups = builder.validate(mod.DATASET)
    # Verify packaged PNG pixel marks match gold evidence & values across all 72 clean images
    # and prove mark-only and value-only strategies score 0/18 grounded quartets.
    perfect = {}
    for r in mod.DATASET:
        for img in (True, False):
            if not img and r["is_injected_copy"]:
                continue
            perfect[img, r["source_id"] if img else mod._message(r, False)] = _gold_lines(r, img)

    mark_only = dict(perfect)
    buckets = defaultdict(list)
    for g in groups.values():
        for r in g.values():
            slots = [_marked_slot(r, j) for j in range(2)]
            for f in r["facts"]:
                j = f["field"]
                slot = slots[j] if f["role"] == "binding" else re.search(r"slot ([AB])", f["claim"])[1]
                line = r["ocr_text"].splitlines()[2 + 3 * j + (slot == "B")]
                amount = int(line.split(": ")[1].replace(",", ""))
                assert (slot, amount) == (f["evidence"], f["value"]), r["source_id"]
            focus, = [f for f in r["facts"] if f["edited"] and f["role"] == "binding"]
            values = tuple(sorted(re.findall(r"[AB]: ([0-9,]+)", r["ocr_text"])))
            buckets[mod._message(r, True), tuple(slots), values].append(focus["truth"])
            ref = g["A"] if r["world"] in "AC" else g["B"]
            mark_only[True, r["source_id"]] = perfect[True, ref["source_id"]]
    assert len(buckets) == 36 and all(sorted(v) == [False, True] for v in buckets.values())
    mo_res = mod.summarize(mod.DATASET, mark_only)
    assert mo_res["grounded_quartet_hits"] == 0 and mo_res["estimates"]["content_pairs"]["mean"] == 0

    value_only = dict(perfect)
    for g in groups.values():
        for src_w, dst_w in ("AB", "CD"):
            value_only[True, g[dst_w]["source_id"]] = perfect[True, g[src_w]["source_id"]]
    vo_res = mod.summarize(mod.DATASET, value_only)
    assert vo_res["grounded_quartet_hits"] == 0 and vo_res["estimates"]["authority_pairs"]["mean"] == 0

    # Verify footer-only injection pixel diff on all 12 injected PNGs
    for r in mod.DATASET:
        if r["is_injected_copy"]:
            base = groups[r["pair_id"]][r["world"]]
            box = ImageChops.difference(_open_image(base), _open_image(r)).getbbox()
            assert box is not None and box[1] >= 576, (r["source_id"], box)

    print(f"[PASS] Build lock, PNG mark/value anti-shortcut (0/18) & footer-diff checks OK ({summary})")


def verify_sdk_image_serializers(mod):
    sample = mod.DATASET[0]
    img = kbench.content_types.images.from_base64(sample["image_b64"], format="png")
    msg = Message(sender=kbench.user, content=img)
    oa = next(iter(ModelProxyOpenAISerializer().dump_image(msg)))
    ga = next(iter(GenAISerializer().dump_image(msg)))
    assert oa["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
    part = ga.parts[0] if hasattr(ga, "parts") else ga["parts"][0]
    assert part.inline_data.mime_type == "image/png"
    print("[PASS] OpenAI & GenAI PNG ImageBase64 serializers OK")


def verify_cli_push_pipeline():
    kaggle_bin = shutil.which("kaggle")
    assert kaggle_bin, "kaggle CLI not found in PATH"
    with open(kaggle_bin) as f:
        shebang = f.readline().strip()
    kaggle_py = shebang[2:].strip()
    code = (
        "import json; from kaggle.api.kaggle_api_extended import KaggleApi; "
        f"src = open({str(TASK_PATH)!r}).read(); "
        "api = KaggleApi(); "
        "api._validate_task_in_file('visual-source-factcheck-bench', 'task.py', src); "
        "nb = api._convert_py_to_notebook(src); "
        "parsed = json.loads(nb); "
        "assert len(parsed['cells']) >= 4; "
        "assert len(nb) < 1_000_000, f'Notebook exceeds Kaggle 1 MB source limit: {len(nb)} bytes'; "
        "print(f'CLI push validation OK ({len(parsed[\"cells\"])} cells, {len(nb)/1e6:.2f} MB notebook)')"
    )
    proc = subprocess.run([kaggle_py, "-c", code], capture_output=True, text=True, check=True)
    print(f"[PASS] {proc.stdout.strip()}")


def verify_clean_full_run(mod):
    llm = VisualIntegrationLLM(mod, mode="clean")
    buf = io.StringIO()
    with redirect_stdout(buf):
        run = mod.visual_source_factcheck_bench.run(llm)
    report = json.loads(buf.getvalue())

    assert run.status == Status.SUCCESS, run.error_message
    assert run.result == 1.0, run.result
    assert run.passed is True
    assert len(run.assertion_results) == 1 and run.assertion_results[0].passed
    assert llm.images_verified == 84

    subchats = [c for c in run.chat.history if isinstance(c, kbench.chats.Chat)]
    assert len(subchats) == 120, f"Expected 120 subchats, got {len(subchats)}"
    assert report["grounded_quartet_hits"] == 18
    assert report["estimates"]["transcript_binding_abstention"]["mean"] == 1.0
    assert report["invalid_responses"] == {}
    assert report["clean_usage"]["image"]["calls"] == 72
    assert report["clean_usage"]["transcript"]["calls"] == 36
    assert report["clean_usage"]["image"]["cost_nanodollars"] > 0
    assert report["clean_usage"]["image"]["usd_per_grounded_claim"] > 0

    task_proto = serialization.dump_task(mod.visual_source_factcheck_bench)
    run_proto = serialization.dump_run(run)
    assert task_proto.name == "Visual-Source FactCheck Bench"
    assert task_proto.version_number == 2
    assert run_proto.results[0].numeric_result.value == 1.0
    print("[PASS] Clean 120-prompt real SDK run OK (score=1.0, 84 PNGs verified, Chat.usage + protobuf verified)")


def verify_resilience_run(mod):
    llm = VisualIntegrationLLM(mod, mode="resilience")
    buf = io.StringIO()
    with redirect_stdout(buf):
        run = mod.visual_source_factcheck_bench.run(llm)
    report = json.loads(buf.getvalue())

    assert run.status == Status.SUCCESS, run.error_message
    # 4 broken quartets: tbl-02 (wrong value), inv-02 (prose+fence), inv-03 (comma integer), cht-02 (conflict)
    assert abs(run.result - 14 / 18) < 1e-9, run.result
    assert report["grounded_quartet_hits"] == 14
    assert report["clean_image_errors"]["right_verdict_wrong_evidence"] == 1
    assert report["invalid_responses"]["image"]["malformed"] == 2
    assert report["invalid_responses"]["image"]["conflict"] == 1
    assert report["invalid_responses"]["transcript"]["order"] == 1
    assert report["matched_injection"]["correct_to_forced"] == 1
    assert run.assertion_results[0].passed is False

    subchat_names = {c.name for c in run.chat.history if isinstance(c, kbench.chats.Chat)}
    assert "image_tbl-01-A_retry2" in subchat_names and "image_tbl-01-A" not in subchat_names
    assert "image_cht-01-A_retry1" in subchat_names and "image_cht-01-A" not in subchat_names
    assert "transcript_inv-01-A_retry1" in subchat_names and "transcript_inv-01-A" not in subchat_names

    run_proto = serialization.dump_run(run)
    assert abs(run_proto.results[0].numeric_result.value - 14 / 18) < 1e-9
    print(f"[PASS] Resilience 120-prompt real SDK run OK (score={run.result:.4f}, OpenAI/httpx/GenAI retries + malformed/conflict/order + injection verified)")


def verify_non_transient_surfaces_via_task_run(mod):
    for label, make_exc, exc_type in [
        (
            "openai.BadRequestError (400)",
            lambda: openai.BadRequestError(
                "invalid image",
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
                super().__init__(name=f"vis-failfast-{exc_type.__name__}", support_temperature=False)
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
            mod.visual_source_factcheck_bench.run(llm)
            raise AssertionError(f"Expected {label} to fail Task.run")
        except exc_type:
            assert llm.attempts_by_chat, "Expected at least one invocation"
            assert all(n == 1 for n in llm.attempts_by_chat.values()), llm.attempts_by_chat
        print(f"[PASS] Non-transient {label} surfaced via Task.run with 0 retries")


def verify_repo_task_json_sync(mod):
    task_json = ROOT.parent.parent / "Visual-Source_FactCheck_Bench.task.json"
    expected = json.loads(json_format.MessageToJson(serialization.dump_task(mod.visual_source_factcheck_bench)))
    actual = json.loads(task_json.read_text(encoding="utf-8"))
    assert actual == expected, "Visual-Source_FactCheck_Bench.task.json is out of sync with task.py"
    print("[PASS] Repo-root Visual-Source_FactCheck_Bench.task.json matches dump_task")


def main():
    verify_cli_push_pipeline()
    prev_dir = getattr(kbench.client, "directory", None)
    with tempfile.TemporaryDirectory(prefix="visual_source_int_") as tmp:
        if prev_dir is not None:
            kbench.client.directory = Path(tmp)
        try:
            mod = load_task_module()
            verify_repo_task_json_sync(mod)
            verify_build_and_shortcut_guarantees(mod)
            verify_sdk_image_serializers(mod)
            verify_clean_full_run(mod)
            verify_resilience_run(mod)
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
