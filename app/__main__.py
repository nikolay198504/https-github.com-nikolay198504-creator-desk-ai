"""Local entry point for the CreatorDesk AI Telegram bot."""

import logging

from telegram import Update
from telegram.ext import Application

from app.config import Settings, get_settings
from app.telegram_handlers import build_handlers


def build_application(settings: Settings) -> Application:
    """Build a configured Telegram application without starting the network loop."""
    application = (
        Application.builder()
        .token(settings.telegram_bot_token.get_secret_value())
        .build()
    )
    application.bot_data["allowed_user_id"] = settings.telegram_allowed_user_id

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

    application = build_application(settings)

    logging.getLogger(__name__).info("CreatorDesk AI bot is starting")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
