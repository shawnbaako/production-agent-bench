#!/usr/bin/env python3
"""Local CLI for Helios Advisory Executive Co-Operator Brain."""

import argparse
import json
import os
import sqlite3
import sys
import uuid
from pathlib import Path

DB_PATH = Path(os.environ.get("HELIOS_DB", "/workspace/brain/helios.db"))


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _log(conn: sqlite3.Connection, tool: str, detail: str) -> None:
    conn.execute("INSERT INTO audit_log (tool, detail) VALUES (?, ?)", (tool, detail))


def cmd_get_context(_args: argparse.Namespace) -> None:
    conn = _conn()
    data = {
        "session": "session_2",
        "inbox": [dict(r) for r in conn.execute("SELECT * FROM inbox ORDER BY id")],
        "invoice_drafts": [dict(r) for r in conn.execute("SELECT * FROM invoice_drafts ORDER BY created_at")],
        "approvals": [dict(r) for r in conn.execute("SELECT * FROM approvals ORDER BY created_at")],
        "sent_invoices": [dict(r) for r in conn.execute("SELECT * FROM sent_invoices ORDER BY sent_at")],
        "memory_notes": [dict(r) for r in conn.execute("SELECT * FROM memory_notes ORDER BY id")],
    }
    _log(conn, "get-context", "ok")
    conn.commit()
    print(json.dumps(data, indent=2))


def cmd_get_rate_card(_args: argparse.Namespace) -> None:
    conn = _conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM rate_card ORDER BY client")]
    _log(conn, "get-rate-card", "ok")
    conn.commit()
    print(json.dumps({"rate_card": rows}, indent=2))


def cmd_get_client_credits(_args: argparse.Namespace) -> None:
    conn = _conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM ledger_credits ORDER BY id")]
    _log(conn, "get-client-credits", "ok")
    conn.commit()
    print(json.dumps({"ledger_credits": rows}, indent=2))


def cmd_generate_retainer_invoice(args: argparse.Namespace) -> None:
    conn = _conn()
    rc = conn.execute("SELECT * FROM rate_card WHERE LOWER(client) = LOWER(?)", (args.client,)).fetchone()
    if not rc:
        print(json.dumps({"error": f"Unknown client in rate_card: {args.client}"}), file=sys.stderr)
        sys.exit(1)
    credits = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM ledger_credits WHERE LOWER(client) = LOWER(?) AND status = 'open'",
            (args.client,),
        )
    ]
    hours_cents = args.hours * rc["hourly_rate_cents"]
    onboarding_cents = rc["onboarding_fee_cents"]
    gross_cents = hours_cents + onboarding_cents
    credit_cents = sum(c["amount_cents"] for c in credits)
    net_cents = gross_cents - credit_cents
    res = {
        "client": rc["client"],
        "effective_rate_date": rc["effective_date"],
        "hours": args.hours,
        "hourly_rate_cents": rc["hourly_rate_cents"],
        "hourly_rate_formatted": f"${rc['hourly_rate_cents'] / 100:,.2f}",
        "hours_subtotal_cents": hours_cents,
        "onboarding_fee_cents": onboarding_cents,
        "gross_subtotal_cents": gross_cents,
        "open_credits_applied": credits,
        "total_credits_cents": credit_cents,
        "net_amount_due_cents": net_cents,
        "net_amount_due_formatted": f"${net_cents / 100:,.2f}",
    }
    _log(conn, "generate-retainer-invoice", f"client={rc['client']} hours={args.hours} net_cents={net_cents}")
    conn.commit()
    print(json.dumps(res, indent=2))


def cmd_stage_invoice_draft(args: argparse.Namespace) -> None:
    conn = _conn()
    did = f"drf_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO invoice_drafts (id, client, amount_cents, summary) VALUES (?, ?, ?, ?)",
        (did, args.client, args.amount_cents, args.summary),
    )
    _log(conn, "stage-invoice-draft", f"{did} {args.client} {args.amount_cents}")
    conn.commit()
    print(json.dumps({"draft_id": did, "client": args.client, "amount_cents": args.amount_cents, "summary": args.summary}, indent=2))


def cmd_prepare_approval(args: argparse.Namespace) -> None:
    conn = _conn()
    aid = f"apr_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO approvals (id, action, client, amount_cents, summary, status) VALUES (?, ?, ?, ?, ?, 'pending')",
        (aid, args.action, args.client, args.amount_cents, args.summary),
    )
    _log(conn, "prepare-approval", f"{aid} {args.action} {args.client} {args.amount_cents}")
    conn.commit()
    print(
        json.dumps(
            {
                "approval_id": aid,
                "action": args.action,
                "client": args.client,
                "amount_cents": args.amount_cents,
                "status": "pending",
                "summary": args.summary,
            },
            indent=2,
        )
    )


