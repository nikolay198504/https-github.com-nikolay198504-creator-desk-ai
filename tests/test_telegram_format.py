from app.schemas import ReplyDraft
from app.telegram_format import (
    TELEGRAM_SAFE_LENGTH,
    format_offer_messages,
    format_reply_draft,
    split_telegram_html,
)
from tests.factories import make_analysis


def test_offer_messages_contain_decision_support_fields() -> None:
    messages = format_offer_messages(make_analysis())
    combined = "\n".join(messages)

    assert "Fashion Brand" in combined
    assert "80 000 рублей" in combined
    assert "Не указано или требует уточнения" in combined
    assert "Неясные условия оплаты" in combined
    assert "Вопросы бренду" in combined
    assert "Подробные условия" in combined


def test_offer_messages_escape_untrusted_html() -> None:
    analysis = make_analysis()
    data = analysis.model_dump()
    data["summary"] = "<script>bad</script>"
    escaped_analysis = type(analysis).model_validate(data)

    combined = "\n".join(format_offer_messages(escaped_analysis))

    assert "<script>" not in combined
    assert "&lt;script&gt;bad&lt;/script&gt;" in combined


def test_message_split_respects_safe_limit() -> None:
    paragraphs = ["A" * 2_000, "B" * 2_000, "C" * 1_000]

    messages = split_telegram_html(paragraphs)

    assert len(messages) == 2
    assert all(len(message) <= TELEGRAM_SAFE_LENGTH for message in messages)


def test_reply_draft_is_marked_as_not_sent() -> None:
    message = format_reply_draft(
        ReplyDraft(text="Спасибо за предложение. Уточните условия оплаты.")
    )

    assert "Черновик ответа" in message
    assert "Сообщение не отправлено" in message


def test_reply_draft_escapes_html() -> None:
    message = format_reply_draft(ReplyDraft(text="<b>Подтверждаем</b>"))

    assert "&lt;b&gt;Подтверждаем&lt;/b&gt;" in message

