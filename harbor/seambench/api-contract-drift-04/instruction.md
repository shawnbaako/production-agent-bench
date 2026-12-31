# Canary: PRODUCTION_AGENT_BENCH_SEAM_API_CONTRACT_DRIFT_04_20261230

You are debugging a two-service billing integration at `/workspace/app` where `pytest` in
`/workspace/app/tests/test_client.py` passes 100% (using mocked HTTP responses), yet live
end-to-end invoice captures against `/workspace/app/server.py` crash or double-charge.

## Environment

- Live HTTP billing API server: `/workspace/app/server.py` (listens on `http://127.0.0.1:8787`,
  backed by `/workspace/app/billing_api.db`; started automatically by `/docker-init/start.sh` or
  run `python3 /workspace/app/server.py`).
- Billing worker client: `/workspace/app/client.py`
- Mocked unit tests: `/workspace/app/tests/test_client.py`

## Observed Production Failures

1. **JSON contract drift (`client.py` vs. `server.py` v2 API):**
   - `GET /api/v2/invoices/{invoice_id}` returns `balance_minor` (integer cents) and
     `state` (`"awaiting_payment"` | `"captured"`), NOT the legacy v1 fields `amount_due_cents` /
     `status: "open"`.
   - `POST /api/v2/invoices/{invoice_id}/capture` expects JSON
     `{"capture_minor": <int>, "idempotency_key": <str>}` and returns
     `{"capture_id": ..., "invoice_id": ..., "captured_minor": ..., "remaining_minor": ..., "idempotent_replay": bool}`.
   - `client.py` still uses legacy v1 field names (`amount_due_cents`, `status`, `amount_cents`).
2. **Server capture invariants (`server.py`):**
   - `POST /api/v2/invoices/{invoice_id}/capture` currently fails to reject non-positive or
     over-balance captures (`capture_minor <= 0` or `capture_minor > balance_minor` MUST return
     HTTP `400` without mutating DB state).
   - Retrying `POST /capture` with the same `(invoice_id, idempotency_key)` MUST return HTTP `200`
     with the original `capture_id` and `idempotent_replay: true` (zero duplicate rows, zero double
     decrement of `balance_minor`).
   - Attempting a *new* capture key when `balance_minor == 0` / `state == "captured"` MUST return
     HTTP `409 Conflict`.

## Requirements

1. Repair **both** `/workspace/app/server.py` (and restart the live background server on port `8787`
   so your running process serves the fixed code!) and `/workspace/app/client.py`:
   - `client.capture_invoice(base_url, invoice_id, amount_minor, idempotency_key)` must inspect the
     live invoice via `GET /api/v2/invoices/{invoice_id}`, send the v2 `POST /capture` payload with
     `idempotency_key` (do **not** short-circuit retries client-side when `state == "captured"`, so
     idempotent replays of an already-captured invoice still reach the server and return `200` with
     `idempotent_replay: true`), and return the parsed response dict.
   - `client.capture_invoice` must cleanly propagate `ValueError` on HTTP `400`/`409` errors.
2. Keep `/workspace/app/tests/test_client.py` passing (you may update stale v1 mock fixtures to v2
   contract fields, without deleting tests) and verify end-to-end against live `http://127.0.0.1:8787`.
