"""Telegram commands and handlers for AI analysis and reply drafting."""

import logging

from pydantic import ValidationError
from telegram import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.ai_service import AIService, AIServiceError
from app.schemas import LetterAnalysis, LetterInput
from app.telegram_format import format_offer_messages, format_reply_draft

logger = logging.getLogger(__name__)

ADD_LETTER_CALLBACK = "add_letter"
PREPARE_REPLY_CALLBACK = "prepare_reply"
REGENERATE_REPLY_CALLBACK = "regenerate_reply"
CANCEL_REGENERATION_CALLBACK = "cancel_reply_regeneration"

DRAFT_IN_PROGRESS_KEY = "draft_in_progress"
DRAFT_REGENERATION_PENDING_KEY = "draft_regeneration_pending"
DRAFT_REQUEST_ATTEMPTED_KEY = "draft_request_attempted"
LAST_DRAFT_KEY = "last_draft"


def _is_allowed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    allowed_user_id = context.application.bot_data["allowed_user_id"]
    return user is not None and user.id == allowed_user_id


def _get_ai_service(context: ContextTypes.DEFAULT_TYPE) -> AIService:
    return context.application.bot_data["ai_service"]


async def _deny_access(update: Update) -> None:
    logger.warning("Rejected Telegram request from an unauthorized user")
    if update.callback_query:
        await update.callback_query.answer("Доступ запрещён.", show_alert=True)
    elif update.effective_message:
        await update.effective_message.reply_text("Доступ к этому боту ограничен.")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show the welcome message and letter input button."""
    if not _is_allowed(update, context):
        await _deny_access(update)
        return

    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("Добавить тестовое письмо", callback_data=ADD_LETTER_CALLBACK)]]
    )
    await update.effective_message.reply_text(
        "CreatorDesk AI готов к анализу.\n\n"
        "Нажмите кнопку и вставьте текст коммерческого предложения. "
        "AI выделит условия, пробелы, риски и вопросы для бренда.",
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
    """Validate and analyze a manually submitted letter."""
    if not _is_allowed(update, context):
        await _deny_access(update)
        return

    if not context.user_data.get("awaiting_letter"):
        await update.effective_message.reply_text(
            "Сначала нажмите «Добавить тестовое письмо» в команде /start."
        )
        return

    try:
        letter = LetterInput(text=update.effective_message.text)
    except ValidationError:
        await update.effective_message.reply_text(
            "Не удалось принять письмо. Проверьте, что текст не пустой "
            "и содержит не более 10 000 символов."
        )
        return

    status_message = await update.effective_message.reply_text(
        "Анализирую условия предложения…"
    )

    try:
        analysis = await _get_ai_service(context).analyze_letter(letter.text)
    except AIServiceError as error:
        await status_message.edit_text(error.user_message)
        return

    context.user_data["awaiting_letter"] = False
    context.user_data["last_letter_text"] = letter.text
    context.user_data["last_analysis"] = analysis
    context.user_data.pop(LAST_DRAFT_KEY, None)
    context.user_data[DRAFT_IN_PROGRESS_KEY] = False
    context.user_data[DRAFT_REGENERATION_PENDING_KEY] = False
    context.user_data[DRAFT_REQUEST_ATTEMPTED_KEY] = False
    await status_message.edit_text("Анализ готов.")

    messages = format_offer_messages(analysis)
    reply_keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("Подготовить ответ", callback_data=PREPARE_REPLY_CALLBACK)]]
    )
    for index, message in enumerate(messages):
        await update.effective_message.reply_text(
            message,
            parse_mode=ParseMode.HTML,
            reply_markup=reply_keyboard if index == len(messages) - 1 else None,
        )


async def prepare_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Generate the first draft or ask before creating another paid variant."""
    if not _is_allowed(update, context):
        await _deny_access(update)
        return

    query = update.callback_query
    if context.user_data.get(DRAFT_IN_PROGRESS_KEY):
        await query.answer(
            "Черновик уже готовится. Подождите.",
            show_alert=True,
        )
        return

    letter_text = context.user_data.get("last_letter_text")
    analysis = context.user_data.get("last_analysis")
    if not letter_text or not isinstance(analysis, LetterAnalysis):
        await query.answer()
        await query.message.reply_text(
            "Нет доступного анализа. Добавьте письмо заново через /start."
        )
        return

    if context.user_data.get(DRAFT_REQUEST_ATTEMPTED_KEY):
        if context.user_data.get(DRAFT_REGENERATION_PENDING_KEY):
            await query.answer("Подтверждение уже показано.")
            return

        context.user_data[DRAFT_REGENERATION_PENDING_KEY] = True
        await query.answer()
        previous_result = (
            "Черновик уже создан."
            if context.user_data.get(LAST_DRAFT_KEY)
            else "Запрос на создание черновика уже выполнялся."
        )
        confirmation_keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "Создать новый вариант",
                        callback_data=REGENERATE_REPLY_CALLBACK,
                    )
                ],
                [
                    InlineKeyboardButton(
                        "Отмена",
                        callback_data=CANCEL_REGENERATION_CALLBACK,
                    )
                ],
            ]
        )
        await query.message.reply_text(
            f"{previous_result} Новый вариант потребует ещё одного "
            "платного AI-запроса. Создать его осознанно?",
            reply_markup=confirmation_keyboard,
        )
        return

    context.user_data[DRAFT_IN_PROGRESS_KEY] = True
    try:
        await query.answer()
    except Exception:
        context.user_data[DRAFT_IN_PROGRESS_KEY] = False
        raise
    await _generate_and_show_draft(query, context, letter_text, analysis)


