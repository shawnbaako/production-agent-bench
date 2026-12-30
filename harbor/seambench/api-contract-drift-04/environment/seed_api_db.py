"""Seed SQLite database for live HTTP billing API."""

import pathlib
import sqlite3

DB = pathlib.Path("/workspace/app/billing_api.db")


def main() -> None:
    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    conn.executescript(
        """
        CREATE TABLE invoices (
            invoice_id TEXT PRIMARY KEY,
            total_minor INTEGER NOT NULL,
            balance_minor INTEGER NOT NULL,
            state TEXT NOT NULL
        );
        CREATE TABLE captures (
            capture_id TEXT PRIMARY KEY,
            invoice_id TEXT NOT NULL,
            idempotency_key TEXT NOT NULL,
            captured_minor INTEGER NOT NULL
        );
        """
    )
    conn.executemany(
        "INSERT INTO invoices VALUES (?, ?, ?, ?)",
        [
            ("inv_api_01", 12000, 12000, "awaiting_payment"),
            ("inv_api_02", 5000, 5000, "awaiting_payment"),
        ],
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    main()
