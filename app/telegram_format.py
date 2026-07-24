"""Safe formatting of CreatorDesk AI Telegram messages."""

from html import escape

from app.schemas import LetterAnalysis, LetterCategory, Priority


CATEGORY_LABELS = {
    LetterCategory.ADVERTISING_OFFER: "Рекламное предложение",
    LetterCategory.COLLABORATION: "Сотрудничество",
    LetterCategory.CLIENT_REQUEST: "Клиентский запрос",
    LetterCategory.INVITATION: "Приглашение",
    LetterCategory.IMPORTANT_MESSAGE: "Важное сообщение",
    LetterCategory.SPAM: "Спам",
}

PRIORITY_LABELS = {
    Priority.HIGH: "Высокий",
    Priority.NORMAL: "Обычный",
    Priority.LOW: "Низкий",
}


def _safe(value: object | None, fallback: str = "Не указано") -> str:
    text = str(value).strip() if value is not None else ""
    return escape(text or fallback)


def _format_budget(analysis: LetterAnalysis) -> str:
    if analysis.budget is None:
        return "Не указан"
    if analysis.budget.raw_text:
        return _safe(analysis.budget.raw_text)
    if analysis.budget.amount is None:
        return "Не указан"

    amount = f"{analysis.budget.amount:,.2f}".rstrip("0").rstrip(".")
    amount = amount.replace(",", " ")
    currency = f" {_safe(analysis.budget.currency)}" if analysis.budget.currency else ""
    return f"{amount}{currency}"


def format_offer_card(analysis: LetterAnalysis, *, demo: bool = False) -> str:
    """Render a validated analysis as escaped Telegram HTML."""
    heading = "🧪 <b>Тестовая карточка</b>" if demo else "🔥 <b>Новое предложение</b>"
    requirements = (
        "\n".join(f"• {_safe(item)}" for item in analysis.requirements)
        if analysis.requirements
        else "Не указаны"
    )

    return "\n\n".join(
        [
            heading,
            f"<b>Категория:</b> {_safe(CATEGORY_LABELS[analysis.category])}",
            f"<b>Компания:</b> {_safe(analysis.company)}",
            f"<b>Контакт:</b> {_safe(analysis.sender_name)}",
            f"<b>Email:</b> {_safe(analysis.sender_email)}",
            f"<b>Бюджет:</b> {_format_budget(analysis)}",
            f"<b>Срок:</b> {_safe(analysis.deadline)}",
            f"<b>Формат:</b> {_safe(analysis.collaboration_format)}",
            f"<b>Приоритет:</b> {_safe(PRIORITY_LABELS[analysis.priority])}",
            f"<b>Кратко:</b>\n{_safe(analysis.summary)}",
            f"<b>Требования:</b>\n{requirements}",
            f"<b>Следующий шаг:</b>\n{_safe(analysis.next_step)}",
            "<i>Это демонстрационная карточка без AI-анализа.</i>" if demo else "",
        ]
    ).strip()

