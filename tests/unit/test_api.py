import pytest
from fastapi.testclient import TestClient

from helpdesk.api.dependencies import get_repo, get_workflow
from helpdesk.api.limits import RateLimit
from helpdesk.api.main import app
from helpdesk.api.routes_tickets import limit
from helpdesk.config import get_settings
from helpdesk.domain.draft import Draft
from helpdesk.domain.record import OPEN

KEY = {"X-API-Key": "test-key"}


class MemoryRepo:
    """Behaves like the database, in a dictionary."""

    def __init__(self):
        self.rows, self.fingerprints = {}, {}

    def find(self, fingerprint):
        return self.fingerprints.get(fingerprint)

    def get(self, ticket_id):
        return self.rows.get(ticket_id)

    def add(self, fingerprint, record):
        record.id = len(self.rows) + 1
        self.rows[record.id] = self.fingerprints[fingerprint] = record
        return record

    def open_tickets(self):
        return [r for r in self.rows.values() if r.status in OPEN]

    def close(self, ticket_id, status, reply, team, action):
        row = self.rows[ticket_id]
        row.status, row.final_reply, row.team = status, reply, team or row.team
        self.last_action = action
        return row

    def follow_up(self, ticket_id, record, reply):
        record.id = ticket_id
        self.rows[ticket_id] = record
        return record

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
    get_settings.cache_clear()
    limit.calls.clear()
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
