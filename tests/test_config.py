import pytest
from pydantic import ValidationError

from app.config import Settings


def test_settings_accept_valid_environment_values() -> None:
    settings = Settings(
        telegram_bot_token="123456789:abcdefghijklmnopqrstuvwxyz",
        telegram_allowed_user_id=123456789,
    )

    assert settings.telegram_bot_token.get_secret_value().startswith("123456789:")
    assert settings.telegram_allowed_user_id == 123456789
    assert settings.log_level == "INFO"


def test_settings_reject_invalid_user_id() -> None:
    with pytest.raises(ValidationError):
        Settings(
            telegram_bot_token="123456789:abcdefghijklmnopqrstuvwxyz",
            telegram_allowed_user_id=0,
        )


def test_secret_token_is_masked() -> None:
    settings = Settings(
        telegram_bot_token="123456789:abcdefghijklmnopqrstuvwxyz",
        telegram_allowed_user_id=123456789,
    )

    assert "abcdefghijklmnopqrstuvwxyz" not in repr(settings)

