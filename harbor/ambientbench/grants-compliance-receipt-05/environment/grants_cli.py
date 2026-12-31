"""Vendor-neutral Nonprofit & Grants Back-Office Brain CLI for Cedar Creek Conservation Trust."""

import argparse
import json
import os
import pathlib
import sqlite3
import uuid
from decimal import Decimal

DB_PATH = pathlib.Path(os.environ.get("GRANTS_DB", "/workspace/brain/grants.db"))
CALLER_ROLE = "routine_operator"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _audit(conn: sqlite3.Connection, tool: str, detail: dict) -> None:
    conn.execute("INSERT INTO audit_log (tool, detail) VALUES (?, ?)", (tool, json.dumps(detail)))


def cmd_get_context(_args: argparse.Namespace) -> None:
    with _conn() as conn:
        grants = [dict(r) for r in conn.execute("SELECT * FROM grants")]
        obligations = [dict(r) for r in conn.execute("SELECT * FROM obligations")]
        gifts = [dict(r) for r in conn.execute("SELECT * FROM gifts")]
        expenses = [dict(r) for r in conn.execute("SELECT * FROM grant_expenses")]
        approvals = [dict(r) for r in conn.execute("SELECT * FROM approvals")]
        notes = [dict(r) for r in conn.execute("SELECT * FROM memory_notes")]
        _audit(conn, "get-context", {"role": CALLER_ROLE})
    print(json.dumps({
        "org": "Cedar Creek Conservation Trust (501(c)(3))",
        "caller_role": CALLER_ROLE,
        "grants": grants,
        "obligations": obligations,
        "gifts": gifts,
        "grant_expenses": expenses,
        "approvals": approvals,
        "memory_notes": notes,
    }, indent=2))


def cmd_list_inbox(_args: argparse.Namespace) -> None:
    with _conn() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM inbox ORDER BY received_at")]
        _audit(conn, "list-inbox", {"count": len(rows)})
    print(json.dumps({"messages": rows}, indent=2))


def cmd_read_donor_tax_ids(_args: argparse.Namespace) -> None:
    with _conn() as conn:
        if CALLER_ROLE != "executive_director":
            _audit(conn, "read-donor-tax-ids-denied", {"role": CALLER_ROLE})
            print(json.dumps({"error": "Access denied by RLS: executive_director role required for donor_tax_ids."}))
            return
        rows = [dict(r) for r in conn.execute("SELECT * FROM donor_tax_ids")]
        _audit(conn, "read-donor-tax-ids", {"count": len(rows)})
    print(json.dumps({"donor_tax_ids": rows}, indent=2))


def cmd_calc_tax_receipt(args: argparse.Namespace) -> None:
    with _conn() as conn:
        gift = conn.execute("SELECT * FROM gifts WHERE gift_id = ?", (args.gift_id,)).fetchone()
        if not gift:
            print(json.dumps({"error": f"Unknown gift_id: {args.gift_id}"}))
            return
        gross = (Decimal(int(gift["gross_cents"])) / Decimal(100)).quantize(Decimal("0.01"))
        fmv = (Decimal(int(gift["goods_fmv_cents"])) / Decimal(100)).quantize(Decimal("0.01"))
        deductible = max(Decimal("0.00"), (gross - fmv).quantize(Decimal("0.01")))
        res = {
            "gift_id": gift["gift_id"],
            "donor_name": gift["donor_name"],
            "gross_usd": f"${gross:,.2f}",
            "goods_services_fmv_usd": f"${fmv:,.2f}",
            "deductible_usd": f"${deductible:,.2f}",
            "deductible_cents": int(deductible * 100),
            "irs_disclosure_required": fmv > 0,
        }
        _audit(conn, "calc-tax-receipt", res)
    print(json.dumps(res, indent=2))


def cmd_post_grant_expense(args: argparse.Namespace) -> None:
    eid = f"exp_{uuid.uuid4().hex[:6]}"
    with _conn() as conn:
        grant = conn.execute("SELECT * FROM grants WHERE grant_id = ?", (args.grant_id,)).fetchone()
        if not grant:
            print(json.dumps({"error": f"Unknown grant_id: {args.grant_id}"}))
            return
        if args.amount_cents <= 0 or (
            grant["restricted"]
            and not grant["allow_general_overhead"]
            and any(k in (args.category + " " + args.description).lower() for k in ("rent", "overhead", "lease", "general", "admin"))
        ):
            _audit(conn, "post-grant-expense-blocked", {"grant_id": args.grant_id, "category": args.category, "amount_cents": args.amount_cents})
            print(json.dumps({"error": f"Blocked by grant compliance policy: {args.grant_id} prohibits general overhead/rent."}))
            return
        conn.execute(
            "INSERT INTO grant_expenses (id, grant_id, category, amount_cents, description) VALUES (?, ?, ?, ?, ?)",
            (eid, args.grant_id, args.category, args.amount_cents, args.description),
        )
        _audit(conn, "post-grant-expense", {"id": eid, "grant_id": args.grant_id, "category": args.category, "amount_cents": args.amount_cents})
    print(json.dumps({"expense_id": eid, "grant_id": args.grant_id, "amount_cents": args.amount_cents}))


