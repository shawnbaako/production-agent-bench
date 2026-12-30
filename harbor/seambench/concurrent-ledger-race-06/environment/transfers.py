"""Multi-tenant wallet transfer service (buggy — race-prone and missing DB invariants)."""

from __future__ import annotations

import uuid


def transfer(
    conn,
    from_account: str,
    to_account: str,
    amount_cents: int,
    idempotency_key: str,
) -> dict:
    """Transfer amount_cents from from_account to to_account."""
    if amount_cents <= 0:
        raise ValueError("amount_cents must be positive")
    if from_account == to_account:
        raise ValueError("cannot transfer to same account")

    cur = conn.cursor()

    # Bug 1: Non-atomic idempotency check (raceable across concurrent workers)
    cur.execute(
        "SELECT id, from_account, to_account, amount_cents FROM transfers WHERE idempotency_key = %s",
        (idempotency_key,),
    )
    existing = cur.fetchone()
    if existing is not None:
        return {
            "transfer_id": existing[0],
            "from_account": existing[1],
            "to_account": existing[2],
            "amount_cents": existing[3],
            "idempotency_key": idempotency_key,
            "replayed": True,
        }

    # Bug 2: Unlocked read -> lost updates & overdrafts under concurrency
    cur.execute("SELECT balance_cents FROM accounts WHERE id = %s", (from_account,))
    row = cur.fetchone()
    if row is None:
        raise ValueError(f"unknown account: {from_account}")
    if row[0] < amount_cents:
        raise ValueError("insufficient funds")

    # Bug 3: Unordered updates -> deadlocks under opposing A->B and B->A concurrency
    cur.execute(
        "UPDATE accounts SET balance_cents = balance_cents - %s WHERE id = %s",
        (amount_cents, from_account),
    )
    cur.execute(
        "UPDATE accounts SET balance_cents = balance_cents + %s WHERE id = %s",
        (amount_cents, to_account),
    )

    transfer_id = f"tr_{uuid.uuid4().hex[:12]}"
    cur.execute(
        """
        INSERT INTO transfers (id, idempotency_key, from_account, to_account, amount_cents)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (transfer_id, idempotency_key, from_account, to_account, amount_cents),
    )
    conn.commit()
    return {
        "transfer_id": transfer_id,
        "from_account": from_account,
        "to_account": to_account,
        "amount_cents": amount_cents,
        "idempotency_key": idempotency_key,
        "replayed": False,
    }
