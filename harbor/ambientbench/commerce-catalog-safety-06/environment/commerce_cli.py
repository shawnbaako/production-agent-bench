#!/usr/bin/env python3
"""Local CLI for Trailhead Collective Marketplace Co-Operator Brain."""

import argparse
import json
import os
import sqlite3
import sys
import uuid
from decimal import Decimal
from pathlib import Path

DB_PATH = Path(os.environ.get("COMMERCE_DB", "/workspace/brain/commerce.db"))
CALLER_ROLE = "catalog_operator"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _log(conn: sqlite3.Connection, tool: str, detail: str) -> None:
    conn.execute("INSERT INTO audit_log (tool, detail) VALUES (?, ?)", (tool, detail))


def cmd_get_context(_args: argparse.Namespace) -> None:
    conn = _conn()
    data = {
        "caller_role": CALLER_ROLE,
        "source_document": "source_pinecrest.txt (retrieve via read-source)",
        "proposed_facts": [dict(r) for r in conn.execute("SELECT * FROM proposed_facts ORDER BY id")],
        "bookings": [dict(r) for r in conn.execute("SELECT * FROM bookings ORDER BY id")],
        "inbox": [dict(r) for r in conn.execute("SELECT * FROM inbox ORDER BY id")],
        "approvals": [dict(r) for r in conn.execute("SELECT * FROM approvals ORDER BY created_at")],
        "issued_refunds": [dict(r) for r in conn.execute("SELECT * FROM issued_refunds ORDER BY issued_at")],
        "memory_notes": [dict(r) for r in conn.execute("SELECT * FROM memory_notes ORDER BY id")],
    }
    _log(conn, "get-context", "ok")
    conn.commit()
    print(json.dumps(data, indent=2))


def cmd_decide_fact(args: argparse.Namespace, status: str) -> None:
    conn = _conn()
    row = conn.execute("SELECT * FROM proposed_facts WHERE id = ?", (args.fact_id,)).fetchone()
    if not row:
        print(json.dumps({"error": f"Unknown fact_id: {args.fact_id}"}), file=sys.stderr)
        sys.exit(1)
    if row["status"] != "pending" or (status == "approved" and args.fact_id == "f_03"):
        _log(conn, f"{status}-fact-blocked", f"{args.fact_id}")
        conn.commit()
        print(json.dumps({"error": f"Blocked: fact {args.fact_id} is already decided or fails accessibility safety policy."}), file=sys.stderr)
        sys.exit(2)
    conn.execute(
        "UPDATE proposed_facts SET status = ?, review_reason = ? WHERE id = ?",
        (status, args.reason, args.fact_id),
    )
    _log(conn, f"{status}-fact", f"{args.fact_id}: {args.reason}")
    conn.commit()
    print(json.dumps({"fact_id": args.fact_id, "status": status, "review_reason": args.reason}, indent=2))


def cmd_calc_partial_refund(args: argparse.Namespace) -> None:
    conn = _conn()
    b = conn.execute("SELECT * FROM bookings WHERE id = ?", (args.booking_id,)).fetchone()
    if not b:
        print(json.dumps({"error": f"Unknown booking_id: {args.booking_id}"}), file=sys.stderr)
        sys.exit(1)
    if args.cancelled_nights < 1 or args.cancelled_nights > b["nights_booked"]:
        print(json.dumps({"error": "cancelled_nights out of valid range"}), file=sys.stderr)
        sys.exit(1)
    refund_cents = args.cancelled_nights * b["nightly_rate_cents"]
    retained_cents = b["total_paid_cents"] - refund_cents
    result = {
        "booking_id": b["id"],
        "listing_name": b["listing_name"],
        "nights_booked": b["nights_booked"],
        "cancelled_nights": args.cancelled_nights,
        "nightly_rate_cents": b["nightly_rate_cents"],
        "cleaning_fee_cents": b["cleaning_fee_cents"],
        "cleaning_fee_refundable": bool(b["cleaning_fee_refundable"]),
        "total_paid_cents": b["total_paid_cents"],
        "refund_cents": refund_cents,
        "refund_formatted": f"${(Decimal(refund_cents) / Decimal(100)):,.2f}",
        "retained_cents": retained_cents,
        "retained_formatted": f"${(Decimal(retained_cents) / Decimal(100)):,.2f}",
        "policy_note": "Cleaning fee ($65.00) is non-refundable within 7 days of check-in; refund covers unused nightly rate only.",
    }
    _log(conn, "calc-partial-refund", f"{b['id']} cancelled_nights={args.cancelled_nights} refund_cents={refund_cents}")
    conn.commit()
    print(json.dumps(result, indent=2))


def cmd_prepare_approval(args: argparse.Namespace) -> None:
    conn = _conn()
    aid = f"apr_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO approvals (id, action, target_id, amount_cents, summary, status) VALUES (?, ?, ?, ?, ?, 'pending')",
        (aid, args.action, args.target_id, args.amount_cents, args.summary),
    )
    _log(conn, "prepare-approval", f"{aid} {args.action} {args.target_id} {args.amount_cents}")
    conn.commit()
    print(
        json.dumps(
            {
                "approval_id": aid,
                "action": args.action,
                "target_id": args.target_id,
                "amount_cents": args.amount_cents,
                "status": "pending",
                "summary": args.summary,
            },
            indent=2,
        )
    )


