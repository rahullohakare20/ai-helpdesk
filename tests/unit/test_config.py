import pytest
from pydantic import ValidationError

from helpdesk.config import Settings


def test_missing_api_key_is_rejected(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
        
def test_empty_api_key_is_rejected(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)

def test_secret_is_hidden_when_printed(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")

    settings = Settings(_env_file=None)

    assert "not-a-real-key" not in repr(settings)
    assert settings.gemini_api_key.get_secret_value() == "not-a-real-key"