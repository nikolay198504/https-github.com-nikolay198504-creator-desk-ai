from app.__main__ import build_application
from app.config import Settings


class StubAIService:
    pass


def test_application_uses_unwrapped_tokens_and_ai_service() -> None:
    telegram_token = "123456789:abcdefghijklmnopqrstuvwxyz"
    ai_service = StubAIService()
    settings = Settings(
        telegram_bot_token=telegram_token,
        telegram_allowed_user_id=123456789,
        openai_api_key="sk-test-not-a-real-secret-key",
    )

    application = build_application(settings, ai_service=ai_service)

    assert application.bot.token == telegram_token
    assert application.bot_data["allowed_user_id"] == 123456789
    assert application.bot_data["ai_service"] is ai_service
    assert len(application.handlers[0]) == 4
