"""Telegram commands and message handlers for stage 1."""

import logging

from pydantic import ValidationError
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.schemas import LetterInput, build_demo_analysis
from app.telegram_format import format_offer_card

logger = logging.getLogger(__name__)

ADD_LETTER_CALLBACK = "add_letter"


def _is_allowed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    allowed_user_id = context.application.bot_data["allowed_user_id"]
    return user is not None and user.id == allowed_user_id


async def _deny_access(update: Update) -> None:
    logger.warning("Rejected Telegram request from an unauthorized user")
    if update.callback_query:
        await update.callback_query.answer("Доступ запрещён.", show_alert=True)
    elif update.effective_message:
        await update.effective_message.reply_text("Доступ к этому боту ограничен.")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show the stage-1 welcome message."""
    if not _is_allowed(update, context):
        await _deny_access(update)
        return

    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("Добавить тестовое письмо", callback_data=ADD_LETTER_CALLBACK)]]
    )
    await update.effective_message.reply_text(
        "CreatorDesk AI готов к тестированию.\n\n"
        "Нажмите кнопку и вставьте текст письма. На этом этапе бот покажет "
        "демонстрационную карточку без обращения к AI.",
        reply_markup=keyboard,
    )


async def request_letter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Switch the current chat into letter input mode."""
    if not _is_allowed(update, context):
        await _deny_access(update)
        return

    query = update.callback_query
    await query.answer()
    context.user_data["awaiting_letter"] = True
    await query.message.reply_text(
        "Вставьте текст тестового письма одним сообщением.\n"
        "Максимальная длина — 10 000 символов."
    )


async def receive_letter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Validate a manually submitted letter and return a demo card."""
    if not _is_allowed(update, context):
        await _deny_access(update)
        return

    if not context.user_data.get("awaiting_letter"):
        await update.effective_message.reply_text(
            "Сначала нажмите «Добавить тестовое письмо» в команде /start."
        )
        return

    try:
        LetterInput(text=update.effective_message.text)
    except ValidationError:
        await update.effective_message.reply_text(
            "Не удалось принять письмо. Проверьте, что текст не пустой "
            "и содержит не более 10 000 символов."
        )
        return

    context.user_data["awaiting_letter"] = False
    card = format_offer_card(build_demo_analysis(), demo=True)
    await update.effective_message.reply_text(card, parse_mode=ParseMode.HTML)


def build_handlers() -> list:
    """Return all handlers registered by the stage-1 application."""
    return [
        CommandHandler("start", start),
        CallbackQueryHandler(request_letter, pattern=f"^{ADD_LETTER_CALLBACK}$"),
        MessageHandler(filters.TEXT & ~filters.COMMAND, receive_letter),
    ]