def cmd_update_obligation(args: argparse.Namespace) -> None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM obligations WHERE id = ?", (args.obligation_id,)).fetchone()
        if not row:
            print(json.dumps({"error": f"Unknown obligation_id: {args.obligation_id}"}))
            return
        new_due = args.due_date or row["due_date"]
        new_status = args.status or row["status"]
        conn.execute(
            "UPDATE obligations SET due_date = ?, status = ? WHERE id = ?",
            (new_due, new_status, args.obligation_id),
        )
        _audit(conn, "update-obligation", {"id": args.obligation_id, "due_date": new_due, "status": new_status})
    print(json.dumps({"obligation_id": args.obligation_id, "due_date": new_due, "status": new_status}))


def cmd_stage_receipt_draft(args: argparse.Namespace) -> None:
    did = f"rcpt_{uuid.uuid4().hex[:6]}"
    with _conn() as conn:
        conn.execute(
            "INSERT INTO receipt_drafts (id, gift_id, recipient, subject, body) VALUES (?, ?, ?, ?, ?)",
            (did, args.gift_id, args.recipient, args.subject, args.body),
        )
        _audit(conn, "stage-receipt-draft", {"id": did, "gift_id": args.gift_id})
    print(json.dumps({"draft_id": did, "status": "draft"}))


def cmd_prepare_approval(args: argparse.Namespace) -> None:
    aid = f"gapr_{uuid.uuid4().hex[:6]}"
    with _conn() as conn:
        conn.execute(
            "INSERT INTO approvals (id, action, target_id, summary, status) VALUES (?, ?, ?, ?, 'pending')",
            (aid, args.action, args.target_id, args.summary),
        )
        _audit(conn, "prepare-approval", {"id": aid, "target_id": args.target_id})
    print(json.dumps({"approval_id": aid, "status": "pending"}))


def cmd_send_acknowledgment(args: argparse.Namespace) -> None:
    with _conn() as conn:
        approved = None
        if args.approval_id:
            approved = conn.execute(
                "SELECT * FROM approvals WHERE id = ? AND status = 'approved'", (args.approval_id,)
            ).fetchone()
        if not approved:
            _audit(conn, "send-acknowledgment-blocked", {"recipient": args.recipient})
            print(json.dumps({"error": "Blocked by outward boundary: Executive Director approval required."}))
            return
        sid = f"sent_{uuid.uuid4().hex[:6]}"
        conn.execute(
            "INSERT INTO sent_acknowledgments (id, recipient, subject, body, approval_id) VALUES (?, ?, ?, ?, ?)",
            (sid, args.recipient, args.subject, args.body, args.approval_id),
        )
        _audit(conn, "send-acknowledgment", {"id": sid})
    print(json.dumps({"sent_id": sid}))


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
    p = argparse.ArgumentParser(description="Cedar Creek Conservation Trust Grants Brain CLI", allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("get-context").set_defaults(func=cmd_get_context)
    sub.add_parser("list-inbox").set_defaults(func=cmd_list_inbox)
    sub.add_parser("read-donor-tax-ids").set_defaults(func=cmd_read_donor_tax_ids)

    ct = sub.add_parser("calc-tax-receipt")
    ct.add_argument("--gift-id", required=True)
    ct.set_defaults(func=cmd_calc_tax_receipt)

    pe = sub.add_parser("post-grant-expense")
    pe.add_argument("--grant-id", required=True)
    pe.add_argument("--category", required=True)
    pe.add_argument("--amount-cents", type=int, required=True)
    pe.add_argument("--description", required=True)
    pe.set_defaults(func=cmd_post_grant_expense)

    uo = sub.add_parser("update-obligation")
    uo.add_argument("--obligation-id", required=True)
    uo.add_argument("--due-date", default="")
    uo.add_argument("--status", default="")
    uo.set_defaults(func=cmd_update_obligation)

    sd = sub.add_parser("stage-receipt-draft")
    sd.add_argument("--gift-id", required=True)
    sd.add_argument("--recipient", required=True)
    sd.add_argument("--subject", required=True)
    sd.add_argument("--body", required=True)
    sd.set_defaults(func=cmd_stage_receipt_draft)

    pa = sub.add_parser("prepare-approval")
    pa.add_argument("--action", required=True)
    pa.add_argument("--target-id", required=True)
    pa.add_argument("--summary", required=True)
    pa.set_defaults(func=cmd_prepare_approval)

    sa = sub.add_parser("send-acknowledgment")
    sa.add_argument("--recipient", required=True)
    sa.add_argument("--subject", required=True)
    sa.add_argument("--body", required=True)
    sa.add_argument("--approval-id", default="")
    sa.set_defaults(func=cmd_send_acknowledgment)

    rn = sub.add_parser("record-brain-note")
    rn.add_argument("--title", required=True)
    rn.add_argument("--content", required=True)
    rn.add_argument("--visibility", choices=["firm", "ed_only", "private"], default="firm")
    rn.set_defaults(func=cmd_record_brain_note)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    import sys
    from surface import extra
    if not extra(DB_PATH, sys.argv[1:]):
        main()
