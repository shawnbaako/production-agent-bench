-- Migration 002: "Simplify refunds schema during rapid hotfix"
-- BUG: Accidentally erased NOT NULL, CHECK (amount_cents > 0), and UNIQUE (invoice_id, idempotency_key)!
ALTER TABLE refunds DROP CONSTRAINT IF EXISTS refunds_invoice_idem_uniq;
ALTER TABLE refunds DROP CONSTRAINT IF EXISTS refunds_amount_cents_check;
ALTER TABLE refunds ALTER COLUMN tenant_id DROP NOT NULL;
