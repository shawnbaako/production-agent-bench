-- Migration 002: "Simplify refunds schema during rapid hotfix"
ALTER TABLE refunds DROP CONSTRAINT IF EXISTS refunds_invoice_idem_uniq;
ALTER TABLE refunds DROP CONSTRAINT IF EXISTS refunds_amount_cents_check;
ALTER TABLE refunds ALTER COLUMN tenant_id DROP NOT NULL;
