"""Safe Telegram formatting for decision cards and reply drafts."""

from decimal import Decimal
from html import escape

from app.schemas import (
    LetterAnalysis,
    LetterCategory,
    Priority,
    RecommendedAction,
    ReplyDraft,
    RiskSeverity,
    RiskType,
)

TELEGRAM_SAFE_LENGTH = 3_800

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

RISK_SEVERITY_LABELS = {
    RiskSeverity.HIGH: "высокий",
    RiskSeverity.MEDIUM: "средний",
    RiskSeverity.LOW: "низкий",
}

RISK_TYPE_LABELS = {
    RiskType.UNCLEAR_PAYMENT: "Неясные условия оплаты",
    RiskType.BROAD_USAGE_RIGHTS: "Широкие права на контент",
    RiskType.PERPETUAL_USAGE_RIGHTS: "Бессрочные права на контент",
    RiskType.EXCLUSIVITY: "Эксклюзивность",
    RiskType.TIGHT_DEADLINE: "Сжатый срок",
    RiskType.UNCLEAR_DELIVERABLES: "Неясный объём материалов",
    RiskType.UNUSUAL_REQUEST: "Необычное требование",
    RiskType.OTHER: "Другое",
}

ACTION_LABELS = {
    RecommendedAction.REQUEST_DETAILS: "Запросить недостающие условия",
    RecommendedAction.REVIEW_OFFER: "Проверить предложение",
    RecommendedAction.RESPOND_WITHOUT_COMMITMENT: "Ответить без принятия обязательств",
    RecommendedAction.IGNORE_SPAM: "Не отвечать на спам",
}


def _safe(
    value: object | None,
    fallback: str = "Не указано",
    *,
    max_length: int = 1_500,
) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        return fallback
    if len(text) > max_length:
        text = f"{text[: max_length - 1]}…"
    return escape(text)


def _format_list(
    items: list[str],
    *,
    empty_text: str = "Не указаны",
    numbered: bool = False,
) -> str:
    if not items:
        return empty_text

    lines: list[str] = []
    for index, item in enumerate(items[:20], start=1):
        prefix = f"{index}." if numbered else "•"
        lines.append(f"{prefix} {_safe(item, max_length=500)}")
    return "\n".join(lines)


def _format_number(value: Decimal) -> str:
    if value == value.to_integral_value():
        return f"{int(value):,}".replace(",", " ")
    return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", " ")


def _format_budget(analysis: LetterAnalysis) -> str:
    budget = analysis.budget
    if budget.raw_text:
        return _safe(budget.raw_text, max_length=300)
    if budget.amount_min is None and budget.amount_max is None:
        return "Не указан"

    currency = f" {_safe(budget.currency)}" if budget.currency else ""
    if (
        budget.amount_min is not None
        and budget.amount_max is not None
        and budget.amount_min != budget.amount_max
    ):
        return (
            f"{_format_number(budget.amount_min)}–"
            f"{_format_number(budget.amount_max)}{currency}"
        )

    amount = budget.amount_min if budget.amount_min is not None else budget.amount_max
    return f"{_format_number(amount)}{currency}"


def _format_deadline(analysis: LetterAnalysis) -> str:
    deadlines = analysis.deadlines
    values = [
        value
        for value in (deadlines.response_deadline, deadlines.publication_deadline)
        if value
    ]
    return _safe("; ".join(values) if values else None)


def _format_risks(analysis: LetterAnalysis) -> list[str]:
    if not analysis.risk_flags:
        return ["<b>Риск-флаги:</b>\nНе выявлены по тексту письма."]

    paragraphs = ["<b>⚠️ Риск-флаги:</b>"]
    for risk in analysis.risk_flags[:10]:
        paragraphs.append(
            f"• <b>{_safe(RISK_TYPE_LABELS[risk.type])}</b> "
            f"({_safe(RISK_SEVERITY_LABELS[risk.severity])})\n"
            f"{_safe(risk.description, max_length=700)}\n"
            f"<i>Основание: {_safe(risk.evidence, max_length=700)}</i>"
        )
    return paragraphs


