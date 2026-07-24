from app.__main__ import build_application
from app.config import Settings


def test_application_uses_unwrapped_telegram_token() -> None:
    token = "123456789:abcdefghijklmnopqrstuvwxyz"
    settings = Settings(
        telegram_bot_token=token,
        telegram_allowed_user_id=123456789,
    )

    application = build_application(settings)

    assert application.bot.token == token
    assert application.bot_data["allowed_user_id"] == 123456789
    assert len(application.handlers[0]) == 3
