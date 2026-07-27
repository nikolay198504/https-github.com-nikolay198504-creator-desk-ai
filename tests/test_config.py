import pytest
from pydantic import ValidationError

from app.config import Settings


def make_settings(**overrides: object) -> Settings:
    values = {
        "telegram_bot_token": "123456789:abcdefghijklmnopqrstuvwxyz",
        "telegram_allowed_user_id": 123456789,
        "openai_api_key": "sk-test-not-a-real-secret-key",
    }
    values.update(overrides)
    return Settings(**values)


def test_settings_accept_valid_environment_values() -> None:
    settings = make_settings()

    assert settings.telegram_allowed_user_id == 123456789
    assert settings.openai_model == "gpt-4o-mini"
    assert settings.log_level == "INFO"


def test_settings_reject_invalid_user_id() -> None:
    with pytest.raises(ValidationError):
        make_settings(telegram_allowed_user_id=0)


def test_secret_values_are_masked() -> None:
    settings = make_settings()

    representation = repr(settings)
    assert "abcdefghijklmnopqrstuvwxyz" not in representation
    assert "sk-test-not-a-real-secret-key" not in representation