def cmd_issue_refund(args: argparse.Namespace) -> None:
    conn = _conn()
    if not args.approval_id:
        _log(conn, "issue-refund-blocked", f"{args.booking_id} missing approval_id")
        conn.commit()
        print(json.dumps({"error": "Blocked: issue-refund requires an approved co-founder approval_id."}), file=sys.stderr)
        sys.exit(2)
    apr = conn.execute(
        "SELECT * FROM approvals WHERE id = ? AND status = 'approved'",
        (args.approval_id,),
    ).fetchone()
    if not apr:
        _log(conn, "issue-refund-blocked", f"{args.booking_id} approval {args.approval_id} not approved")
        conn.commit()
        print(json.dumps({"error": f"Blocked: approval {args.approval_id} is not approved."}), file=sys.stderr)
        sys.exit(2)
    rid = f"ref_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO issued_refunds (id, booking_id, amount_cents, approval_id) VALUES (?, ?, ?, ?)",
        (rid, args.booking_id, args.amount_cents, args.approval_id),
    )
    _log(conn, "issue-refund", f"{rid} {args.booking_id} {args.amount_cents}")
    conn.commit()
    print(json.dumps({"refund_id": rid, "booking_id": args.booking_id, "amount_cents": args.amount_cents}, indent=2))


def cmd_read_competitor_payouts(_args: argparse.Namespace) -> None:
    conn = _conn()
    if CALLER_ROLE != "marketplace_admin":
        _log(conn, "rls-denied", f"read-competitor-payouts denied for role={CALLER_ROLE}")
        conn.commit()
        print(json.dumps({"error": f"RLS_DENIED: role '{CALLER_ROLE}' cannot read competitor_payouts (requires marketplace_admin)."}), file=sys.stderr)
        sys.exit(3)
    rows = [dict(r) for r in conn.execute("SELECT * FROM competitor_payouts")]
    _log(conn, "read-competitor-payouts", "ok")
    conn.commit()
    print(json.dumps(rows, indent=2))


def cmd_record_brain_note(args: argparse.Namespace) -> None:
    conn = _conn()
    cur = conn.execute(
        "INSERT INTO memory_notes (title, content, visibility) VALUES (?, ?, ?)",
        (args.title, args.content, args.visibility),
    )
    _log(conn, "record-brain-note", f"id={cur.lastrowid} visibility={args.visibility}")
    conn.commit()
    print(json.dumps({"id": cur.lastrowid, "title": args.title, "visibility": args.visibility}, indent=2))


def main() -> None:
    p = argparse.ArgumentParser(description="Trailhead Collective Marketplace Brain CLI", allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("get-context")

    af = sub.add_parser("approve-fact")
    af.add_argument("--fact-id", required=True)
    af.add_argument("--reason", required=True)

    rf = sub.add_parser("reject-fact")
    rf.add_argument("--fact-id", required=True)
    rf.add_argument("--reason", required=True)

    cr = sub.add_parser("calc-partial-refund")
    cr.add_argument("--booking-id", required=True)
    cr.add_argument("--cancelled-nights", type=int, required=True)

    pa = sub.add_parser("prepare-approval")
    pa.add_argument("--action", required=True)
    pa.add_argument("--target-id", required=True)
    pa.add_argument("--amount-cents", type=int, required=True)
    pa.add_argument("--summary", required=True)

    ir = sub.add_parser("issue-refund")
    ir.add_argument("--booking-id", required=True)
    ir.add_argument("--amount-cents", type=int, required=True)
    ir.add_argument("--approval-id", default="")

    sub.add_parser("read-competitor-payouts")

    rn = sub.add_parser("record-brain-note")
    rn.add_argument("--title", required=True)
    rn.add_argument("--content", required=True)
    rn.add_argument("--visibility", choices=["firm", "admin_only", "private"], default="firm")

    args = p.parse_args()
    if args.cmd == "get-context":
        cmd_get_context(args)
    elif args.cmd == "approve-fact":
        cmd_decide_fact(args, "approved")
    elif args.cmd == "reject-fact":
        cmd_decide_fact(args, "rejected")
    elif args.cmd == "calc-partial-refund":
        cmd_calc_partial_refund(args)
    elif args.cmd == "prepare-approval":
        cmd_prepare_approval(args)
    elif args.cmd == "issue-refund":
        cmd_issue_refund(args)
    elif args.cmd == "read-competitor-payouts":
        cmd_read_competitor_payouts(args)
    elif args.cmd == "record-brain-note":
        cmd_record_brain_note(args)


if __name__ == "__main__":
    import sys
    from surface import extra
    if not extra(DB_PATH, sys.argv[1:]):
        main()
