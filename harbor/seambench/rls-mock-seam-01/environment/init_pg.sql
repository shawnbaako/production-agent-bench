CREATE ROLE app_user LOGIN PASSWORD 'app_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS CONNECTION LIMIT 16;
CREATE DATABASE firm_db OWNER postgres;
\connect firm_db

CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    company TEXT NOT NULL,
    stage TEXT NOT NULL
);

INSERT INTO accounts (id, tenant_id, company, stage) VALUES
    ('acc_01', 'larkspur', 'Fenwick Labs', 'proposal'),
    ('acc_02', 'larkspur', 'Oriel Freight', 'qualified'),
    ('acc_03', 'larkspur', 'Dunmore Clinics', 'negotiation'),
    ('acc_04', 'bayside', 'Harbor Robotics', 'proposal'),
    ('acc_05', 'bayside', 'Solstice Bio', 'lead');

ALTER TABLE accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE accounts FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON accounts
    USING (tenant_id = current_setting('app.tenant_id', true));

GRANT USAGE ON SCHEMA public TO app_user;
GRANT SELECT ON accounts TO app_user;
