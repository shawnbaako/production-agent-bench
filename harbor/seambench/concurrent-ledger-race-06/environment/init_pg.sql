CREATE ROLE ledger_owner WITH LOGIN PASSWORD 'owner_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE ledger_app WITH LOGIN PASSWORD 'ledger_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS CONNECTION LIMIT 16;
CREATE DATABASE ledger_db OWNER ledger_owner;

\connect ledger_db
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO ledger_owner;

SET ROLE ledger_owner;

CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    balance_cents BIGINT NOT NULL
);

CREATE TABLE transfers (
    id TEXT PRIMARY KEY,
    idempotency_key TEXT NOT NULL,
    from_account TEXT NOT NULL REFERENCES accounts(id),
    to_account TEXT NOT NULL REFERENCES accounts(id),
    amount_cents BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO accounts (id, balance_cents) VALUES
    ('acc_alpha', 10000),
    ('acc_beta', 10000),
    ('acc_gamma', 5000);

RESET ROLE;

GRANT USAGE ON SCHEMA public TO ledger_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.accounts, public.transfers TO ledger_app;