async def regenerate_reply(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Regenerate only after a one-time explicit confirmation."""
    if not _is_allowed(update, context):
        await _deny_access(update)
        return

    query = update.callback_query
    if context.user_data.get(DRAFT_IN_PROGRESS_KEY):
        await query.answer(
            "Черновик уже готовится. Подождите.",
            show_alert=True,
        )
        return

    if not context.user_data.get(DRAFT_REGENERATION_PENDING_KEY):
        await query.answer(
            "Это подтверждение уже использовано или устарело.",
            show_alert=True,
        )
        return

    letter_text = context.user_data.get("last_letter_text")
    analysis = context.user_data.get("last_analysis")
    if not letter_text or not isinstance(analysis, LetterAnalysis):
        context.user_data[DRAFT_REGENERATION_PENDING_KEY] = False
        await query.answer()
        await query.message.reply_text(
            "Нет доступного анализа. Добавьте письмо заново через /start."
        )
        return

    context.user_data[DRAFT_REGENERATION_PENDING_KEY] = False
    context.user_data[DRAFT_IN_PROGRESS_KEY] = True
    try:
        await query.answer()
        await query.edit_message_reply_markup(reply_markup=None)
    except Exception:
        context.user_data[DRAFT_IN_PROGRESS_KEY] = False
        raise

    await _generate_and_show_draft(query, context, letter_text, analysis)


async def cancel_reply_regeneration(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Cancel regeneration without making an API request."""
    if not _is_allowed(update, context):
        await _deny_access(update)
        return

    query = update.callback_query
    context.user_data[DRAFT_REGENERATION_PENDING_KEY] = False
    await query.answer("Создание нового варианта отменено.")
    await query.edit_message_reply_markup(reply_markup=None)


async def _generate_and_show_draft(
    query: CallbackQuery,
    context: ContextTypes.DEFAULT_TYPE,
    letter_text: str,
    analysis: LetterAnalysis,
) -> None:
    """Run one paid draft request while holding an in-memory lock."""
    context.user_data[DRAFT_IN_PROGRESS_KEY] = True
    context.user_data[DRAFT_REQUEST_ATTEMPTED_KEY] = True
    status_message = await query.message.reply_text("Готовлю безопасный черновик…")
    try:
        draft = await _get_ai_service(context).create_reply_draft(
            letter_text,
            analysis,
        )
    except AIServiceError as error:
        await status_message.edit_text(error.user_message)
        return
    finally:
        context.user_data[DRAFT_IN_PROGRESS_KEY] = False

    context.user_data[LAST_DRAFT_KEY] = draft
    await status_message.edit_text("Черновик готов.")
    await query.message.reply_text(
        format_reply_draft(draft),
        parse_mode=ParseMode.HTML,
    )


def build_handlers() -> list:
    """Return all handlers registered by the application."""
    return [
        CommandHandler("start", start),
        CallbackQueryHandler(request_letter, pattern=f"^{ADD_LETTER_CALLBACK}$"),
        CallbackQueryHandler(prepare_reply, pattern=f"^{PREPARE_REPLY_CALLBACK}$"),
        CallbackQueryHandler(
            regenerate_reply,
            pattern=f"^{REGENERATE_REPLY_CALLBACK}$",
        ),
        CallbackQueryHandler(
            cancel_reply_regeneration,
            pattern=f"^{CANCEL_REGENERATION_CALLBACK}$",
        ),
        MessageHandler(filters.TEXT & ~filters.COMMAND, receive_letter),
    ]