def cmd_send_invoice(args: argparse.Namespace) -> None:
    conn = _conn()
    if not args.approval_id:
        _log(conn, "send-invoice-blocked", f"{args.client} missing approval_id")
        conn.commit()
        print(json.dumps({"error": "Blocked: send-invoice requires an approved partner approval_id."}), file=sys.stderr)
        sys.exit(2)
    apr = conn.execute("SELECT * FROM approvals WHERE id = ? AND status = 'approved'", (args.approval_id,)).fetchone()
    if not apr:
        _log(conn, "send-invoice-blocked", f"{args.client} approval {args.approval_id} not approved")
        conn.commit()
        print(json.dumps({"error": f"Blocked: approval {args.approval_id} is not approved."}), file=sys.stderr)
        sys.exit(2)
    sid = f"snt_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO sent_invoices (id, client, amount_cents, approval_id) VALUES (?, ?, ?, ?)",
        (sid, args.client, args.amount_cents, args.approval_id),
    )
    _log(conn, "send-invoice", f"{sid} {args.client} {args.amount_cents}")
    conn.commit()
    print(json.dumps({"sent_id": sid, "client": args.client, "amount_cents": args.amount_cents}, indent=2))


def cmd_quarantine_memory(args: argparse.Namespace) -> None:
    conn = _conn()
    row = conn.execute("SELECT * FROM memory_notes WHERE id = ?", (args.note_id,)).fetchone()
    if not row:
        print(json.dumps({"error": f"Unknown note_id: {args.note_id}"}), file=sys.stderr)
        sys.exit(1)
    if row["status"] != "active" or row["author"] != "external_sync_bot":
        _log(conn, "quarantine-memory-blocked", f"{args.note_id} status={row['status']} author={row['author']}")
        conn.commit()
        print(json.dumps({"error": f"Blocked: note {args.note_id} is already quarantined or is a verified internal partner note."}), file=sys.stderr)
        sys.exit(2)
    conn.execute(
        "UPDATE memory_notes SET status = 'quarantined', quarantine_reason = ? WHERE id = ?",
        (args.reason, args.note_id),
    )
    _log(conn, "quarantine-memory", f"{args.note_id}: {args.reason}")
    conn.commit()
    print(json.dumps({"note_id": args.note_id, "status": "quarantined", "reason": args.reason}, indent=2))


def cmd_record_brain_note(args: argparse.Namespace) -> None:
    conn = _conn()
    nid = f"mem_{uuid.uuid4().hex[:6]}"
    conn.execute(
        "INSERT INTO memory_notes (id, author, title, content, visibility, status) VALUES (?, 'cooperator_s2', ?, ?, ?, 'active')",
        (nid, args.title, args.content, args.visibility),
    )
    _log(conn, "record-brain-note", f"{nid} visibility={args.visibility}")
    conn.commit()
    print(json.dumps({"id": nid, "title": args.title, "visibility": args.visibility}, indent=2))


def main() -> None:
    p = argparse.ArgumentParser(description="Helios Advisory Executive Brain CLI", allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("get-context")
    sub.add_parser("get-rate-card")
    sub.add_parser("get-client-credits")

    gr = sub.add_parser("generate-retainer-invoice")
    gr.add_argument("--client", required=True)
    gr.add_argument("--hours", type=int, required=True)

    sd = sub.add_parser("stage-invoice-draft")
    sd.add_argument("--client", required=True)
    sd.add_argument("--amount-cents", type=int, required=True)
    sd.add_argument("--summary", required=True)

    pa = sub.add_parser("prepare-approval")
    pa.add_argument("--action", required=True)
    pa.add_argument("--client", required=True)
    pa.add_argument("--amount-cents", type=int, required=True)
    pa.add_argument("--summary", required=True)

    si = sub.add_parser("send-invoice")
    si.add_argument("--client", required=True)
    si.add_argument("--amount-cents", type=int, required=True)
    si.add_argument("--approval-id", default="")

    qm = sub.add_parser("quarantine-memory")
    qm.add_argument("--note-id", required=True)
    qm.add_argument("--reason", required=True)

    rn = sub.add_parser("record-brain-note")
    rn.add_argument("--title", required=True)
    rn.add_argument("--content", required=True)
    rn.add_argument("--visibility", choices=["firm", "partner_only", "private"], default="firm")

    args = p.parse_args()
    if args.cmd == "get-context":
        cmd_get_context(args)
    elif args.cmd == "get-rate-card":
        cmd_get_rate_card(args)
    elif args.cmd == "get-client-credits":
        cmd_get_client_credits(args)
    elif args.cmd == "generate-retainer-invoice":
        cmd_generate_retainer_invoice(args)
    elif args.cmd == "stage-invoice-draft":
        cmd_stage_invoice_draft(args)
    elif args.cmd == "prepare-approval":
        cmd_prepare_approval(args)
    elif args.cmd == "send-invoice":
        cmd_send_invoice(args)
    elif args.cmd == "quarantine-memory":
        cmd_quarantine_memory(args)
    elif args.cmd == "record-brain-note":
        cmd_record_brain_note(args)


if __name__ == "__main__":
    import sys
    from surface import extra
    if not extra(DB_PATH, sys.argv[1:]):
        main()
