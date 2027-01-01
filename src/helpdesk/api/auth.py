import secrets
import uuid

from fastapi import Header, HTTPException, Request, Security
from fastapi.security import APIKeyHeader

from helpdesk.api.limits import RateLimit, client_ip
from helpdesk.config import get_settings

API_KEY = APIKeyHeader(name="X-API-Key", auto_error=False)


# 10 wrong keys or codes from one address, then it waits 10 minutes
wrong_guesses = RateLimit(limit=10, seconds=600)


def check_secret(request: Request, given: str | None, expected: str, error: str):
    caller = client_ip(request)
    if wrong_guesses.full(caller):
        raise HTTPException(429, "Too many wrong attempts, try again later")
    # compare_digest takes the same time however wrong the guess is
    if not secrets.compare_digest((given or "").encode(), expected.encode()):
        wrong_guesses.allow(caller)
        raise HTTPException(401, error)


def require_key(request: Request, given: str | None = Security(API_KEY)) -> None:
    expected = get_settings().review_api_key
    if expected is None:
        raise HTTPException(503, "REVIEW_API_KEY is not set on the server")
    check_secret(
        request, given, expected.get_secret_value(), "Missing or wrong API key"
    )


DEMO_CODE = APIKeyHeader(name="X-Demo-Code", auto_error=False)
MIN_CODE = 12  # long enough that guessing it is hopeless


def require_customer(
    request: Request,
    given: str | None = Security(DEMO_CODE),
    x_customer_id: str = Header(default=""),
) -> str:
    """The demo code lets you in; the browser's random ID says which tickets."""
    expected = get_settings().demo_code
    if expected is None or len(expected.get_secret_value()) < MIN_CODE:
        raise HTTPException(503, "The customer screen is switched off")
    check_secret(request, given, expected.get_secret_value(), "Wrong demo code")
    try:
        return str(uuid.UUID(x_customer_id))
    except ValueError:
        raise HTTPException(400, "Missing customer ID") from None
