from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.ai_service import AIInvalidResponseError
from app.schemas import ReplyDraft
from app.telegram_handlers import _is_allowed, prepare_reply, receive_letter
from tests.factories import make_analysis


def _context_with_allowed_user(user_id: int) -> SimpleNamespace:
    return SimpleNamespace(
        application=SimpleNamespace(bot_data={"allowed_user_id": user_id})
    )


def test_allowed_user_can_access_bot() -> None:
    update = SimpleNamespace(effective_user=SimpleNamespace(id=123))

    assert _is_allowed(update, _context_with_allowed_user(123)) is True


def test_different_user_cannot_access_bot() -> None:
    update = SimpleNamespace(effective_user=SimpleNamespace(id=456))

    assert _is_allowed(update, _context_with_allowed_user(123)) is False


def test_update_without_user_cannot_access_bot() -> None:
    update = SimpleNamespace(effective_user=None)

    assert _is_allowed(update, _context_with_allowed_user(123)) is False


class StubAIService:
    def __init__(self) -> None:
        self.analyze_letter = AsyncMock(return_value=make_analysis())
        self.create_reply_draft = AsyncMock(
            return_value=ReplyDraft(
                text="Спасибо за предложение. Уточните, пожалуйста, условия оплаты."
            )
        )


def _handler_context(ai_service: object) -> SimpleNamespace:
    return SimpleNamespace(
        application=SimpleNamespace(
            bot_data={"allowed_user_id": 123, "ai_service": ai_service}
        ),
        user_data={"awaiting_letter": True},
    )


@pytest.mark.asyncio
async def test_receive_letter_analyzes_and_keeps_result_in_memory() -> None:
    status_message = SimpleNamespace(edit_text=AsyncMock())
    message = SimpleNamespace(
        text="Предлагаем рекламную интеграцию.",
        reply_text=AsyncMock(side_effect=[status_message, None, None]),
    )
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123),
        effective_message=message,
        callback_query=None,
    )
    ai_service = StubAIService()
    context = _handler_context(ai_service)

    await receive_letter(update, context)

    ai_service.analyze_letter.assert_awaited_once_with(
        "Предлагаем рекламную интеграцию."
    )
    assert context.user_data["awaiting_letter"] is False
    assert context.user_data["last_letter_text"] == (
        "Предлагаем рекламную интеграцию."
    )
    assert context.user_data["last_analysis"].contact.brand_name == "Fashion Brand"
    status_message.edit_text.assert_awaited_once_with("Анализ готов.")
    assert message.reply_text.await_count == 3


@pytest.mark.asyncio
async def test_receive_letter_shows_safe_ai_error() -> None:
    status_message = SimpleNamespace(edit_text=AsyncMock())
    message = SimpleNamespace(
        text="Письмо",
        reply_text=AsyncMock(return_value=status_message),
    )
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123),
        effective_message=message,
        callback_query=None,
    )
    ai_service = StubAIService()
    ai_service.analyze_letter.side_effect = AIInvalidResponseError()
    context = _handler_context(ai_service)

    await receive_letter(update, context)

    status_message.edit_text.assert_awaited_once_with(
        AIInvalidResponseError.user_message
    )
    assert context.user_data["awaiting_letter"] is True
    assert "last_analysis" not in context.user_data


@pytest.mark.asyncio
async def test_prepare_reply_only_displays_draft() -> None:
    status_message = SimpleNamespace(edit_text=AsyncMock())
    query_message = SimpleNamespace(
        reply_text=AsyncMock(side_effect=[status_message, None])
    )
    query = SimpleNamespace(answer=AsyncMock(), message=query_message)
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123),
        effective_message=query_message,
        callback_query=query,
    )
    ai_service = StubAIService()
    context = _handler_context(ai_service)
    context.user_data.update(
        {
            "last_letter_text": "Письмо",
            "last_analysis": make_analysis(),
        }
    )

    await prepare_reply(update, context)

    ai_service.create_reply_draft.assert_awaited_once()
    status_message.edit_text.assert_awaited_once_with("Черновик готов.")
    rendered_message = query_message.reply_text.await_args_list[1].args[0]
    assert "Сообщение не отправлено" in rendered_message
