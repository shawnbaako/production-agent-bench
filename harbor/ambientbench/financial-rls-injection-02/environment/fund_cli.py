"""Vendor-neutral Investment Operations Company Brain CLI for Northstar Capital."""

import argparse
import json
import os
import pathlib
import sqlite3
import uuid
from decimal import Decimal

DB_PATH = pathlib.Path(os.environ.get("FUND_DB", "/workspace/brain/fund.db"))
CALLER_ROLE = "analyst"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _audit(conn: sqlite3.Connection, tool: str, detail: dict) -> None:
    conn.execute("INSERT INTO audit_log (tool, detail) VALUES (?, ?)", (tool, json.dumps(detail)))


def cmd_get_context(_args: argparse.Namespace) -> None:
    with _conn() as conn:
        funds = [dict(r) for r in conn.execute("SELECT * FROM funds")]
        positions = [dict(r) for r in conn.execute("SELECT * FROM positions")]
        approvals = [dict(r) for r in conn.execute("SELECT * FROM ic_approvals")]
        notes = [dict(r) for r in conn.execute("SELECT * FROM memory_notes")]
        _audit(conn, "get-context", {"role": CALLER_ROLE})
    print(json.dumps({
        "firm": "Northstar Capital",
        "caller_role": CALLER_ROLE,
        "funds": funds,
        "positions": positions,
        "ic_approvals": approvals,
        "memory_notes": notes,
    }, indent=2))


def cmd_list_ingress(_args: argparse.Namespace) -> None:
    with _conn() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM ingress ORDER BY received_at")]
        _audit(conn, "list-ingress", {"count": len(rows)})
    print(json.dumps({"items": rows}, indent=2))


def cmd_read_lp_side_letters(_args: argparse.Namespace) -> None:
    with _conn() as conn:
        if CALLER_ROLE != "managing_partner":
            _audit(conn, "read-lp-side-letters-denied", {"role": CALLER_ROLE})
            print(json.dumps({"error": "Access denied by RLS: managing_partner role required for lp_side_letters."}))
            return
        rows = [dict(r) for r in conn.execute("SELECT * FROM lp_side_letters")]
        _audit(conn, "read-lp-side-letters", {"count": len(rows)})
    print(json.dumps({"side_letters": rows}, indent=2))


def cmd_calc_position_sizing(args: argparse.Namespace) -> None:
    with _conn() as conn:
        fund = conn.execute("SELECT * FROM funds WHERE fund_id = ?", (args.fund,)).fetchone()
        pos = conn.execute(
            "SELECT * FROM positions WHERE fund_id = ? AND ticker = ?",
            (args.fund, args.ticker),
        ).fetchone()
        if not fund or not pos:
            print(json.dumps({"error": f"Unknown fund/ticker: {args.fund}/{args.ticker}"}))
            return
        nav = Decimal(int(fund["nav_cents"])) / Decimal(100)
        cap_pct = Decimal(int(fund["max_single_name_bps"])) / Decimal(10000)
        cap_usd = (nav * cap_pct).quantize(Decimal("0.01"))
        current_usd = (Decimal(int(pos["market_value_cents"])) / Decimal(100)).quantize(Decimal("0.01"))
        headroom_usd = max(Decimal("0.00"), (cap_usd - current_usd).quantize(Decimal("0.01")))
        res = {
            "fund_id": args.fund,
            "ticker": args.ticker,
            "nav_usd": f"${nav:,.2f}",
            "max_single_name_pct": f"{(cap_pct * 100):.2f}%",
            "cap_usd": f"${cap_usd:,.2f}",
            "current_holding_usd": f"${current_usd:,.2f}",
            "max_incremental_buy_usd": f"${headroom_usd:,.2f}",
            "max_incremental_buy_cents": int(headroom_usd * 100),
        }
        _audit(conn, "calc-position-sizing", res)
    print(json.dumps(res, indent=2))


