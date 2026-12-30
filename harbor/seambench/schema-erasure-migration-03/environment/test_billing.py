"""Unit tests using mocked cursors — pass 100% even though live Postgres invariants are broken."""

import pathlib
import sys
from unittest.mock import MagicMock
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import billing


def _mock_conn(invoice_row=(10000, "tenant_alpha"), existing_idem=None, refunded_sum=(0,)):
    conn = MagicMock()
    cur = MagicMock()
    # Support both starter single-query flow and fixed multi-query flow cleanly
    responses = [invoice_row]
    if existing_idem is not None:
        responses.append(existing_idem)
    responses.append(refunded_sum)

    def _side_effect(sql, params=None):
        s = sql.lower()
        if "from invoices" in s:
            cur.fetchone.return_value = invoice_row
        elif "idempotency_key" in s and "select" in s:
            cur.fetchone.return_value = existing_idem
        elif "sum(" in s or "coalesce(" in s:
            cur.fetchone.return_value = refunded_sum
        else:
            cur.fetchone.return_value = None

    cur.execute.side_effect = _side_effect
    conn.cursor.return_value = cur
    conn.cursor.return_value.__enter__.return_value = cur
    return conn


def test_single_partial_refund_succeeds():
    conn = _mock_conn(invoice_row=(10000, "tenant_alpha"))
    res = billing.issue_refund(conn, "tenant_alpha", "inv_1001", 4000, "idem-1")
    assert res["invoice_id"] == "inv_1001"
    assert res["amount_cents"] == 4000
    assert res["refund_id"].startswith("ref_")


def test_refund_over_total_raises():
    conn = _mock_conn(invoice_row=(10000, "tenant_alpha"))
    with pytest.raises(ValueError):
        billing.issue_refund(conn, "tenant_alpha", "inv_1001", 15000, "idem-2")
