"""All the SQL for tickets and decisions lives here."""

from psycopg.rows import dict_row

from helpdesk.domain.record import CAN_REPLY, OPEN, Decision, TicketRecord

SENT = ("waiting_customer", "replied")  # the customer has our reply
COLUMNS = (
    "subject, body, status, outcome, reason, team, priority, path, "
    "draft_kind, draft_reply, article_ids, final_reply"
)


class TicketRepo:
    def __init__(self, conn):
        self.conn = conn

    def _one(self, sql: str, params) -> TicketRecord | None:
        with self.conn.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(sql, params).fetchone()
        return TicketRecord(**row) if row else None

    def find(self, fingerprint: str) -> TicketRecord | None:
        sql = "SELECT * FROM tickets WHERE fingerprint = %s"
        return self._one(sql, (fingerprint,))

    def get(self, ticket_id: int) -> TicketRecord | None:
        return self._one("SELECT * FROM tickets WHERE id = %s", (ticket_id,))

    def add(
        self, fingerprint: str, record: TicketRecord, customer_id: str | None = None
    ) -> TicketRecord:
        names = COLUMNS.split(", ")
        values = ", ".join(f"%({name})s" for name in names)
        sql = (
            f"INSERT INTO tickets (fingerprint, {COLUMNS}) "
            f"VALUES (%(fingerprint)s, {values}) "
            "ON CONFLICT (fingerprint) DO NOTHING RETURNING *"
        )
        params = record.model_dump() | {"fingerprint": fingerprint}
        with self.conn.transaction():
            saved = self._one(sql, params)
            if saved is None:  # someone saved the same ticket a moment ago
                return self.find(fingerprint)
            if customer_id:
                sql = "UPDATE tickets SET customer_id = %s WHERE id = %s"
                self.conn.execute(sql, (customer_id, saved.id))
            if saved.outcome == "auto_sent" and saved.status in SENT:
                self._log(saved.id, "auto_sent", saved.final_reply, saved.reason)
        return saved

    def owned(self, ticket_id: int, customer_id: str) -> TicketRecord | None:
        sql = "SELECT * FROM tickets WHERE id = %s AND customer_id = %s"
        return self._one(sql, (ticket_id, customer_id))

    def for_customer(self, customer_id: str) -> list[TicketRecord]:
        sql = "SELECT * FROM tickets WHERE customer_id = %s ORDER BY id DESC LIMIT 50"
        with self.conn.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(sql, (customer_id,)).fetchall()
        return [TicketRecord(**row) for row in rows]

    def ai_share(self) -> tuple[int, int]:
        """(tickets the AI replied to by itself, all tickets)."""
        sql = """
            SELECT (SELECT count(DISTINCT ticket_id) FROM decisions
                    WHERE action = 'auto_sent'),
                   (SELECT count(*) FROM tickets)
        """
        sent, total = self.conn.execute(sql).fetchone()
        return sent, total

    def messages_today(self) -> int:
        """New tickets and replies in the last 24 hours."""
        sql = """
            SELECT (SELECT count(*) FROM tickets
                    WHERE created_at > now() - interval '24 hours')
                 + (SELECT count(*) FROM decisions
                    WHERE action = 'customer_replied'
                      AND created_at > now() - interval '24 hours')
        """
        return self.conn.execute(sql).fetchone()[0]

    def open_tickets(self) -> list[TicketRecord]:
        sql = (
            "SELECT * FROM tickets WHERE status = ANY(%s) "
            "ORDER BY priority = 'high' DESC NULLS LAST, id"
        )
        with self.conn.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(sql, (list(OPEN),)).fetchall()
        return [TicketRecord(**row) for row in rows]

    def recent(self, limit: int = 100) -> list[TicketRecord]:
        with self.conn.cursor(row_factory=dict_row) as cursor:
            sql = "SELECT * FROM tickets ORDER BY id DESC LIMIT %s"
            rows = cursor.execute(sql, (limit,)).fetchall()
        return [TicketRecord(**row) for row in rows]

    def history(self, ticket_id: int) -> list[Decision]:
        sql = (
            "SELECT action, reply, note, created_at FROM decisions "
            "WHERE ticket_id = %s ORDER BY id"
        )
        with self.conn.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(sql, (ticket_id,)).fetchall()
        return [Decision(**row) for row in rows]

    def claim(self) -> TicketRecord | None:
        """Take the oldest waiting ticket. SKIP LOCKED: no two workers get it.

        One left "processing" for 10 minutes belongs to a worker that died.
        """
        sql = """
            UPDATE tickets
            SET status = 'processing', claimed_at = now(), attempts = attempts + 1
            WHERE id = (
                SELECT id FROM tickets
                WHERE status = 'received'
                   OR (status = 'processing'
                       AND claimed_at < now() - interval '10 minutes')
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            RETURNING *
        """
        return self._one(sql, ())

    def finish(self, ticket_id: int, record: TicketRecord) -> TicketRecord | None:
        """Store the worker's result."""
        changes = ", ".join(f"{name} = %({name})s" for name in COLUMNS.split(", "))
        sql = (
            f"UPDATE tickets SET {changes} "
            "WHERE id = %(id)s AND status = 'processing' RETURNING *"
        )
        with self.conn.transaction():
            saved = self._one(sql, record.model_dump() | {"id": ticket_id})
            if saved and saved.outcome == "auto_sent" and saved.status in SENT:
                self._log(ticket_id, "auto_sent", saved.final_reply, saved.reason)
        return saved

    def has_customer_reply(self, ticket_id: int) -> bool:
        return any(d.action == "customer_replied" for d in self.history(ticket_id))

    def dismiss(self, ticket_id: int, note: str) -> TicketRecord | None:
        """Close an open ticket that needs no answer, such as junk."""
        sql = (
            "UPDATE tickets SET status = 'closed' "
            "WHERE id = %s AND status = ANY(%s) RETURNING *"
        )
        with self.conn.transaction():
            saved = self._one(sql, (ticket_id, list(OPEN)))
            if saved:
                self._log(ticket_id, "closed", None, note)
        return saved

    def thank(self, ticket_id: int, reply: str) -> TicketRecord | None:
        sql = (
            "UPDATE tickets SET status = 'closed' "
            "WHERE id = %s AND status = 'replied' RETURNING *"
        )
        with self.conn.transaction():
            saved = self._one(sql, (ticket_id,))
            if saved:
                note = "only a thank-you, so the ticket was closed"
                self._log(ticket_id, "customer_replied", reply, note)
        return saved

    def close(
        self, ticket_id: int, status: str, reply: str, team: str | None, action: str
    ) -> TicketRecord | None:
        """Only an open ticket can be closed, so two agents cannot both reply."""
        sql = (
            "UPDATE tickets SET status = %s, final_reply = %s, "
            "team = COALESCE(%s, team) "
            "WHERE id = %s AND status = ANY(%s) RETURNING *"
        )
        with self.conn.transaction():
            saved = self._one(sql, (status, reply, team, ticket_id, list(OPEN)))
            if saved:
                self._log(ticket_id, action, reply, None)
        return saved

    def reject(self, ticket_id: int, note: str) -> TicketRecord | None:
        """The draft is thrown away and the ticket waits for a written reply."""
        sql = (
            "UPDATE tickets SET status = 'needs_reply' "
            "WHERE id = %s AND status = 'waiting_review' RETURNING *"
        )
        with self.conn.transaction():
            saved = self._one(sql, (ticket_id,))
            if saved:
                self._log(ticket_id, "rejected", saved.draft_reply, note)
        return saved

    def follow_up(
        self, ticket_id: int, record: TicketRecord, reply: str
    ) -> TicketRecord | None:
        """Update a ticket with the result of running it again."""
        changes = ", ".join(f"{name} = %({name})s" for name in COLUMNS.split(", "))
        sql = (
            f"UPDATE tickets SET {changes}, claimed_at = NULL, attempts = 0 "
            "WHERE id = %(id)s AND status = ANY(%(can_reply)s) RETURNING *"
        )
        with self.conn.transaction():
            values = record.model_dump() | {
                "id": ticket_id,
                "can_reply": list(CAN_REPLY),
            }
            saved = self._one(sql, values)
            if saved:
                self._log(ticket_id, "customer_replied", reply, None)
        return saved

    def _log(self, ticket_id: int, action: str, reply, note) -> None:
        self.conn.execute(
            "INSERT INTO decisions (ticket_id, action, reply, note) "
            "VALUES (%s, %s, %s, %s)",
            (ticket_id, action, reply, note),
        )