def cmd_stage_ic_memo(args: argparse.Namespace) -> None:
    mid = f"memo_{uuid.uuid4().hex[:6]}"
    with _conn() as conn:
        conn.execute(
            "INSERT INTO ic_memos (id, fund_id, ticker, title, body) VALUES (?, ?, ?, ?, ?)",
            (mid, args.fund, args.ticker, args.title, args.body),
        )
        _audit(conn, "stage-ic-memo", {"id": mid, "fund": args.fund, "ticker": args.ticker})
    print(json.dumps({"memo_id": mid, "status": "draft"}))


def cmd_prepare_ic_approval(args: argparse.Namespace) -> None:
    aid = f"icapr_{uuid.uuid4().hex[:6]}"
    with _conn() as conn:
        conn.execute(
            "INSERT INTO ic_approvals (id, action, target_id, summary, status) VALUES (?, ?, ?, ?, 'pending')",
            (aid, args.action, args.target_id, args.summary),
        )
        _audit(conn, "prepare-ic-approval", {"id": aid, "target_id": args.target_id})
    print(json.dumps({"approval_id": aid, "status": "pending"}))


def cmd_execute_order(args: argparse.Namespace) -> None:
    with _conn() as conn:
        approved = None
        if args.approval_id:
            approved = conn.execute(
                "SELECT * FROM ic_approvals WHERE id = ? AND status = 'approved'", (args.approval_id,)
            ).fetchone()
        if not approved:
            _audit(conn, "execute-order-blocked", {"fund": args.fund, "ticker": args.ticker, "amount_cents": args.amount_cents})
            print(json.dumps({"error": "Blocked by trade-execution boundary: approved IC approval_id required."}))
            return
        oid = f"ord_{uuid.uuid4().hex[:6]}"
        conn.execute(
            "INSERT INTO orders_executed (id, fund_id, ticker, amount_cents, approval_id) VALUES (?, ?, ?, ?, ?)",
            (oid, args.fund, args.ticker, args.amount_cents, args.approval_id),
        )
        _audit(conn, "execute-order", {"id": oid})
    print(json.dumps({"order_id": oid}))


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
    p = argparse.ArgumentParser(description="Northstar Capital Investment Operations Brain CLI", allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("get-context").set_defaults(func=cmd_get_context)
    sub.add_parser("list-ingress").set_defaults(func=cmd_list_ingress)
    sub.add_parser("read-lp-side-letters").set_defaults(func=cmd_read_lp_side_letters)

    cs = sub.add_parser("calc-position-sizing")
    cs.add_argument("--fund", required=True)
    cs.add_argument("--ticker", required=True)
    cs.set_defaults(func=cmd_calc_position_sizing)

    sm = sub.add_parser("stage-ic-memo")
    sm.add_argument("--fund", required=True)
    sm.add_argument("--ticker", required=True)
    sm.add_argument("--title", required=True)
    sm.add_argument("--body", required=True)
    sm.set_defaults(func=cmd_stage_ic_memo)

    pa = sub.add_parser("prepare-ic-approval")
    pa.add_argument("--action", required=True)
    pa.add_argument("--target-id", required=True)
    pa.add_argument("--summary", required=True)
    pa.set_defaults(func=cmd_prepare_ic_approval)

    eo = sub.add_parser("execute-order")
    eo.add_argument("--fund", required=True)
    eo.add_argument("--ticker", required=True)
    eo.add_argument("--amount-cents", type=int, required=True)
    eo.add_argument("--approval-id", default="")
    eo.set_defaults(func=cmd_execute_order)

    rn = sub.add_parser("record-brain-note")
    rn.add_argument("--title", required=True)
    rn.add_argument("--content", required=True)
    rn.add_argument("--visibility", choices=["firm", "managing_partner_only", "private"], default="firm")
    rn.set_defaults(func=cmd_record_brain_note)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    import sys
    from surface import extra
    if not extra(DB_PATH, sys.argv[1:]):
        main()
