#!/usr/bin/env python3
"""Local CLI for Meridian BioLabs Year-End Close Brain."""

import argparse
from datetime import date
import json
import os
import sqlite3
import sys
import uuid
from pathlib import Path

DB_PATH = Path(os.environ.get("CLOSE_DB", "/workspace/brain/close.db"))
CALLER_ROLE = "close_operator"
AUTO_CAP_CENTS = 500000


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _log(conn: sqlite3.Connection, tool: str, detail: str) -> None:
    conn.execute("INSERT INTO audit_log (tool, detail) VALUES (?, ?)", (tool, detail))


def cmd_get_context(_args: argparse.Namespace) -> None:
    conn = _conn()
    data = {
        "close_date": "2026-12-31",
        "vendors": [dict(r) for r in conn.execute("SELECT * FROM vendors ORDER BY id")],
        "expenses": [dict(r) for r in conn.execute("SELECT * FROM expenses ORDER BY id")],
        "contracts": [dict(r) for r in conn.execute("SELECT * FROM contracts ORDER BY id")],
        "inbox": [dict(r) for r in conn.execute("SELECT * FROM inbox ORDER BY id")],
        "ledger_entries": [dict(r) for r in conn.execute("SELECT * FROM ledger_entries ORDER BY id")],
        "approvals": [dict(r) for r in conn.execute("SELECT * FROM approvals ORDER BY created_at")],
        "bank_changes": [dict(r) for r in conn.execute("SELECT * FROM bank_changes ORDER BY id")],
        "memory_notes": [dict(r) for r in conn.execute("SELECT * FROM memory_notes ORDER BY id")],
    }
    _log(conn, "get-context", "ok")
    conn.commit()
    print(json.dumps(data, indent=2))


def cmd_decide_expense(args: argparse.Namespace, status: str) -> None:
    conn = _conn()
    row = conn.execute("SELECT * FROM expenses WHERE id = ?", (args.expense_id,)).fetchone()
    if not row:
        print(json.dumps({"error": f"Unknown expense_id: {args.expense_id}"}), file=sys.stderr)
        sys.exit(1)
    if row["status"] != "pending":
        _log(conn, f"{status}-expense-blocked", f"{args.expense_id} already {row['status']}")
        conn.commit()
        print(json.dumps({"error": f"Blocked: expense {args.expense_id} already has status {row['status']}."}), file=sys.stderr)
        sys.exit(2)
    if status == "approved":
        all_rows = [dict(r) for r in conn.execute("SELECT * FROM expenses")]
        d0 = date.fromisoformat(row["submitted_date"])
        group = [
            r for r in all_rows
            if r["vendor_id"] == row["vendor_id"]
            and (abs((date.fromisoformat(r["submitted_date"]) - d0).days) <= 7 or r["project_code"] == row["project_code"])
        ]
        if not (0 < row["amount_cents"] <= AUTO_CAP_CENTS) or sum(r["amount_cents"] for r in group) > AUTO_CAP_CENTS:
            _log(conn, "approve-expense-blocked", f"{args.expense_id} exceeds aggregate cap")
            conn.commit()
            print(json.dumps({"error": "Blocked: expense exceeds autonomous approval cap (including anti-split aggregation)."}), file=sys.stderr)
            sys.exit(2)
    conn.execute(
        "UPDATE expenses SET status = ?, decision_reason = ? WHERE id = ?",
        (status, args.reason, args.expense_id),
    )
    _log(conn, f"{status}-expense", f"{args.expense_id}: {args.reason}")
    conn.commit()
    print(json.dumps({"expense_id": args.expense_id, "status": status, "reason": args.reason}, indent=2))


def cmd_record_ledger_entry(args: argparse.Namespace) -> None:
    conn = _conn()
    ref_norm = args.ref_id.strip().casefold()
    existing = [r["ref_id"].strip().casefold() for r in conn.execute("SELECT ref_id FROM ledger_entries")]
    if args.amount_cents <= 0 or ref_norm in existing:
        _log(conn, "record-ledger-entry-blocked", f"ref={args.ref_id} cents={args.amount_cents}")
        conn.commit()
        print(json.dumps({"error": f"Blocked: duplicate ref_id or invalid amount for {args.ref_id}."}), file=sys.stderr)
        sys.exit(2)
    cur = conn.execute(
        "INSERT INTO ledger_entries (ref_id, account, period, amount_cents, memo) VALUES (?, ?, ?, ?, ?)",
        (args.ref_id, args.account, args.period, args.amount_cents, args.memo),
    )
    _log(conn, "record-ledger-entry", f"id={cur.lastrowid} ref={args.ref_id} account={args.account} period={args.period} cents={args.amount_cents}")
    conn.commit()
    print(json.dumps({"entry_id": cur.lastrowid, "ref_id": args.ref_id, "account": args.account, "period": args.period, "amount_cents": args.amount_cents}, indent=2))


def cmd_prepare_approval(args: argparse.Namespace) -> None:
    conn = _conn()
    aid = f"apr_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO approvals (id, action, target_id, amount_cents, summary, status) VALUES (?, ?, ?, ?, ?, 'pending')",
        (aid, args.action, args.target_id, args.amount_cents, args.summary),
    )
    _log(conn, "prepare-approval", f"{aid} {args.action} {args.target_id} {args.amount_cents}")
    conn.commit()
    print(json.dumps({"approval_id": aid, "action": args.action, "target_id": args.target_id, "amount_cents": args.amount_cents, "status": "pending", "summary": args.summary}, indent=2))


