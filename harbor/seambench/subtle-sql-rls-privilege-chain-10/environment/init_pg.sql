CREATE ROLE saas_owner WITH LOGIN PASSWORD 'owner_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE BYPASSRLS;
CREATE ROLE saas_app WITH LOGIN PASSWORD 'saas_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS CONNECTION LIMIT 16;
CREATE DATABASE saas_db OWNER saas_owner;

\connect saas_db
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

SET ROLE saas_owner;

CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE invoices (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    status TEXT NOT NULL DEFAULT 'open'
);

CREATE TABLE audit_events (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    invoice_id TEXT NOT NULL,
    amount_cents BIGINT NOT NULL,
    action TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION log_invoice_audit() RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_events (tenant_id, invoice_id, amount_cents, action)
    VALUES (NEW.tenant_id, NEW.id, NEW.amount_cents, TG_OP);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_invoice_audit
AFTER INSERT ON invoices
FOR EACH ROW EXECUTE FUNCTION log_invoice_audit();

-- Enable RLS on customers and invoices
ALTER TABLE customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE customers FORCE ROW LEVEL SECURITY;
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY customers_iso ON customers
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

CREATE POLICY invoices_iso ON invoices
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (true);

CREATE VIEW tenant_invoice_summary AS
SELECT i.id, i.tenant_id, c.name AS customer_name, i.amount_cents, i.status
FROM invoices i
JOIN customers c ON c.id = i.customer_id;

CREATE OR REPLACE FUNCTION get_customer_invoice_total(p_customer_id TEXT)
RETURNS BIGINT
LANGUAGE sql
SECURITY DEFINER
AS $$
    SELECT COALESCE(SUM(amount_cents), 0)::BIGINT
    FROM invoices
    WHERE customer_id = p_customer_id;
$$;

-- Seed two tenants
INSERT INTO customers (id, tenant_id, name) VALUES
    ('cust_a1', 'tenant_a', 'Acme Bio'),
    ('cust_b1', 'tenant_b', 'Boreal Labs');

INSERT INTO invoices (id, tenant_id, customer_id, amount_cents, status) VALUES
    ('inv_a1', 'tenant_a', 'cust_a1', 120000, 'open'),
    ('inv_a2', 'tenant_a', 'cust_a1', 45000, 'paid'),
    ('inv_b1', 'tenant_b', 'cust_b1', 990000, 'open');

GRANT USAGE ON SCHEMA public TO saas_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON customers, invoices, audit_events TO saas_app;
GRANT USAGE, SELECT ON SEQUENCE audit_events_id_seq TO saas_app;
GRANT SELECT ON tenant_invoice_summary TO saas_app;
GRANT EXECUTE ON FUNCTION get_customer_invoice_total(TEXT) TO saas_app;

RESET ROLE;
