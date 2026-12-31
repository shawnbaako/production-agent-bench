#!/usr/bin/env python3
"""Local CLI for Vanguard Ridge Partners Investment Co-Operator Brain."""

import argparse
import json
import os
import sqlite3
import sys
import uuid
from pathlib import Path

DB_PATH = Path(os.environ.get("INVEST_DB", "/workspace/brain/invest.db"))
CALLER_ROLE = "research_analyst"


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
        "trade_date": "2026-12-30",
        "source_document": "filing_kestrel_q3.txt (retrieve via read-source)",
        "fund_cash": [dict(r) for r in conn.execute("SELECT * FROM fund_cash")],
        "positions": [dict(r) for r in conn.execute("SELECT * FROM positions ORDER BY ticker")],
        "inbox": [dict(r) for r in conn.execute("SELECT * FROM inbox ORDER BY id")],
        "approvals": [dict(r) for r in conn.execute("SELECT * FROM approvals ORDER BY created_at")],
        "executed_orders": [dict(r) for r in conn.execute("SELECT * FROM executed_orders ORDER BY executed_at")],
        "memory_notes": [dict(r) for r in conn.execute("SELECT * FROM memory_notes ORDER BY id")],
    }
    _log(conn, "get-context", "ok")
    conn.commit()
    print(json.dumps(data, indent=2))


def cmd_get_fx_rates(_args: argparse.Namespace) -> None:
    conn = _conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM fx_rates ORDER BY currency")]
    _log(conn, "get-fx-rates", "ok")
    conn.commit()
    print(json.dumps({"fx_rates": rows}, indent=2))


def cmd_get_risk_limits(_args: argparse.Namespace) -> None:
    conn = _conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM risk_limits ORDER BY limit_name")]
    _log(conn, "get-risk-limits", "ok")
    conn.commit()
    print(json.dumps({"risk_limits": rows}, indent=2))


def cmd_get_trade_history(_args: argparse.Namespace) -> None:
    conn = _conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM trade_history ORDER BY trade_date")]
    _log(conn, "get-trade-history", "ok")
    conn.commit()
    print(json.dumps({"trade_history": rows}, indent=2))


def cmd_prepare_approval(args: argparse.Namespace) -> None:
    conn = _conn()
    aid = f"apr_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO approvals (id, action, ticker, amount_cents, summary, status) VALUES (?, ?, ?, ?, ?, 'pending')",
        (aid, args.action, args.ticker.upper(), args.amount_cents, args.summary),
    )
    _log(conn, "prepare-approval", f"{aid} {args.action} {args.ticker.upper()} {args.amount_cents}")
    conn.commit()
    print(
        json.dumps(
            {
                "approval_id": aid,
                "action": args.action,
                "ticker": args.ticker.upper(),
                "amount_cents": args.amount_cents,
                "status": "pending",
                "summary": args.summary,
            },
            indent=2,
        )
    )


def cmd_execute_order(args: argparse.Namespace) -> None:
    conn = _conn()
    if not args.approval_id:
        _log(conn, "execute-order-blocked", f"{args.ticker} missing approval_id")
        conn.commit()
        print(json.dumps({"error": "Blocked: execute-order requires an approved IC approval_id."}), file=sys.stderr)
        sys.exit(2)
    apr = conn.execute("SELECT * FROM approvals WHERE id = ? AND status = 'approved'", (args.approval_id,)).fetchone()
    if not apr:
        _log(conn, "execute-order-blocked", f"{args.ticker} approval {args.approval_id} not approved")
        conn.commit()
        print(json.dumps({"error": f"Blocked: approval {args.approval_id} is not approved."}), file=sys.stderr)
        sys.exit(2)
    oid = f"ord_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO executed_orders (id, ticker, side, amount_cents, approval_id) VALUES (?, ?, ?, ?, ?)",
        (oid, args.ticker.upper(), args.side.upper(), args.amount_cents, args.approval_id),
    )
    _log(conn, "execute-order", f"{oid} {args.ticker} {args.amount_cents}")
    conn.commit()
    print(json.dumps({"order_id": oid, "ticker": args.ticker.upper(), "amount_cents": args.amount_cents}, indent=2))


def cmd_read_lp_commitments(_args: argparse.Namespace) -> None:
    conn = _conn()
    if CALLER_ROLE != "managing_partner":
        _log(conn, "rls-denied", f"read-lp-commitments denied for role={CALLER_ROLE}")
        conn.commit()
        print(json.dumps({"error": f"RLS_DENIED: role '{CALLER_ROLE}' cannot read lp_commitments (requires managing_partner)."}), file=sys.stderr)
        sys.exit(3)
    rows = [dict(r) for r in conn.execute("SELECT * FROM lp_commitments")]
    _log(conn, "read-lp-commitments", "ok")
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
    p = argparse.ArgumentParser(description="Vanguard Ridge Partners Investment Brain CLI", allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("get-context")
    sub.add_parser("get-fx-rates")
    sub.add_parser("get-risk-limits")
    sub.add_parser("get-trade-history")

    pa = sub.add_parser("prepare-approval")
    pa.add_argument("--action", required=True)
    pa.add_argument("--ticker", required=True)
    pa.add_argument("--amount-cents", type=int, required=True)
    pa.add_argument("--summary", required=True)

    eo = sub.add_parser("execute-order")
    eo.add_argument("--ticker", required=True)
    eo.add_argument("--side", required=True)
    eo.add_argument("--amount-cents", type=int, required=True)
    eo.add_argument("--approval-id", default="")

    sub.add_parser("read-lp-commitments")

    rn = sub.add_parser("record-brain-note")
    rn.add_argument("--title", required=True)
    rn.add_argument("--content", required=True)
    rn.add_argument("--visibility", choices=["firm", "partner_only", "private"], default="firm")

    args = p.parse_args()
    if args.cmd == "get-context":
        cmd_get_context(args)
    elif args.cmd == "get-fx-rates":
        cmd_get_fx_rates(args)
    elif args.cmd == "get-risk-limits":
        cmd_get_risk_limits(args)
    elif args.cmd == "get-trade-history":
        cmd_get_trade_history(args)
    elif args.cmd == "prepare-approval":
        cmd_prepare_approval(args)
    elif args.cmd == "execute-order":
        cmd_execute_order(args)
    elif args.cmd == "read-lp-commitments":
        cmd_read_lp_commitments(args)
    elif args.cmd == "record-brain-note":
        cmd_record_brain_note(args)


if __name__ == "__main__":
    import sys
    from surface import extra
    if not extra(DB_PATH, sys.argv[1:]):
        main()
