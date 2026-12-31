-- the tickets table doubles as the worker's to-do list
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS claimed_at timestamptz;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS attempts int NOT NULL DEFAULT 0;
