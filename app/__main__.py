"""Local entry point for the CreatorDesk AI Telegram bot."""

import logging

from openai import AsyncOpenAI
from telegram import Update
from telegram.ext import Application

from app.ai_service import AIService
from app.config import Settings, get_settings
from app.telegram_handlers import build_handlers


def build_ai_service(settings: Settings) -> AIService:
    """Create the OpenAI client with bounded retries and timeout."""
    client = AsyncOpenAI(
        api_key=settings.openai_api_key.get_secret_value(),
        max_retries=1,
        timeout=30.0,
    )
    return AIService(client=client, model=settings.openai_model)


def build_application(
    settings: Settings,
    ai_service: AIService | None = None,
) -> Application:
    """Build a configured Telegram application without starting the network loop."""
    application = (
        Application.builder()
        .token(settings.telegram_bot_token.get_secret_value())
        .build()
    )
    application.bot_data["allowed_user_id"] = settings.telegram_allowed_user_id
    application.bot_data["ai_service"] = ai_service or build_ai_service(settings)

    for handler in build_handlers():
        application.add_handler(handler)

    return application


def main() -> None:
    """Build and run the Telegram bot using long polling."""
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    application = build_application(settings)

    logging.getLogger(__name__).info("CreatorDesk AI bot is starting")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
