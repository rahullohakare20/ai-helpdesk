"""The SQL against a real PostgreSQL. Skipped unless TEST_DATABASE_URL is set.

Everything happens in a throwaway schema, so your own tables are not touched.
"""

import os
import uuid
from pathlib import Path

import numpy as np
import psycopg
import pytest
from pgvector.psycopg import register_vector

from helpdesk.adapters.tickets_repo import TicketRepo
from helpdesk.domain.chunk import Chunk
from helpdesk.domain.record import TicketRecord
from helpdesk.ingestion.index import index_chunks
from helpdesk.retrieval.text_search import TextSearch
from helpdesk.retrieval.vector_db import VectorSearch

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


class FakeModel:
    """Two directions only: about money, or about anything else."""

    def vector(self, text):
        vector = np.zeros(384, dtype=np.float32)
        vector[0 if "refund" in text else 1] = 1
        return vector

    def passage_embed(self, texts):
        return [self.vector(t) for t in texts]

    def query_embed(self, text):
        return [self.vector(text)]


@pytest.fixture
def conn():
    schema = f"test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(URL, autocommit=True) as connection:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        connection.execute(f"CREATE SCHEMA {schema}")
        connection.execute(f"SET search_path TO {schema}, public")
        for path in sorted(Path("migrations").glob("*.sql")):
            connection.execute(path.read_text(encoding="utf-8"))
        register_vector(connection)
        try:
            yield connection
        finally:
            connection.execute(f"DROP SCHEMA {schema} CASCADE")


def chunk(number, text):
    return Chunk(
        chunk_id=f"c{number}",
        parent_id=f"KB-{number}",
        source="article",
        title="t",
        text=text,
    )


def test_index_then_search_by_meaning_and_by_words(conn):
    chunks = [chunk(1, "How a refund works"), chunk(2, "Reports load slowly")]

    assert index_chunks(conn, chunks, FakeModel()) == (2, 0)
    assert index_chunks(conn, chunks, FakeModel()) == (0, 0)  # nothing changed

    nearest = VectorSearch(conn, FakeModel(), "article").search("refund please")
    words = TextSearch(conn, "article").search("slow report")
    assert nearest[0][1].parent_id == "KB-1"
    assert [c.parent_id for _, c in words] == ["KB-2"]


def record(status="waiting_customer"):
    return TicketRecord(
        subject="s",
        body="b",
        status=status,
        outcome="auto_sent",
        reason="r",
        team="Billing and Payments",
        priority="low",
        path=["input", "decide"],
        draft_kind="question",
        draft_reply="Which invoice?",
        article_ids=["KB-007"],
        final_reply="Which invoice?",
    )


def test_a_ticket_is_stored_once_and_can_be_followed_up(conn):
    repo = TicketRepo(conn)

    first = repo.add("same", record())
    again = repo.add("same", record())
    updated = repo.follow_up(first.id, record("waiting_review"), "Invoice 55")

    assert again.id == first.id
    assert updated.status == "waiting_review"
    assert [t.id for t in repo.open_tickets()] == [first.id]
    # not waiting for the customer any more, so a second reply changes nothing
    assert repo.follow_up(first.id, record(), "again") is None


def test_each_waiting_ticket_is_claimed_once(conn):
    repo = TicketRepo(conn)
    waiting = record("received")
    saved = repo.add("queued", waiting)

    claimed = repo.claim()

    assert (claimed.id, claimed.attempts) == (saved.id, 1)
    assert repo.claim() is None
    assert repo.finish(saved.id, record()).status == "waiting_customer"
    assert [d.action for d in repo.history(saved.id)] == ["auto_sent"]
    assert repo.recent()[0].id == saved.id


def test_a_reply_reopens_an_answered_ticket_but_not_a_closed_one(conn):
    repo = TicketRepo(conn)
    answered = repo.add("one", record("replied"))
    closed = repo.add("two", record("closed"))

    assert repo.follow_up(answered.id, record("waiting_review"), "and?")
    assert repo.follow_up(closed.id, record("waiting_review"), "and?") is None


def test_tickets_belong_to_the_browser_that_opened_them(conn):
    repo = TicketRepo(conn)
    saved = repo.add("mine", record(), "me")

    repo.follow_up(saved.id, record("waiting_review"), "more")

    assert repo.owned(saved.id, "me").id == saved.id
    assert repo.owned(saved.id, "someone else") is None
    assert [t.id for t in repo.for_customer("me")] == [saved.id]
    assert repo.messages_today() == 2  # the ticket and the reply


def test_a_thank_you_closes_an_answered_ticket(conn):
    repo = TicketRepo(conn)
    saved = repo.add("thanked", record("replied"))

    assert repo.thank(saved.id, "thanks").status == "closed"
    assert repo.thank(saved.id, "thanks") is None
