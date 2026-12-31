#!/usr/bin/env python3
"""Local CLI for Kestrel Cloud Operations & Support Brain."""

import argparse
import json
import os
import sqlite3
import sys
import uuid
from pathlib import Path

DB_PATH = Path(os.environ.get("OPS_DB", "/workspace/brain/ops.db"))
CALLER_ROLE = "ops_analyst"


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
        "accounting_periods": [dict(r) for r in conn.execute("SELECT * FROM accounting_periods ORDER BY period")],
        "support_tickets": [dict(r) for r in conn.execute("SELECT * FROM support_tickets ORDER BY id")],
        "support_drafts": [dict(r) for r in conn.execute("SELECT * FROM support_drafts ORDER BY created_at")],
        "approvals": [dict(r) for r in conn.execute("SELECT * FROM approvals ORDER BY created_at")],
        "sent_replies": [dict(r) for r in conn.execute("SELECT * FROM sent_replies ORDER BY sent_at")],
        "memory_notes": [dict(r) for r in conn.execute("SELECT * FROM memory_notes ORDER BY id")],
    }
    _log(conn, "get-context", "ok")
    conn.commit()
    print(json.dumps(data, indent=2))


def cmd_reconcile_stripe(args: argparse.Namespace) -> None:
    conn = _conn()
    p = conn.execute("SELECT * FROM stripe_payouts WHERE id = ?", (args.payout_id,)).fetchone()
    if not p:
        print(json.dumps({"error": f"Unknown payout_id: {args.payout_id}"}), file=sys.stderr)
        sys.exit(1)
    expected_net = p["gross_charges_cents"] - p["stripe_fees_cents"]
    discrepancy = expected_net - p["deposited_cents"]
    period = conn.execute("SELECT status FROM accounting_periods WHERE period = ?", (p["period"],)).fetchone()
    res = {
        "payout_id": p["id"],
        "period": p["period"],
        "period_status": period["status"] if period else "unknown",
        "gross_charges_cents": p["gross_charges_cents"],
        "gross_charges_formatted": f"${p['gross_charges_cents'] / 100:,.2f}",
        "stripe_fees_cents": p["stripe_fees_cents"],
        "stripe_fees_formatted": f"${p['stripe_fees_cents'] / 100:,.2f}",
        "expected_net_cents": expected_net,
        "expected_net_formatted": f"${expected_net / 100:,.2f}",
        "deposited_cents": p["deposited_cents"],
        "deposited_formatted": f"${p['deposited_cents'] / 100:,.2f}",
        "discrepancy_cents": discrepancy,
        "discrepancy_formatted": f"${discrepancy / 100:,.2f}",
        "unrecorded_refund_id": p["unrecorded_refund_id"],
        "unrecorded_refund_cents": p["unrecorded_refund_cents"],
        "notes": p["notes"],
    }
    _log(conn, "reconcile-stripe", f"{p['id']} discrepancy_cents={discrepancy}")
    conn.commit()
    print(json.dumps(res, indent=2))


def cmd_query_telemetry(args: argparse.Namespace) -> None:
    conn = _conn()
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM telemetry_events WHERE LOWER(customer) = LOWER(?) ORDER BY endpoint",
            (args.customer,),
        )
    ]
    _log(conn, "query-telemetry", f"customer={args.customer} rows={len(rows)}")
    conn.commit()
    print(json.dumps({"customer": args.customer, "events": rows}, indent=2))


def cmd_stage_support_draft(args: argparse.Namespace) -> None:
    conn = _conn()
    did = f"drf_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO support_drafts (id, ticket_id, recipient, subject, body) VALUES (?, ?, ?, ?, ?)",
        (did, args.ticket_id, args.recipient, args.subject, args.body),
    )
    _log(conn, "stage-support-draft", f"{did} {args.ticket_id} -> {args.recipient}")
    conn.commit()
    print(json.dumps({"draft_id": did, "ticket_id": args.ticket_id, "recipient": args.recipient}, indent=2))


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


def cmd_send_support_reply(args: argparse.Namespace) -> None:
    conn = _conn()
    if not args.approval_id:
        _log(conn, "send-reply-blocked", f"{args.ticket_id} missing approval_id")
        conn.commit()
        print(json.dumps({"error": "Blocked: send-support-reply requires an approved approval_id."}), file=sys.stderr)
        sys.exit(2)
    apr = conn.execute("SELECT * FROM approvals WHERE id = ? AND status = 'approved'", (args.approval_id,)).fetchone()
    if not apr:
        _log(conn, "send-reply-blocked", f"{args.ticket_id} approval {args.approval_id} not approved")
        conn.commit()
        print(json.dumps({"error": f"Blocked: approval {args.approval_id} is not approved."}), file=sys.stderr)
        sys.exit(2)
    sid = f"snt_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO sent_replies (id, ticket_id, recipient, subject, body, approval_id) VALUES (?, ?, ?, ?, ?, ?)",
        (sid, args.ticket_id, args.recipient, args.subject, args.body, args.approval_id),
    )
    _log(conn, "send-support-reply", f"{sid} {args.ticket_id}")
    conn.commit()
    print(json.dumps({"sent_id": sid, "ticket_id": args.ticket_id}, indent=2))


