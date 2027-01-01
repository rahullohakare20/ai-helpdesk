-- which browser opened the ticket, so a customer sees only their own
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS customer_id text;
CREATE INDEX IF NOT EXISTS tickets_customer ON tickets (customer_id);
