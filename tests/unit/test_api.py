import pytest
from fastapi.testclient import TestClient

from helpdesk.api.auth import wrong_guesses
from helpdesk.api.dependencies import get_repo, get_workflow
from helpdesk.api.limits import RateLimit
from helpdesk.api.main import app
from helpdesk.api.routes_tickets import limit
from helpdesk.config import get_settings
from helpdesk.domain.draft import Draft
from helpdesk.domain.record import OPEN, Decision
from helpdesk.worker import process_one

KEY = {"X-API-Key": "test-key"}


class MemoryRepo:
    """Behaves like the database, in a dictionary."""

    def __init__(self):
        self.rows, self.fingerprints, self.log = {}, {}, []
        self.owners = {}

    def find(self, fingerprint):
        return self.fingerprints.get(fingerprint)

    def get(self, ticket_id):
        return self.rows.get(ticket_id)

    def add(self, fingerprint, record, customer_id=None):
        record.id = len(self.rows) + 1
        self.rows[record.id] = self.fingerprints[fingerprint] = record
        self.owners[record.id] = customer_id
        if record.outcome == "auto_sent":
            sent = Decision(action="auto_sent", reply=record.final_reply)
            self.log.append((record.id, sent))
        return record

    def owned(self, ticket_id, customer_id):
        if self.owners.get(ticket_id) != customer_id:
            return None
        return self.rows[ticket_id]

    def for_customer(self, customer_id):
        return [r for i, r in self.rows.items() if self.owners[i] == customer_id]

    def ai_share(self):
        sent = {i for i, d in self.log if d.action == "auto_sent"}
        return len(sent), len(self.rows)

    def messages_today(self):
        replies = [d for _, d in self.log if d.action == "customer_replied"]
        return len(self.rows) + len(replies)

    def open_tickets(self):
        return [r for r in self.rows.values() if r.status in OPEN]

    def close(self, ticket_id, status, reply, team, action):
        row = self.rows[ticket_id]
        row.status, row.final_reply, row.team = status, reply, team or row.team
        self.last_action = action
        return row

    def recent(self):
        return list(reversed(self.rows.values()))

    def history(self, ticket_id):
        return [d for i, d in self.log if i == ticket_id]

    def claim(self):
        for row in self.rows.values():
            if row.status == "received":
                row.status, row.attempts = "processing", row.attempts + 1
                return row
        return None

    def finish(self, ticket_id, record):
        record.id = ticket_id
        self.rows[ticket_id] = record
        return record

    def has_customer_reply(self, ticket_id):
        return any(d.action == "customer_replied" for d in self.history(ticket_id))

    def dismiss(self, ticket_id, note):
        row = self.rows[ticket_id]
        if row.status not in OPEN:
            return None
        row.status = "closed"
        self.log.append((ticket_id, Decision(action="closed", note=note)))
        return row

    def follow_up(self, ticket_id, record, reply):
        self.log.append((ticket_id, Decision(action="customer_replied", reply=reply)))
        record.id = ticket_id
        self.rows[ticket_id] = record
        return record

    def thank(self, ticket_id, reply):
        row = self.rows[ticket_id]
        row.status = "closed"
        self.log.append((ticket_id, Decision(action="customer_replied", reply=reply)))
        return row

    def reject(self, ticket_id, note):
        row = self.rows[ticket_id]
        if row.status != "waiting_review":
            return None
        row.status = "needs_reply"
        return row


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("REVIEW_API_KEY", "test-key")
    monkeypatch.setenv("PROCESSING", "inline")
    get_settings.cache_clear()
    limit.calls.clear()
    wrong_guesses.calls.clear()
    repo, calls = MemoryRepo(), []

    def workflow(subject, body):
        calls.append(body)
        draft = Draft(kind="question", reply="Which invoice?", article_ids=["KB-007"])
        return {"outcome": "review", "reason": "r", "draft": draft, "path": []}

    app.dependency_overrides[get_repo] = lambda: repo
    app.dependency_overrides[get_workflow] = lambda: workflow
    client = TestClient(app)
    client.repo, client.calls = repo, calls
    yield client
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def submit(api, body="charged twice"):
    return api.post("/tickets", json={"body": body}, headers=KEY)


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}])
def test_no_key_no_access(api, headers):
    assert api.get("/reviews", headers=headers).status_code == 401


def test_personal_data_is_not_stored(api):
    assert submit(api, "mail sam@example.com").json()["body"] == "mail [EMAIL]"


