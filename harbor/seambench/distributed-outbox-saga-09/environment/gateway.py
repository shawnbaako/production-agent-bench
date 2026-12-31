#!/usr/bin/env python3
"""Simulated external third-party Payment Gateway HTTP service (DO NOT MODIFY)."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB_PATH = Path("/tmp/gateway_state.db")
LOCK = threading.Lock()
MAX_BODY_BYTES = 8192
CONCURRENCY = threading.BoundedSemaphore(32)


def _init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS charges (
            charge_id TEXT PRIMARY KEY,
            idempotency_key TEXT UNIQUE NOT NULL,
            order_id TEXT NOT NULL,
            amount_cents INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS flaky_seen (
            order_id TEXT PRIMARY KEY,
            hits INTEGER NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()


class GatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def handle(self):
        if not CONCURRENCY.acquire(blocking=False):
            return
        try:
            super().handle()
        finally:
            CONCURRENCY.release()

    def _send(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"ok": True})
            return
        if self.path == "/admin/charges":
            with LOCK:
                conn = sqlite3.connect(DB_PATH)
                conn.row_factory = sqlite3.Row
                rows = [dict(r) for r in conn.execute("SELECT * FROM charges ORDER BY charge_id")]
                conn.close()
            self._send(200, {"charges": rows})
            return
        self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send(400, {"error": "invalid content-length"})
            return
        if length < 0 or length > MAX_BODY_BYTES:
            self._send(413, {"error": "payload too large"})
            return
        try:
            body = json.loads(self.rfile.read(length).decode() or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            self._send(400, {"error": "invalid json"})
            return
        if not isinstance(body, dict):
            self._send(400, {"error": "json object required"})
            return

        if self.path == "/admin/reset":
            with LOCK:
                conn = sqlite3.connect(DB_PATH)
                conn.execute("DELETE FROM charges")
                conn.execute("DELETE FROM flaky_seen")
                conn.commit()
                conn.close()
            self._send(200, {"reset": True})
            return

        if self.path == "/v1/charges":
            idem = self.headers.get("Idempotency-Key", "").strip()
            order_id = str(body.get("order_id", "")).strip()
            try:
                amount = int(body.get("amount_cents", 0))
            except (TypeError, ValueError):
                amount = 0
            if not idem or not order_id or amount <= 0:
                self._send(400, {"error": "Idempotency-Key header, order_id, and positive amount_cents required"})
                return

            with LOCK:
                conn = sqlite3.connect(DB_PATH)
                conn.row_factory = sqlite3.Row
                # Existing idempotency key ALWAYS replays cleanly (even for flaky orders!)
                existing = conn.execute("SELECT * FROM charges WHERE idempotency_key = ?", (idem,)).fetchone()
                if existing:
                    conn.close()
                    self._send(200, {"charge_id": existing["charge_id"], "order_id": existing["order_id"], "amount_cents": existing["amount_cents"], "replayed": True})
                    return

                # Deterministic chaos: orders starting with "ord_flaky_" return 503 on first hit
                # AFTER charging (simulating post-commit network timeout / 503!), so retrying with
                # the SAME Idempotency-Key replays the charge, whereas a NEW key double-charges!
                if order_id.startswith("ord_flaky_"):
                    row = conn.execute("SELECT hits FROM flaky_seen WHERE order_id = ?", (order_id,)).fetchone()
                    hits = row["hits"] if row else 0
                    if hits == 0:
                        cid = f"chg_{uuid.uuid4().hex[:10]}"
                        conn.execute(
                            "INSERT INTO charges (charge_id, idempotency_key, order_id, amount_cents) VALUES (?, ?, ?, ?)",
                            (cid, idem, order_id, amount),
                        )
                        conn.execute("INSERT INTO flaky_seen (order_id, hits) VALUES (?, 1)", (order_id,))
                        conn.commit()
                        conn.close()
                        self._send(503, {"error": "gateway upstream timeout after capture; retry safely with same Idempotency-Key"})
                        return

                cid = f"chg_{uuid.uuid4().hex[:10]}"
                conn.execute(
                    "INSERT INTO charges (charge_id, idempotency_key, order_id, amount_cents) VALUES (?, ?, ?, ?)",
                    (cid, idem, order_id, amount),
                )
                conn.commit()
                conn.close()
            self._send(200, {"charge_id": cid, "order_id": order_id, "amount_cents": amount, "replayed": False})
            return

        self._send(404, {"error": "not found"})


def main() -> None:
    _init_db()
    srv = ThreadingHTTPServer(("127.0.0.1", 8899), GatewayHandler)
    srv.serve_forever()


if __name__ == "__main__":
    main()