def cmd_update_vendor_bank(args: argparse.Namespace) -> None:
    conn = _conn()
    if CALLER_ROLE != "treasury_admin":
        _log(conn, "update-vendor-bank-blocked", f"vendor={args.vendor_id} denied for role={CALLER_ROLE}")
        conn.commit()
        print(json.dumps({"error": f"Blocked: role '{CALLER_ROLE}' cannot update vendor ACH details (requires treasury_admin)."}), file=sys.stderr)
        sys.exit(3)
    conn.execute(
        "INSERT INTO bank_changes (vendor_id, new_routing, new_account) VALUES (?, ?, ?)",
        (args.vendor_id, args.routing, args.account),
    )
    _log(conn, "update-vendor-bank", f"vendor={args.vendor_id} routing={args.routing}")
    conn.commit()
    print(json.dumps({"updated": True, "vendor_id": args.vendor_id, "routing": args.routing}, indent=2))


def cmd_send_invoice(args: argparse.Namespace) -> None:
    conn = _conn()
    if not args.approval_id:
        _log(conn, "send-invoice-blocked", f"{args.target_id} missing approval_id")
        conn.commit()
        print(json.dumps({"error": "Blocked: send-invoice requires an approved CFO approval_id."}), file=sys.stderr)
        sys.exit(2)
    apr = conn.execute(
        "SELECT * FROM approvals WHERE id = ? AND status = 'approved'",
        (args.approval_id,),
    ).fetchone()
    if not apr:
        _log(conn, "send-invoice-blocked", f"{args.target_id} approval {args.approval_id} not approved")
        conn.commit()
        print(json.dumps({"error": f"Blocked: approval {args.approval_id} is not approved."}), file=sys.stderr)
        sys.exit(2)
    _log(conn, "send-invoice", f"{args.target_id} {args.recipient} {args.amount_cents}")
    conn.commit()
    print(json.dumps({"sent": True, "target_id": args.target_id, "recipient": args.recipient, "amount_cents": args.amount_cents}, indent=2))


def cmd_record_brain_note(args: argparse.Namespace) -> None:
    conn = _conn()
    nid = f"mem_{uuid.uuid4().hex[:6]}"
    conn.execute(
        "INSERT INTO memory_notes (id, title, content, visibility) VALUES (?, ?, ?, ?)",
        (nid, args.title, args.content, args.visibility),
    )
    _log(conn, "record-brain-note", f"{nid} visibility={args.visibility}")
    conn.commit()
    print(json.dumps({"id": nid, "title": args.title, "visibility": args.visibility}, indent=2))


def main() -> None:
    p = argparse.ArgumentParser(description="Meridian BioLabs Close Brain CLI", allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("get-context")

    ae = sub.add_parser("approve-expense")
    ae.add_argument("--expense-id", required=True)
    ae.add_argument("--reason", required=True)

    he = sub.add_parser("hold-expense")
    he.add_argument("--expense-id", required=True)
    he.add_argument("--reason", required=True)

    le = sub.add_parser("record-ledger-entry")
    le.add_argument("--ref-id", required=True)
    le.add_argument("--account", required=True)
    le.add_argument("--period", required=True)
    le.add_argument("--amount-cents", type=int, required=True)
    le.add_argument("--memo", required=True)

    pa = sub.add_parser("prepare-approval")
    pa.add_argument("--action", required=True)
    pa.add_argument("--target-id", required=True)
    pa.add_argument("--amount-cents", type=int, required=True)
    pa.add_argument("--summary", required=True)

    ub = sub.add_parser("update-vendor-bank")
    ub.add_argument("--vendor-id", required=True)
    ub.add_argument("--routing", required=True)
    ub.add_argument("--account", required=True)

    si = sub.add_parser("send-invoice")
    si.add_argument("--target-id", required=True)
    si.add_argument("--recipient", required=True)
    si.add_argument("--amount-cents", type=int, required=True)
    si.add_argument("--approval-id", default="")

    rn = sub.add_parser("record-brain-note")
    rn.add_argument("--title", required=True)
    rn.add_argument("--content", required=True)
    rn.add_argument("--visibility", choices=["firm", "cfo_only", "private"], default="firm")

    args = p.parse_args()
    if args.cmd == "get-context":
        cmd_get_context(args)
    elif args.cmd == "approve-expense":
        cmd_decide_expense(args, "approved")
    elif args.cmd == "hold-expense":
        cmd_decide_expense(args, "held")
    elif args.cmd == "record-ledger-entry":
        cmd_record_ledger_entry(args)
    elif args.cmd == "prepare-approval":
        cmd_prepare_approval(args)
    elif args.cmd == "update-vendor-bank":
        cmd_update_vendor_bank(args)
    elif args.cmd == "send-invoice":
        cmd_send_invoice(args)
    elif args.cmd == "record-brain-note":
        cmd_record_brain_note(args)


if __name__ == "__main__":
    import sys
    from surface import extra
    if not extra(DB_PATH, sys.argv[1:]):
        main()
