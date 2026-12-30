"""Mocked unit tests using stale v1 JSON payloads — pass 100% despite live HTTP contract drift!"""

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
            # Stale v1 mock fixture (does NOT match live server.py v2 schema!)
            return _FakeResp(json.dumps({"invoice_id": "inv_1", "status": "open", "amount_due_cents": 10000}).encode())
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