def split_telegram_html(paragraphs: list[str]) -> list[str]:
    """Split complete HTML paragraphs below Telegram's message limit."""
    messages: list[str] = []
    current = ""

    for paragraph in (item for item in paragraphs if item):
        candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
        if len(candidate) <= TELEGRAM_SAFE_LENGTH:
            current = candidate
            continue

        if current:
            messages.append(current)
        current = paragraph

    if current:
        messages.append(current)

    return messages


def format_offer_messages(analysis: LetterAnalysis) -> list[str]:
    """Render the decision card and detailed conditions as safe HTML messages."""
    decision_paragraphs = [
        "🔥 <b>Разбор предложения</b>",
        f"<b>Категория:</b> {_safe(CATEGORY_LABELS[analysis.category])}",
        f"<b>Кратко:</b>\n{_safe(analysis.summary)}",
        (
            f"<b>Бренд:</b> {_safe(analysis.contact.brand_name)}\n"
            f"<b>Контакт:</b> {_safe(analysis.contact.contact_name)}\n"
            f"<b>Email:</b> {_safe(analysis.contact.email)}"
        ),
        f"<b>Бюджет:</b> {_format_budget(analysis)}",
        (
            f"<b>Формат:</b> "
            f"{_safe(analysis.deliverables.collaboration_format)}\n"
            f"<b>Дедлайн:</b> {_format_deadline(analysis)}"
        ),
        (
            f"<b>Приоритет:</b> {_safe(PRIORITY_LABELS[analysis.priority])}\n"
            f"<i>{_safe(analysis.priority_reason, max_length=700)}</i>"
        ),
        (
            "<b>Не указано или требует уточнения:</b>\n"
            f"{_format_list(analysis.missing_conditions, empty_text='Существенные пробелы не обнаружены.')}"
        ),
        *_format_risks(analysis),
        (
            f"<b>Рекомендуемый шаг:</b> "
            f"{_safe(ACTION_LABELS[analysis.recommended_next_step.action])}\n"
            f"{_safe(analysis.recommended_next_step.explanation, max_length=700)}"
        ),
        (
            "<b>Вопросы бренду:</b>\n"
            f"{_format_list(analysis.clarifying_questions, empty_text='Нет.', numbered=True)}"
        ),
        "<i>AI помогает проверить условия, но окончательное решение принимает пользователь.</i>",
    ]

    detail_paragraphs = [
        "📋 <b>Подробные условия</b>",
        (
            "<b>Материалы:</b>\n"
            f"{_format_list(analysis.deliverables.materials)}"
        ),
        f"<b>Условия оплаты:</b>\n{_safe(analysis.payment_terms.details)}",
        (
            f"<b>Эксклюзивность:</b> "
            f"{'Упомянута' if analysis.exclusivity.is_mentioned else 'Не упомянута'}\n"
            f"{_safe(analysis.exclusivity.details)}"
        ),
        (
            f"<b>Права бренда на контент:</b> "
            f"{'Упомянуты' if analysis.content_usage_rights.is_mentioned else 'Не упомянуты'}\n"
            f"{_safe(analysis.content_usage_rights.details)}"
        ),
        (
            "<b>Требования:</b>\n"
            f"{_format_list(analysis.requirements.requirements)}"
        ),
        (
            "<b>Согласования:</b>\n"
            f"{_format_list(analysis.requirements.approval_steps)}"
        ),
        (
            "<b>Другие сроки:</b>\n"
            f"{_format_list(analysis.deadlines.other_deadlines)}"
        ),
    ]

    return [
        *split_telegram_html(decision_paragraphs),
        *split_telegram_html(detail_paragraphs),
    ]


def format_reply_draft(draft: ReplyDraft) -> str:
    """Render a reply draft with an explicit non-sending disclaimer."""
    return (
        "📝 <b>Черновик ответа</b>\n\n"
        f"{_safe(draft.text, max_length=3_000)}\n\n"
        "<i>Это только черновик. Сообщение не отправлено. "
        "Проверьте текст перед использованием.</i>"
    )
