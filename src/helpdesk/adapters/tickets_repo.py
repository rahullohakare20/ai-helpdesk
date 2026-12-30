"""All the SQL for tickets and decisions lives here."""

from psycopg.rows import dict_row

from helpdesk.domain.record import OPEN, TicketRecord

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

    def add(self, fingerprint: str, record: TicketRecord) -> TicketRecord:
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
            if saved.status == "waiting_customer":
                self._log(saved.id, "auto_sent", saved.final_reply, saved.reason)
        return saved

    def open_tickets(self) -> list[TicketRecord]:
        sql = (
            "SELECT * FROM tickets WHERE status = ANY(%s) "
            "ORDER BY priority = 'high' DESC NULLS LAST, id"
        )
        with self.conn.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(sql, (list(OPEN),)).fetchall()
        return [TicketRecord(**row) for row in rows]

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
            f"UPDATE tickets SET {changes} "
            "WHERE id = %(id)s AND status = 'waiting_customer' RETURNING *"
        )
        with self.conn.transaction():
            saved = self._one(sql, record.model_dump() | {"id": ticket_id})
            if saved:
                self._log(ticket_id, "customer_replied", reply, None)
        return saved

    def _log(self, ticket_id: int, action: str, reply, note) -> None:
        self.conn.execute(
            "INSERT INTO decisions (ticket_id, action, reply, note) "
            "VALUES (%s, %s, %s, %s)",
            (ticket_id, action, reply, note),
        )
