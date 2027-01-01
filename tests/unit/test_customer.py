import uuid

import pytest
from test_api import KEY, api  # noqa: F401  (api is a fixture)

from helpdesk.api.routes_customer import everyone, per_browser
from helpdesk.config import get_settings

CODE = "demo-code-for-tests"


def browser():
    return {"X-Demo-Code": CODE, "X-Customer-Id": str(uuid.uuid4())}


@pytest.fixture
def shop(api, monkeypatch):  # noqa: F811
    monkeypatch.setenv("DEMO_CODE", CODE)
    monkeypatch.setenv("DAILY_MESSAGE_LIMIT", "50")
    monkeypatch.setenv("API_DOCS", "false")
    get_settings.cache_clear()
    per_browser.calls.clear()
    everyone.calls.clear()
    return api


def send(shop, who, text="I was charged twice"):
    return shop.post("/customer/api/tickets", json={"body": text}, headers=who)


def test_a_customer_sees_only_their_own_tickets(shop):
    me, other = browser(), browser()
    mine = send(shop, me).json()
    theirs = send(shop, other).json()  # same words, a separate ticket

    assert mine["id"] != theirs["id"]
    listed = shop.get("/customer/api/tickets", headers=me).json()
    assert [t["id"] for t in listed] == [mine["id"]]
    url = f"/customer/api/tickets/{theirs['id']}"
    assert shop.get(url, headers=me).status_code == 404
    reply = shop.post(f"{url}/reply", json={"body": "x"}, headers=me)
    assert reply.status_code == 404


def test_nothing_internal_and_no_unapproved_draft_reaches_the_customer(shop):
    me = browser()
    ticket = send(shop, me).json()  # the draft is waiting for an agent

    assert set(ticket) == {"id", "state", "preview", "created_at", "messages"}
    assert ticket["state"] == "waiting"
    assert [m["sender"] for m in ticket["messages"]] == ["you"]


def test_the_demo_code_and_a_customer_id_are_required(shop, monkeypatch):
    assert send(shop, browser() | {"X-Demo-Code": "wrong"}).status_code == 401
    assert send(shop, {"X-Demo-Code": CODE}).status_code == 400
    # the demo code does not open the agent's side
    assert shop.get("/tickets", headers=browser()).status_code == 401

    monkeypatch.setenv("DEMO_CODE", "short")
    get_settings.cache_clear()
    assert send(shop, browser()).status_code == 503


def test_the_daily_limit_stops_new_messages(shop, monkeypatch):
    monkeypatch.setenv("DAILY_MESSAGE_LIMIT", "1")
    get_settings.cache_clear()

    assert send(shop, browser()).status_code == 200
    assert send(shop, browser()).status_code == 429


def test_one_browser_is_slowed_down(shop):
    me = browser()
    codes = [send(shop, me, f"message {n}").status_code for n in range(6)]

    assert codes == [200] * 5 + [429]


def test_docs_are_hidden_large_bodies_refused_and_headers_set(shop):
    assert shop.get("/docs").status_code == 404
    assert shop.get("/openapi.json").status_code == 404
    assert send(shop, browser(), "x" * 50_000).status_code == 413
    assert shop.get("/health").headers["X-Frame-Options"] == "DENY"


def test_guessing_is_blocked_even_if_the_attacker_fakes_addresses(shop):
    wrong = {"X-Demo-Code": "wrong", "X-Customer-Id": str(uuid.uuid4())}

    def guess(fake, headers=wrong):
        via = {"X-Forwarded-For": f"{fake}, 203.0.113.9"}  # last one is real
        return shop.get("/customer/api/tickets", headers=headers | via).status_code

    assert [guess(f"10.0.0.{n}") for n in range(11)] == [401] * 10 + [429]
    assert guess("10.0.0.99", browser()) == 429  # blocked, even with the code
    assert shop.get("/customer/api/tickets", headers=browser()).status_code == 200
