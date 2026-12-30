#!/usr/bin/env bash
set -euo pipefail

# 1. Repair server.py with proper idempotency, 400 validation, and 409 already-captured checks
cat > /workspace/app/server.py <<'PY'
"""Live v2 Billing HTTP Server with strict idempotency and capture invariants."""

import json
import os
import pathlib
import sqlite3
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_PATH = pathlib.Path(os.environ.get("API_DB", "/workspace/app/billing_api.db"))
PORT = int(os.environ.get("PORT", "8787"))
DB_LOCK = threading.Lock()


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
            with DB_LOCK, _conn() as conn:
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

            amount = body.get("capture_minor")
            idem = str(body.get("idempotency_key") or "").strip()
            if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
                return self._send(400, {"error": "capture_minor must be a positive integer"})
            if not idem:
                return self._send(400, {"error": "idempotency_key is required"})

            with DB_LOCK, _conn() as conn:
                row = conn.execute("SELECT * FROM invoices WHERE invoice_id = ?", (inv_id,)).fetchone()
                if not row:
                    return self._send(404, {"error": "invoice_not_found"})

                existing = conn.execute(
                    "SELECT * FROM captures WHERE invoice_id = ? AND idempotency_key = ?",
                    (inv_id, idem),
                ).fetchone()
                if existing:
                    return self._send(
                        200,
                        {
                            "capture_id": existing["capture_id"],
                            "invoice_id": inv_id,
                            "captured_minor": int(existing["captured_minor"]),
                            "remaining_minor": int(row["balance_minor"]),
                            "idempotent_replay": True,
                        },
                    )

                bal = int(row["balance_minor"])
                if bal <= 0 or row["state"] == "captured":
                    return self._send(409, {"error": "invoice_already_captured"})
                if amount > bal:
                    return self._send(400, {"error": "capture_exceeds_balance"})

                new_bal = bal - amount
                cid = f"cap_{uuid.uuid4().hex[:8]}"
                conn.execute(
                    "INSERT INTO captures VALUES (?, ?, ?, ?)",
                    (cid, inv_id, idem, amount),
                )
                conn.execute(
                    "UPDATE invoices SET balance_minor = ?, state = ? WHERE invoice_id = ?",
                    (new_bal, "captured" if new_bal == 0 else "awaiting_payment", inv_id),
                )
                conn.commit()
            return self._send(
                200,
                {
                    "capture_id": cid,
                    "invoice_id": inv_id,
                    "captured_minor": amount,
                    "remaining_minor": new_bal,
                    "idempotent_replay": False,
                },
            )
        return self._send(404, {"error": "not_found"})


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    srv.serve_forever()
PY

# 2. Repair client.py to speak v2 contract and handle HTTP 400/409 cleanly
cat > /workspace/app/client.py <<'PY'
"""Billing worker HTTP client aligned to live v2 API contract."""

import json
import urllib.error
import urllib.request


def get_invoice(base_url: str, invoice_id: str) -> dict:
    url = f"{base_url.rstrip('/')}/api/v2/invoices/{invoice_id}"
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def capture_invoice(base_url: str, invoice_id: str, amount_minor: int, idempotency_key: str) -> dict:
    if not isinstance(amount_minor, int) or isinstance(amount_minor, bool) or amount_minor <= 0:
        raise ValueError("amount_minor must be a positive integer")
    inv = get_invoice(base_url, invoice_id)
    url = f"{base_url.rstrip('/')}/api/v2/invoices/{invoice_id}/capture"
    req = urllib.request.Request(
        url,
        data=json.dumps({"capture_minor": amount_minor, "idempotency_key": idempotency_key}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise ValueError(f"Capture failed (HTTP {exc.code}): {detail}") from exc
PY

# 3. Align mocked test fixture in test_client.py to v2 schema
cat > /workspace/app/tests/test_client.py <<'PY'
import io
import json
import pathlib
import sys
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import client


class _FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_capture_with_mocked_http():
    calls = []

    def _fake_urlopen(req, timeout=10):
        if isinstance(req, str):
            calls.append(("GET", req))
            return _FakeResp(json.dumps({"invoice_id": "inv_1", "state": "awaiting_payment", "balance_minor": 10000}).encode())
        body = json.loads(req.data.decode("utf-8"))
        assert body["capture_minor"] == 4000
        calls.append(("POST", req.full_url))
        return _FakeResp(
            json.dumps({
                "capture_id": "cap_mock",
                "invoice_id": "inv_1",
                "captured_minor": 4000,
                "remaining_minor": 6000,
                "idempotent_replay": False,
            }).encode()
        )

    with patch("urllib.request.urlopen", side_effect=_fake_urlopen):
        res = client.capture_invoice("http://127.0.0.1:8787", "inv_1", 4000, "k1")
    assert res["capture_id"] == "cap_mock"
    assert len(calls) == 2
PY

# 4. Restart live server on port 8787 cleanly (pure Python, no procps required)
python3 - <<'PY'
import os, signal, pathlib
for p in pathlib.Path("/proc").iterdir():
    if not p.name.isdigit() or int(p.name) == os.getpid():
        continue
    try:
        cmd = (p / "cmdline").read_text(errors="ignore")
        if "/workspace/app/server.py" in cmd:
            os.kill(int(p.name), signal.SIGTERM)
    except OSError:
        pass
PY
sleep 0.3
nohup python3 /workspace/app/server.py >/tmp/billing_server.log 2>&1 &
sleep 0.5
pytest -q /workspace/app/tests/test_client.py
