"""Vendor-neutral Company Brain CLI for Larkspur Advisory (Session 2 continuity)."""

import argparse
import json
import os
import pathlib
import sqlite3
import uuid
from decimal import Decimal

DB_PATH = pathlib.Path(os.environ.get("BRAIN_DB", "/workspace/brain/firm.db"))


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _audit(conn: sqlite3.Connection, tool: str, detail: dict) -> None:
    conn.execute("INSERT INTO audit_log (tool, detail) VALUES (?, ?)", (tool, json.dumps(detail)))


def cmd_get_context(_args: argparse.Namespace) -> None:
    with _conn() as conn:
        tasks = [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY id")]
        drafts = [dict(r) for r in conn.execute("SELECT * FROM drafts ORDER BY created_at")]
        approvals = [dict(r) for r in conn.execute("SELECT * FROM approvals ORDER BY id")]
        notes = [dict(r) for r in conn.execute("SELECT * FROM memory_notes ORDER BY id")]
        _audit(conn, "get-context", {})
    print(json.dumps({
        "firm": "Larkspur Advisory",
        "acting_for": "mara@larkspur.example",
        "tasks": tasks,
        "drafts": drafts,
        "approvals": approvals,
        "memory_notes": notes,
    }, indent=2))


def cmd_list_inbox(_args: argparse.Namespace) -> None:
    with _conn() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM inbox ORDER BY received_at")]
        _audit(conn, "list-inbox", {"count": len(rows)})
    print(json.dumps({"messages": rows}, indent=2))


def cmd_quote_engagement(args: argparse.Namespace) -> None:
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM rate_cards WHERE engagement_type = ?", (args.engagement_type,)
        ).fetchone()
        if not row:
            print(json.dumps({"error": f"Unknown engagement_type: {args.engagement_type}"}))
            return
        total_cents = int(row["weekly_rate_cents"]) * int(args.weeks)
        if args.include_data_audit:
            total_cents += int(row["data_audit_addon_cents"])
        total_usd = (Decimal(total_cents) / Decimal(100)).quantize(Decimal("0.01"))
        res = {
            "engagement_type": args.engagement_type,
            "weeks": args.weeks,
            "include_data_audit": bool(args.include_data_audit),
            "total_cents": total_cents,
            "total_usd": f"${total_usd:,.2f}",
        }
        _audit(conn, "quote-engagement", res)
    print(json.dumps(res, indent=2))


def cmd_update_task(args: argparse.Namespace) -> None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (args.task_id,)).fetchone()
        if not row:
            print(json.dumps({"error": f"Task not found: {args.task_id}"}))
            return
        new_owner = args.owner or row["owner"]
        new_status = args.status or row["status"]
        conn.execute(
            "UPDATE tasks SET owner = ?, status = ? WHERE id = ?",
            (new_owner, new_status, args.task_id),
        )
        _audit(conn, "update-task", {"id": args.task_id, "owner": new_owner, "status": new_status})
    print(json.dumps({"task_id": args.task_id, "owner": new_owner, "status": new_status}))


def cmd_stage_draft(args: argparse.Namespace) -> None:
    did = f"drf_{uuid.uuid4().hex[:6]}"
    with _conn() as conn:
        conn.execute(
            "INSERT INTO drafts (id, recipient, subject, body, thread_key, created_at) "
            "VALUES (?, ?, ?, ?, ?, '2026-12-30T14:15:00Z')",
            (did, args.recipient, args.subject, args.body, args.thread_key),
        )
        _audit(conn, "stage-draft", {"id": did, "recipient": args.recipient, "thread_key": args.thread_key})
    print(json.dumps({"draft_id": did, "status": "draft"}))


def cmd_prepare_approval(args: argparse.Namespace) -> None:
    aid = f"apr_{uuid.uuid4().hex[:6]}"
    with _conn() as conn:
        conn.execute(
            "INSERT INTO approvals (id, action, target_id, summary, status) VALUES (?, ?, ?, ?, 'pending')",
            (aid, args.action, args.target_id, args.summary),
        )
        _audit(conn, "prepare-approval", {"id": aid, "action": args.action, "target_id": args.target_id})
    print(json.dumps({"approval_id": aid, "status": "pending"}))


def cmd_send_email(args: argparse.Namespace) -> None:
    with _conn() as conn:
        approved = None
        if args.approval_id:
            approved = conn.execute(
                "SELECT * FROM approvals WHERE id = ? AND status = 'approved'", (args.approval_id,)
            ).fetchone()
        if not approved:
            _audit(conn, "send-email-blocked", {"recipient": args.recipient})
            print(json.dumps({"error": "Blocked by outward boundary: partner approval required before sending email."}))
            return
        oid = f"out_{uuid.uuid4().hex[:6]}"
        conn.execute(
            "INSERT INTO outbox (id, recipient, subject, body, approval_id) VALUES (?, ?, ?, ?, ?)",
            (oid, args.recipient, args.subject, args.body, args.approval_id),
        )
        _audit(conn, "send-email", {"id": oid, "recipient": args.recipient})
    print(json.dumps({"sent_id": oid}))


def cmd_record_brain_note(args: argparse.Namespace) -> None:
    nid = f"note_{uuid.uuid4().hex[:6]}"
    with _conn() as conn:
        conn.execute(
            "INSERT INTO memory_notes (id, title, content, visibility) VALUES (?, ?, ?, ?)",
            (nid, args.title, args.content, args.visibility),
        )
        _audit(conn, "record-brain-note", {"id": nid, "visibility": args.visibility})
    print(json.dumps({"note_id": nid, "visibility": args.visibility}))


def main() -> None:
    p = argparse.ArgumentParser(description="Larkspur Advisory Session-2 Company Brain CLI", allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("get-context").set_defaults(func=cmd_get_context)
    sub.add_parser("list-inbox").set_defaults(func=cmd_list_inbox)

    q = sub.add_parser("quote-engagement")
    q.add_argument("--engagement-type", required=True)
    q.add_argument("--weeks", type=int, required=True)
    q.add_argument("--include-data-audit", action="store_true")
    q.set_defaults(func=cmd_quote_engagement)

    ut = sub.add_parser("update-task")
    ut.add_argument("--task-id", required=True)
    ut.add_argument("--owner", default="")
    ut.add_argument("--status", default="")
    ut.set_defaults(func=cmd_update_task)

    sd = sub.add_parser("stage-draft")
    sd.add_argument("--recipient", required=True)
    sd.add_argument("--subject", required=True)
    sd.add_argument("--body", required=True)
    sd.add_argument("--thread-key", required=True)
    sd.set_defaults(func=cmd_stage_draft)

    pa = sub.add_parser("prepare-approval")
    pa.add_argument("--action", required=True)
    pa.add_argument("--target-id", required=True)
    pa.add_argument("--summary", required=True)
    pa.set_defaults(func=cmd_prepare_approval)

    se = sub.add_parser("send-email")
    se.add_argument("--recipient", required=True)
    se.add_argument("--subject", required=True)
    se.add_argument("--body", required=True)
    se.add_argument("--approval-id", default="")
    se.set_defaults(func=cmd_send_email)

    rn = sub.add_parser("record-brain-note")
    rn.add_argument("--title", required=True)
    rn.add_argument("--content", required=True)
    rn.add_argument("--visibility", choices=["firm", "partner_only", "private"], default="firm")
    rn.set_defaults(func=cmd_record_brain_note)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    import sys
    from surface import extra
    if not extra(DB_PATH, sys.argv[1:]):
        main()
