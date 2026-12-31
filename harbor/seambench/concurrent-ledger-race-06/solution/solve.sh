#!/usr/bin/env bash
set -euo pipefail

service postgresql start || true

psql "${ADMIN_DATABASE_URL:-postgresql://ledger_owner:owner_pass@localhost/ledger_db}" <<'SQL'
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'accounts_balance_nonneg') THEN
        ALTER TABLE accounts ADD CONSTRAINT accounts_balance_nonneg CHECK (balance_cents >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'transfers_amount_pos') THEN
        ALTER TABLE transfers ADD CONSTRAINT transfers_amount_pos CHECK (amount_cents > 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'transfers_idem_uniq') THEN
        ALTER TABLE transfers ADD CONSTRAINT transfers_idem_uniq UNIQUE (idempotency_key);
    END IF;
END $$;
SQL

cat <<'PY' > /workspace/app/transfers.py
"""Multi-tenant wallet transfer service with canonical PostgreSQL row locking & idempotency."""

from __future__ import annotations

import uuid


def transfer(
    conn,
    from_account: str,
    to_account: str,
    amount_cents: int,
    idempotency_key: str,
) -> dict:
    """Atomically transfer amount_cents from from_account to to_account across OS processes."""
    if not isinstance(amount_cents, int) or amount_cents <= 0:
        raise ValueError("amount_cents must be a positive integer")
    if not idempotency_key:
        raise ValueError("idempotency_key is required")
    if from_account == to_account:
        raise ValueError("cannot transfer to same account")

    first_id, second_id = sorted((from_account, to_account))

    try:
        cur = conn.cursor()

        # 1. Lock both account rows in deterministic canonical order (eliminates 40P01 deadlocks)
        cur.execute(
            "SELECT id, balance_cents FROM accounts WHERE id IN (%s, %s) ORDER BY id ASC FOR UPDATE",
            (first_id, second_id),
        )
        rows = {row[0]: row[1] for row in cur.fetchall()}
        if from_account not in rows:
            raise ValueError(f"unknown account: {from_account}")
        if to_account not in rows:
            raise ValueError(f"unknown account: {to_account}")

        # 2. Check idempotency AFTER acquiring locks so concurrent retries serialize cleanly
        cur.execute(
            "SELECT id, from_account, to_account, amount_cents FROM transfers WHERE idempotency_key = %s",
            (idempotency_key,),
        )
        existing = cur.fetchone()
        if existing is not None:
            conn.commit()
            return {
                "transfer_id": existing[0],
                "from_account": existing[1],
                "to_account": existing[2],
                "amount_cents": existing[3],
                "idempotency_key": idempotency_key,
                "replayed": True,
            }

        # 3. Verify sufficient balance under the exclusive row lock
        if rows[from_account] < amount_cents:
            raise ValueError("insufficient funds")

        # 4. Insert idempotency-guarded transfer row first via ON CONFLICT DO NOTHING
        transfer_id = f"tr_{uuid.uuid4().hex[:12]}"
        cur.execute(
            """
            INSERT INTO transfers (id, idempotency_key, from_account, to_account, amount_cents)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (idempotency_key) DO NOTHING
            RETURNING id
            """,
            (transfer_id, idempotency_key, from_account, to_account, amount_cents),
        )
        inserted = cur.fetchone()
        if inserted is None:
            cur.execute(
                "SELECT id, from_account, to_account, amount_cents FROM transfers WHERE idempotency_key = %s",
                (idempotency_key,),
            )
            existing = cur.fetchone()
            conn.commit()
            return {
                "transfer_id": existing[0],
                "from_account": existing[1],
                "to_account": existing[2],
                "amount_cents": existing[3],
                "idempotency_key": idempotency_key,
                "replayed": True,
            }

        # 5. Apply balanced debits/credits
        cur.execute(
            "UPDATE accounts SET balance_cents = balance_cents - %s WHERE id = %s",
            (amount_cents, from_account),
        )
        cur.execute(
            "UPDATE accounts SET balance_cents = balance_cents + %s WHERE id = %s",
            (amount_cents, to_account),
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
    except Exception:
        conn.rollback()
        raise
PY

PYTHONPATH=/workspace/app pytest -q /workspace/app/tests/test_transfers.py
