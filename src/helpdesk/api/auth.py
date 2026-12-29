import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from helpdesk.config import get_settings

API_KEY = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_key(given: str | None = Security(API_KEY)) -> None:
    expected = get_settings().review_api_key
    if expected is None:
        raise HTTPException(503, "REVIEW_API_KEY is not set on the server")
    # compare_digest takes the same time however wrong the guess is
    if not secrets.compare_digest(
        (given or "").encode(), expected.get_secret_value().encode()
    ):
        raise HTTPException(401, "Missing or wrong API key")
