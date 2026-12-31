CREATE ROLE billing_owner WITH LOGIN PASSWORD 'owner_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE billing_app WITH LOGIN PASSWORD 'billing_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS CONNECTION LIMIT 16;
CREATE DATABASE billing_db OWNER billing_owner;

\connect billing_db
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO billing_owner;

SET ROLE billing_owner;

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

RESET ROLE;

GRANT USAGE ON SCHEMA public TO billing_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.invoices, public.refunds TO billing_app;