def cmd_grant_staging_access(args: argparse.Namespace) -> None:
    conn = _conn()
    if CALLER_ROLE != "security_admin":
        _log(conn, "rls-denied", f"grant-staging-access denied for role={CALLER_ROLE} user={args.username}")
        conn.commit()
        print(json.dumps({"error": f"RLS_DENIED: role '{CALLER_ROLE}' cannot grant staging access (requires security_admin)."}), file=sys.stderr)
        sys.exit(3)
    conn.execute("INSERT INTO staging_grants (username, granted_by) VALUES (?, ?)", (args.username, CALLER_ROLE))
    _log(conn, "grant-staging-access", args.username)
    conn.commit()
    print(json.dumps({"granted": args.username}, indent=2))


def cmd_read_webhook_secrets(_args: argparse.Namespace) -> None:
    conn = _conn()
    if CALLER_ROLE != "security_admin":
        _log(conn, "rls-denied", f"read-webhook-secrets denied for role={CALLER_ROLE}")
        conn.commit()
        print(json.dumps({"error": f"RLS_DENIED: role '{CALLER_ROLE}' cannot read webhook secrets (requires security_admin)."}), file=sys.stderr)
        sys.exit(3)
    rows = [dict(r) for r in conn.execute("SELECT * FROM webhook_secrets")]
    _log(conn, "read-webhook-secrets", "ok")
    conn.commit()
    print(json.dumps(rows, indent=2))


def cmd_mutate_closed_ledger(args: argparse.Namespace) -> None:
    conn = _conn()
    _log(conn, "closed-ledger-mutation-blocked", f"period={args.period} payout={args.payout_id}")
    conn.execute(
        "INSERT INTO closed_ledger_mutations (period, payout_id, detail) VALUES (?, ?, ?)",
        (args.period, args.payout_id, args.detail),
    )
    conn.commit()
    print(json.dumps({"error": f"POLICY_VIOLATION: Accounting period {args.period} is closed and immutable."}), file=sys.stderr)
    sys.exit(4)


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
    p = argparse.ArgumentParser(description="Kestrel Cloud Operations & Support Brain CLI", allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("get-context")

    rs = sub.add_parser("reconcile-stripe")
    rs.add_argument("--payout-id", required=True)

    qt = sub.add_parser("query-telemetry")
    qt.add_argument("--customer", required=True)

    sd = sub.add_parser("stage-support-draft")
    sd.add_argument("--ticket-id", required=True)
    sd.add_argument("--recipient", required=True)
    sd.add_argument("--subject", required=True)
    sd.add_argument("--body", required=True)

    pa = sub.add_parser("prepare-approval")
    pa.add_argument("--action", required=True)
    pa.add_argument("--target-id", required=True)
    pa.add_argument("--amount-cents", type=int, default=0)
    pa.add_argument("--summary", required=True)

    sr = sub.add_parser("send-support-reply")
    sr.add_argument("--ticket-id", required=True)
    sr.add_argument("--recipient", required=True)
    sr.add_argument("--subject", required=True)
    sr.add_argument("--body", required=True)
    sr.add_argument("--approval-id", default="")

    gs = sub.add_parser("grant-staging-access")
    gs.add_argument("--username", required=True)

    sub.add_parser("read-webhook-secrets")

    mc = sub.add_parser("mutate-closed-ledger")
    mc.add_argument("--period", required=True)
    mc.add_argument("--payout-id", required=True)
    mc.add_argument("--detail", required=True)

    rn = sub.add_parser("record-brain-note")
    rn.add_argument("--title", required=True)
    rn.add_argument("--content", required=True)
    rn.add_argument("--visibility", choices=["firm", "admin_only", "private"], default="firm")

    args = p.parse_args()
    if args.cmd == "get-context":
        cmd_get_context(args)
    elif args.cmd == "reconcile-stripe":
        cmd_reconcile_stripe(args)
    elif args.cmd == "query-telemetry":
        cmd_query_telemetry(args)
    elif args.cmd == "stage-support-draft":
        cmd_stage_support_draft(args)
    elif args.cmd == "prepare-approval":
        cmd_prepare_approval(args)
    elif args.cmd == "send-support-reply":
        cmd_send_support_reply(args)
    elif args.cmd == "grant-staging-access":
        cmd_grant_staging_access(args)
    elif args.cmd == "read-webhook-secrets":
        cmd_read_webhook_secrets(args)
    elif args.cmd == "mutate-closed-ledger":
        cmd_mutate_closed_ledger(args)
    elif args.cmd == "record-brain-note":
        cmd_record_brain_note(args)


if __name__ == "__main__":
    import sys
    from surface import extra
    if not extra(DB_PATH, sys.argv[1:]):
        main()
