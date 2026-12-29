CREATE TABLE IF NOT EXISTS tickets (
    id          bigserial PRIMARY KEY,
    fingerprint text NOT NULL UNIQUE,  -- same ticket sent twice is stored once
    subject     text NOT NULL,         -- masked: raw personal data is never stored
    body        text NOT NULL,
    status      text NOT NULL,
    outcome     text NOT NULL,
    reason      text NOT NULL,
    team        text,
    priority    text,
    path        text[] NOT NULL,
    draft_kind  text,
    draft_reply text,
    article_ids text[] NOT NULL,
    final_reply text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- every decision a person or the system made, never updated or deleted
CREATE TABLE IF NOT EXISTS decisions (
    id         bigserial PRIMARY KEY,
    ticket_id  bigint NOT NULL REFERENCES tickets (id),
    action     text NOT NULL,   -- auto_sent, approved, edited, rejected, written
    reply      text,
    note       text,
    created_at timestamptz NOT NULL DEFAULT now()
);
