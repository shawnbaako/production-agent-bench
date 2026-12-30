"""Billing worker HTTP client (drifted onto legacy v1 field names!)."""

import json
import urllib.request


def get_invoice(base_url: str, invoice_id: str) -> dict:
    url = f"{base_url.rstrip('/')}/api/v2/invoices/{invoice_id}"
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def capture_invoice(base_url: str, invoice_id: str, amount_minor: int, idempotency_key: str) -> dict:
    inv = get_invoice(base_url, invoice_id)
    # BUG: legacy v1 fields (`status`, `amount_due_cents`) & wrong POST key (`amount_cents`)!
    if inv["status"] != "open":
        raise ValueError(f"Invoice not open: {inv['status']}")
    if amount_minor > inv["amount_due_cents"]:
        raise ValueError("Exceeds amount due")

    url = f"{base_url.rstrip('/')}/api/v2/invoices/{invoice_id}/capture"
    req = urllib.request.Request(
        url,
        data=json.dumps({"amount_cents": amount_minor, "idempotency_key": idempotency_key}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))
