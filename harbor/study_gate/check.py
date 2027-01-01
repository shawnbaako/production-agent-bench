#!/usr/bin/env python3
"""Read-only completeness lint; never authorizes, approves, or seals a study."""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
from contextlib import contextmanager
from pathlib import Path

HEX = re.compile(r"[0-9a-f]{64}")
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
PLACEHOLDERS = {"tbd", "tba", "todo", "placeholder", "changeme", "none", "null", "na", "n-a",
                "unknown", "pending", "unset", "missing", "example", "replace-me", "xxx"}
REVIEW_STAGES = ("calibration", "holdout")
INVENTORY_STAGES = ("development", "reserve")
TRACK_ROLES = {"ambient": "business", "seam": "engineering"}
ATTESTER_ROLES = ("methods", "reproduction")
PRIMARY_DECISIONS = ("accept", "reject", "uncertain")
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class Invalid(ValueError):
    pass


def pairs_no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Invalid("duplicate JSON key")
        out[key] = value
    return out


def reject_constant(_):
    raise Invalid("nonstandard JSON constant")


def valid_token(value):
    return (isinstance(value, str) and TOKEN.fullmatch(value) is not None
            and value.lower() not in PLACEHOLDERS
            and not any(piece in {"tbd", "todo", "placeholder"}
                        for piece in re.split(r"[._-]", value.lower())))


def safe_relpath(value):
    # Validate raw components before any normalization could hide './' or '//'.
    parts = value.split("/") if isinstance(value, str) else []
    if not parts or value.lower() == "n/a" or not all(valid_token(part) for part in parts):
        raise Invalid("evidence path must be a clean, non-placeholder relative path")
    if any(part.split(".")[0].lower() in PLACEHOLDERS for part in parts):
        raise Invalid("evidence path contains a placeholder component")
    return parts


