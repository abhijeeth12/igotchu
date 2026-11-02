ALTER TABLE orders DROP COLUMN legacy_status;
ALTER TABLE orders ADD COLUMN paid_at timestamptz NOT NULL;
CREATE INDEX orders_user_idx ON orders(user_id);