def test_the_same_ticket_is_processed_once(api):
    first, second = submit(api), submit(api)

    assert first.json()["id"] == second.json()["id"]
    assert len(api.calls) == 1


def test_approving_the_draft_sends_it_once(api):
    submit(api)

    first = api.post("/reviews/1/approve", json={}, headers=KEY)
    again = api.post("/reviews/1/approve", json={}, headers=KEY)

    assert first.json()["final_reply"] == "Which invoice?"
    assert first.json()["status"] == "waiting_customer"
    assert api.repo.last_action == "approved"
    assert again.status_code == 409


def test_an_edited_reply_is_recorded_as_edited(api):
    submit(api)

    api.post("/reviews/1/approve", json={"reply": "Better text"}, headers=KEY)

    assert api.repo.last_action == "edited"


def test_a_rejected_draft_cannot_be_sent_afterwards(api):
    submit(api)
    api.post("/reviews/1/reject", json={"note": "wrong tone"}, headers=KEY)

    response = api.post("/reviews/1/approve", json={}, headers=KEY)

    assert response.status_code == 422


def test_an_unknown_ticket_is_not_found(api):
    assert api.get("/reviews/99", headers=KEY).status_code == 404


def test_the_rate_limit_frees_up_after_the_window():
    now = [0.0]
    rate = RateLimit(limit=2, seconds=60, clock=lambda: now[0])

    assert [rate.allow("a") for _ in range(3)] == [True, True, False]
    now[0] = 61
    assert rate.allow("a")


def test_a_customer_reply_is_processed_and_goes_to_a_person(api):
    submit(api)
    api.post("/reviews/1/approve", json={}, headers=KEY)

    response = api.post(
        "/tickets/1/reply", json={"body": "Invoice 55, a@b.com"}, headers=KEY
    )

    assert response.json()["status"] == "waiting_review"
    assert "Customer replied: Invoice 55, [EMAIL]" in response.json()["body"]


def test_a_reply_is_refused_when_we_are_not_waiting(api):
    submit(api)

    response = api.post("/tickets/1/reply", json={"body": "hello"}, headers=KEY)

    assert response.status_code == 409


@pytest.fixture
def background(api, monkeypatch):
    monkeypatch.setenv("PROCESSING", "worker")
    get_settings.cache_clear()
    return api


def auto(subject, body):
    draft = Draft(kind="question", reply="Which invoice?", article_ids=["KB-007"])
    return {"outcome": "auto_sent", "reason": "r", "draft": draft, "path": []}


def test_in_worker_mode_the_customer_does_not_wait_for_the_ai(background):
    response = submit(background)

    assert response.json()["status"] == "received"
    assert background.calls == []

    assert process_one(background.repo, auto) is True
    assert background.get("/tickets/1", headers=KEY).json()["status"] == (
        "waiting_customer"
    )
    assert process_one(background.repo, auto) is False


def test_the_worker_never_auto_sends_after_a_customer_reply(background):
    submit(background)
    process_one(background.repo, auto)

    background.post("/tickets/1/reply", json={"body": "55"}, headers=KEY)
    process_one(background.repo, auto)

    assert background.repo.get(1).status == "waiting_review"


def test_the_worker_gives_up_on_a_ticket_that_keeps_failing(background):
    submit(background)
    background.repo.get(1).attempts = 3

    process_one(background.repo, auto)

    assert background.repo.get(1).status == "needs_reply"


def test_a_junk_ticket_can_be_closed_without_a_reply(api):
    submit(api, "string")

    closed = api.post("/reviews/1/close", json={"note": "test junk"}, headers=KEY)

    assert closed.json()["status"] == "closed"
    assert api.get("/reviews", headers=KEY).json() == []
    assert api.get("/tickets/1/history", headers=KEY).json()[0]["action"] == "closed"


@pytest.mark.parametrize("path", ["/tickets", "/tickets/1", "/tickets/1/history"])
def test_ticket_lists_need_the_key(api, path):
    assert api.get(path).status_code == 401


def test_the_customer_can_write_back_after_an_answer(api):
    submit(api)
    api.post("/reviews/1/approve", json={}, headers=KEY)
    api.repo.get(1).status = "replied"

    again = api.post("/tickets/1/reply", json={"body": "still wrong"}, headers=KEY)

    assert again.json()["status"] == "waiting_review"


def test_the_share_of_tickets_the_ai_sent(api):
    api.post("/tickets", json={"body": "I was charged twice"}, headers=KEY)

    share = api.get("/tickets/ai-share", headers=KEY).json()

    assert share == {"sent_by_ai": 0, "total": 1}