@contextmanager
def regular_file(path, *, dir_fd=None):
    fd = os.open(path, FILE_FLAGS, dir_fd=dir_fd)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Invalid("expected a regular file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            yield stream
    finally:
        os.close(fd)


def scoped_digest(root, relpath):
    parts = safe_relpath(relpath)
    # Walk the CLI-selected root and then the reference using directory FDs.
    # No pathname component (including ancestors of the root) may be a symlink.
    fd = os.open(root.anchor or ".", DIR_FLAGS)
    try:
        root_parts = root.parts[1:] if root.anchor else root.parts
        for part in (*root_parts, *parts[:-1]):
            if part == "..":
                raise Invalid("evidence root may not contain '..'")
            nxt = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = nxt
        with regular_file(parts[-1], dir_fd=fd) as stream:
            digest = hashlib.sha256()
            nonempty = False
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
                nonempty = nonempty or bool(chunk.strip())
            if not nonempty:
                raise Invalid("evidence file is empty or whitespace-only")
            return digest.hexdigest()
    finally:
        os.close(fd)


def check_ref(ref, root, label, problems):
    if not isinstance(ref, dict) or set(ref) != {"path", "sha256"}:
        problems.append(f"{label}: expected {{path, sha256}} evidence reference")
        return
    try:
        digest = ref["sha256"]
        if not isinstance(digest, str) or not HEX.fullmatch(digest):
            raise Invalid("digest must be 64 lowercase hexadecimal characters")
        if scoped_digest(root, ref["path"]) != digest:
            raise Invalid("digest mismatch (evidence drift)")
    except Invalid as exc:
        problems.append(f"{label}: {exc}")
    except OSError:
        problems.append(f"{label}: cannot open scoped evidence (missing, unreadable, or unsafe path)")


def array_field(doc, key, problems):
    value = doc.get(key)
    if isinstance(value, list):
        return value
    problems.append(f"{key}: must be an array")
    return []


def check_exposure(record, stage, root, label, problems):
    status = record.get("exposure_status")
    if status not in ("exposed", "unexposed", "unknown"):
        problems.append(f"{label}: explicit exposure_status required")
    elif stage in ("holdout", "reserve") and status != "unexposed":
        problems.append(f"{label}: {stage} must be affirmatively unexposed")
    check_ref(record.get("exposure_history"), root, f"{label}.exposure_history", problems)


def check_disposition(record, votes, root, label, problems):
    final = record.get("final_disposition")
    if final in ("rejected", "override_rejected", "unresolved"):
        problems.append(f"{label}: final disposition blocks readiness")
    elif final not in ("accepted", "override_accepted"):
        problems.append(f"{label}: final_disposition missing or invalid")
    elif final == "accepted" and votes != ["accept", "accept"]:
        problems.append(f"{label}: ordinary acceptance requires two primary accepts; dissent requires adjudicated override")
    if final in ("override_accepted", "override_rejected"):
        check_ref(record.get("override_rationale"), root, f"{label}.override_rationale", problems)
    if record.get("material_disputes") != "none_open":
        problems.append(f"{label}: material disputes open or unknown")


def lint(doc, root):
    problems = []
    if not isinstance(doc, dict):
        return ["document must be an object"]
    version = doc.get("controlled_version")
    if not valid_token(version):
        problems.append("controlled_version: missing/blank or invalid token")
    reviews = array_field(doc, "review_records", problems)
    inventory = array_field(doc, "inventory", problems)
    attestations = array_field(doc, "attestations", problems)
    if not reviews and not inventory:
        problems.append("no records supplied")

    case_ids, families, buckets, inventory_stages = set(), set(), set(), set()
    lineage_stage, person_role, attester_roles = {}, {}, set()

    def note_identity(identity, role, label):
        if not valid_token(identity):
            problems.append(f"{label}: reviewer_id missing/blank or invalid token")
        elif person_role.setdefault(identity.lower(), role) != role:
            problems.append(f"{label}: reviewer ID crosses roles")

    def note_lineage(record, stage, label):
        for key in ("family_id", "lineage_id"):
            value = record.get(key)
            if not valid_token(value):
                problems.append(f"{label}: {key} missing/blank or invalid token")
            elif stage in (*REVIEW_STAGES, *INVENTORY_STAGES):
                prior = lineage_stage.setdefault((key, value.lower()), stage)
                if prior != stage:
                    problems.append(f"{label}: {key} overlaps {prior} and {stage}")

    for i, record in enumerate(reviews):
        label = f"review_records[{i}]"
        if not isinstance(record, dict):
            problems.append(f"{label}: must be an object")
            continue
        stage, track = record.get("stage"), record.get("track")
        role = TRACK_ROLES.get(track) if isinstance(track, str) else None
        if stage not in REVIEW_STAGES:
            problems.append(f"{label}: stage must be calibration or holdout")
        if role is None:
            problems.append(f"{label}: track must be ambient or seam")
        if stage in REVIEW_STAGES and role is not None:
            buckets.add((stage, track))
        case = record.get("case_id")
        if not valid_token(case):
            problems.append(f"{label}: case_id missing/blank or invalid token")
        elif case.lower() in case_ids:
            problems.append(f"{label}: duplicate case_id")
        else:
            case_ids.add(case.lower())
        note_lineage(record, stage, label)
        check_exposure(record, stage, root, label, problems)
        if not valid_token(record.get("artifact_version")) or record["artifact_version"] != version:
            problems.append(f"{label}: missing, invalid, or drifting artifact_version")
        for key in ("artifact", "preregistration", "criteria", "custody", "budget", "operator", "adjudication_evidence"):
            check_ref(record.get(key), root, f"{label}.{key}", problems)

        primaries = array_field(record, "primary_decisions", problems)
        if len(primaries) != 2:
            problems.append(f"{label}: exactly two qualified human primary decisions required")
        votes, primary_ids = [], set()
        for j, primary in enumerate(primaries):
            field = f"{label}.primary_decisions[{j}]"
            if not isinstance(primary, dict):
                problems.append(f"{field}: must be an object")
                continue
            identity, claimed_role = primary.get("reviewer_id"), primary.get("role")
            if role is None or claimed_role != role:
                problems.append(f"{field}: role must match the case track")
            # Only register valid, allowed roles so unhashable values never become keys.
            note_identity(identity, role, field)
            if valid_token(identity):
                if identity.lower() in primary_ids:
                    problems.append(f"{label}: primary IDs must be distinct")
                primary_ids.add(identity.lower())
            vote = primary.get("decision")
            if vote not in PRIMARY_DECISIONS:
                problems.append(f"{field}: invalid primary decision")
            votes.append(vote)
            for key in ("qualification_ref", "record"):
                check_ref(primary.get(key), root, f"{field}.{key}", problems)
        check_disposition(record, votes, root, label, problems)

    for stage in REVIEW_STAGES:
        for track in TRACK_ROLES:
            if (stage, track) not in buckets:
                problems.append(f"missing {stage}/{track} review records")

    inventory_fields = {"stage", "family_id", "lineage_id", "exposure_status", "exposure_history", "provenance", "custody"}
    for i, record in enumerate(inventory):
        label = f"inventory[{i}]"
        if not isinstance(record, dict):
            problems.append(f"{label}: must be an object")
            continue
        if set(record) - inventory_fields:
            problems.append(f"{label}: inventory is metadata-only; unsupported fields")
        stage = record.get("stage")
        if stage not in INVENTORY_STAGES:
            problems.append(f"{label}: inventory stage must be development or reserve")
        else:
            inventory_stages.add(stage)
            family = record.get("family_id")
            if valid_token(family):
                key = (stage, family.lower())
                if key in families:
                    problems.append(f"{label}: duplicate inventory family")
                families.add(key)
        note_lineage(record, stage, label)
        check_exposure(record, stage, root, label, problems)
        for key in ("provenance", "custody"):
            check_ref(record.get(key), root, f"{label}.{key}", problems)
    for stage in INVENTORY_STAGES:
        if stage not in inventory_stages:
            problems.append(f"missing {stage} inventory records")

    for i, record in enumerate(attestations):
        label = f"attestations[{i}]"
        if not isinstance(record, dict):
            problems.append(f"{label}: must be an object")
            continue
        role = record.get("role")
        if role not in ATTESTER_ROLES:
            problems.append(f"{label}: role must be methods or reproduction")
        else:
            if role in attester_roles:
                problems.append(f"{label}: duplicate {role} attestation")
            if valid_token(record.get("reviewer_id")):
                attester_roles.add(role)
            note_identity(record.get("reviewer_id"), role, label)
        if record.get("disposition") != "attested":
            problems.append(f"{label}: independent attestation missing")
        check_ref(record.get("record"), root, f"{label}.record", problems)
    for role in ATTESTER_ROLES:
        if role not in attester_roles:
            problems.append(f"missing independent {role} attestation")
    check_ref(doc.get("signoff"), root, "human signoff", problems)
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record_file", type=Path)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        with regular_file(args.record_file) as stream:
            doc = json.load(stream, object_pairs_hook=pairs_no_duplicates, parse_constant=reject_constant)
    except Invalid as exc:
        print(f"HOLD: invalid input: {exc}")
        return 2
    except (OSError, ValueError, RecursionError):
        print("HOLD: record is unreadable or not valid JSON")
        return 2
    problems = lint(doc, args.evidence_root)
    if problems:
        print("HOLD — completeness checks failed; no approval or seal is implied.")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("COMPLETE FOR HUMAN REVIEW ONLY — not approval, release, or sealing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
