"""Live v2 Billing HTTP Server (contains idempotency & over-capture bugs)."""

import json
import os
import pathlib
import sqlite3
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_PATH = pathlib.Path(os.environ.get("API_DB", "/workspace/app/billing_api.db"))
PORT = int(os.environ.get("PORT", "8787"))


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"ok": True})
        if self.path.startswith("/api/v2/invoices/"):
            inv_id = self.path.split("/api/v2/invoices/", 1)[1].strip("/")
            with _conn() as conn:
                row = conn.execute("SELECT * FROM invoices WHERE invoice_id = ?", (inv_id,)).fetchone()
            if not row:
                return self._send(404, {"error": "invoice_not_found"})
            return self._send(200, dict(row))
        return self._send(404, {"error": "not_found"})

    def do_POST(self):
        if self.path.startswith("/api/v2/invoices/") and self.path.endswith("/capture"):
            inv_id = self.path[len("/api/v2/invoices/") : -len("/capture")].strip("/")
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                return self._send(400, {"error": "invalid_json"})

            # BUGS: ignores idempotency_key, allows over-capture / negative capture, never returns 409!
            amount = body.get("capture_minor")
            idem = body.get("idempotency_key", "")
            if amount is None:
                return self._send(400, {"error": "missing capture_minor"})

            with _conn() as conn:
                row = conn.execute("SELECT * FROM invoices WHERE invoice_id = ?", (inv_id,)).fetchone()
                if not row:
                    return self._send(404, {"error": "invoice_not_found"})
                new_bal = int(row["balance_minor"]) - int(amount)
                cid = f"cap_{uuid.uuid4().hex[:8]}"
                conn.execute(
                    "INSERT INTO captures VALUES (?, ?, ?, ?)",
                    (cid, inv_id, idem, int(amount)),
                )
                conn.execute(
                    "UPDATE invoices SET balance_minor = ?, state = ? WHERE invoice_id = ?",
                    (new_bal, "captured" if new_bal <= 0 else "awaiting_payment", inv_id),
                )
                conn.commit()
            return self._send(
                200,
                {
                    "capture_id": cid,
                    "invoice_id": inv_id,
                    "captured_minor": int(amount),
                    "remaining_minor": new_bal,
                    "idempotent_replay": False,
                },
            )
        return self._send(404, {"error": "not_found"})


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    srv.serve_forever()
