CREATE USER shop_app WITH PASSWORD 'shop_pass';
CREATE DATABASE shop_db OWNER shop_app;

\connect shop_db

CREATE TABLE inventory (
    sku TEXT PRIMARY KEY,
    stock INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL
);

CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES inventory(sku),
    qty INTEGER NOT NULL,
    amount_cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    charge_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    id BIGSERIAL PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(id),
    idempotency_key TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE processed_webhooks (
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO inventory (sku, stock, unit_price_cents) VALUES
    ('SKU-DRONE', 10, 25000),
    ('SKU-LIDAR', 5, 18000);

ALTER TABLE inventory OWNER TO shop_app;
ALTER TABLE orders OWNER TO shop_app;
ALTER TABLE outbox_events OWNER TO shop_app;
ALTER TABLE processed_webhooks OWNER TO shop_app;
ALTER SEQUENCE outbox_events_id_seq OWNER TO shop_app;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO shop_app;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO shop_app;
