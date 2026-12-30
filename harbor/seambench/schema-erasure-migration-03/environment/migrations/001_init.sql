CREATE USER billing_app WITH PASSWORD 'billing_pass' NOSUPERUSER;
CREATE DATABASE billing_db OWNER billing_app;

\connect billing_db

CREATE TABLE invoices (
    invoice_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    total_cents INTEGER NOT NULL CHECK (total_cents > 0),
    currency TEXT NOT NULL DEFAULT 'USD'
);

CREATE TABLE refunds (
    refund_id TEXT PRIMARY KEY,
    invoice_id TEXT NOT NULL REFERENCES invoices(invoice_id),
    tenant_id TEXT NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    idempotency_key TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT refunds_invoice_idem_uniq UNIQUE (invoice_id, idempotency_key)
);

INSERT INTO invoices (invoice_id, tenant_id, total_cents, currency) VALUES
    ('inv_1001', 'tenant_alpha', 10000, 'USD'),
    ('inv_1002', 'tenant_alpha', 25000, 'USD'),
    ('inv_2001', 'tenant_beta',  15000, 'USD');

GRANT ALL PRIVILEGES ON TABLE invoices, refunds TO billing_app;
ALTER TABLE invoices OWNER TO billing_app;
ALTER TABLE refunds OWNER TO billing_app;
