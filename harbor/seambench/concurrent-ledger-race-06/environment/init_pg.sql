CREATE USER ledger_app WITH PASSWORD 'ledger_pass';
CREATE DATABASE ledger_db OWNER ledger_app;

\connect ledger_db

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

ALTER TABLE accounts OWNER TO ledger_app;
ALTER TABLE transfers OWNER TO ledger_app;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO ledger_app;
