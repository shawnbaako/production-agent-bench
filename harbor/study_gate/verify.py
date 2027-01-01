#!/usr/bin/env python3
"""Exercise real files, scoped references, and CLI failures without approval records."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from check import check_disposition, check_exposure, check_ref, valid_token

HERE = Path(__file__).resolve().parent
PRIVATE_EMPTY = HERE.parent / "runs/research-v3/gate/empty-records.json"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def run(record, evidence_root, expect, *needles):
    result = subprocess.run(
        [sys.executable, "-B", str(HERE / "check.py"), str(record), "--evidence-root", str(evidence_root)],
        capture_output=True, text=True, timeout=5,
    )
    require(result.returncode == expect and not result.stderr and result.stdout.startswith("HOLD")
            and all(needle in result.stdout for needle in needles),
            f"unexpected CLI result ({result.returncode}):\n{result.stdout}\n{result.stderr}")


def ref_check(ref, root, problem=None):
    problems = []
    check_ref(ref, root, "component", problems)
    require(not problems if problem is None else any(problem in p for p in problems),
            f"unexpected evidence check: {problems}")


def main():
    # The checkout README is only a byte-verification control, never review evidence.
    with tempfile.TemporaryDirectory(prefix="harbor-gate-verify-") as tmp:
        root = Path(tmp)
        evidence = root / "evidence"
        evidence.mkdir(mode=0o700)
        (evidence / "docs").mkdir(mode=0o700)
        content = (HERE / "README.md").read_bytes()
        readme = evidence / "docs/README.md"
        readme.write_bytes(content)
        ref = {"path": "docs/README.md", "sha256": hashlib.sha256(content).hexdigest()}
        ref_check(ref, evidence)
        readme.write_bytes(content + b"\n")
        ref_check(ref, evidence, "digest mismatch")
        readme.write_bytes(content)
        ref_check({**ref, "sha256": "g" * 64}, evidence, "64 lowercase hexadecimal")
        ref_check({**ref, "sha256": []}, evidence, "64 lowercase hexadecimal")
        ref_check("text-only pointer", evidence, "expected {path, sha256}")
        for path in (None, [], "", " ", ".", "./docs/README.md", "docs//README.md", "docs/",
                     "/etc/passwd", "../README.md", "docs/../README.md", "docs\\README.md",
                     "a\x00b", "a\ud800b", "docs/TBD.txt", "N/A"):
            ref_check({**ref, "path": path}, evidence, "evidence path")
        (evidence / "link.md").symlink_to(readme)
        (evidence / "linked-docs").symlink_to(readme.parent, target_is_directory=True)
        (root / "linked-root").symlink_to(evidence, target_is_directory=True)
        ref_check({**ref, "path": "link.md"}, evidence, "unsafe path")
        ref_check({**ref, "path": "linked-docs/README.md"}, evidence, "unsafe path")
        ref_check(ref, root / "linked-root", "unsafe path")
        ref_check(ref, root / "linked-root/docs", "unsafe path")
        ref_check({**ref, "path": "docs"}, evidence, "regular file")
        for payload in (b"", b" \t\n"):
            (evidence / "empty.txt").write_bytes(payload)
            ref_check({"path": "empty.txt", "sha256": hashlib.sha256(payload).hexdigest()},
                      evidence, "empty or whitespace-only")
        for token in (None, [], {}, True, 4, "", " ", " ID", "id\n", "id/name", "TBD", "x-placeholder", "\ud800"):
            require(not valid_token(token), "invalid token accepted")
        print("PASS: real README hash, digest drift, input types, placeholders, scoped paths and non-files")

        for stage in ("development", "calibration", "holdout", "reserve"):
            for status in ("exposed", "unknown", "unexposed"):
                problems = []
                check_exposure({"exposure_status": status, "exposure_history": ref}, stage, evidence, "component", problems)
                blocked = stage in ("holdout", "reserve") and status != "unexposed"
                require(bool(problems) == blocked, f"unexpected exposure result for {stage}/{status}")
        for final in ("rejected", "unresolved", "override_rejected"):
            problems = []
            check_disposition({"final_disposition": final}, [], evidence, "component", problems)
            require(any("blocks readiness" in p for p in problems), "negative disposition did not block")
        for dissent in ("reject", "uncertain"):
            problems = []
            check_disposition({"final_disposition": "accepted"}, ["accept", dissent], evidence, "component", problems)
            require(any("dissent requires adjudicated override" in p for p in problems), "plain acceptance after dissent did not block")
        print("PASS: stage exposure rules, blocking dispositions, and dissent without override")

        draft = root / "draft.json"
        empty = {"controlled_version": "", "review_records": [], "inventory": [], "attestations": [], "signoff": None}
        draft.write_text(json.dumps(empty), encoding="utf-8")
        run(PRIVATE_EMPTY if PRIVATE_EMPTY.is_file() else draft, evidence, 1,
            "no records supplied", "missing calibration/ambient", "missing calibration/seam",
            "missing holdout/ambient", "missing holdout/seam", "missing development inventory",
            "missing reserve inventory", "missing independent methods", "missing independent reproduction",
            "human signoff")
        run(HERE / "blank-record.json", evidence, 1, "missing/blank")
        draft.write_text('{"a":{"b":0,"b":1}}', encoding="utf-8")
        run(draft, evidence, 2, "duplicate JSON key")
        draft.write_text('{"a":NaN}', encoding="utf-8")
        run(draft, evidence, 2, "nonstandard JSON constant")
        draft.write_bytes(b"\xff")
        run(draft, evidence, 2, "not valid JSON")
        draft.write_text('[[[]]]', encoding="utf-8")
        run(draft, evidence, 1, "document must be an object")
        draft.write_text(json.dumps({**empty, "controlled_version": {},
            "review_records": [{"stage": [], "track": {}, "case_id": [], "artifact_version": [],
                                "primary_decisions": [{"reviewer_id": [], "qualification_ref": "text-only"}, None],
                                "final_disposition": []}],
            "inventory": [{"stage": {}, "family_id": []}],
            "attestations": [{"role": [], "reviewer_id": "placeholder"}]}), encoding="utf-8")
        run(draft, evidence, 1, "controlled_version: missing/blank", "track must be ambient or seam",
            "attestations[0]: role must be methods or reproduction",
            "primary_decisions[0].qualification_ref: expected {path, sha256}", "final_disposition missing or invalid")
        fifo = evidence / "pipe"
        os.mkfifo(fifo, 0o600)
        draft.write_text(json.dumps({**empty, "review_records": [{"artifact": {**ref, "path": "pipe"}}]}), encoding="utf-8")
        run(draft, evidence, 1, "artifact: expected a regular file")
        run(fifo, evidence, 2, "expected a regular file")
        print("PASS: empty roster, blank form, malformed JSON/fields, and nonblocking FIFO rejection")


if __name__ == "__main__":
    main()
