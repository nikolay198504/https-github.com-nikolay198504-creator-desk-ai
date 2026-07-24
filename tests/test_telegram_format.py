from decimal import Decimal

from app.schemas import Budget, LetterAnalysis, LetterCategory, Priority
from app.telegram_format import format_offer_card


def test_offer_card_contains_main_fields() -> None:
    analysis = LetterAnalysis(
        category=LetterCategory.ADVERTISING_OFFER,
        sender_name="Анна",
        company="Brand X",
        summary="Предложение интеграции.",
        budget=Budget(amount=Decimal("80000"), currency="RUB"),
        deadline="5 дней",
        collaboration_format="Reels + Stories",
        next_step="Ответить бренду.",
        priority=Priority.HIGH,
    )

    card = format_offer_card(analysis)

    assert "Brand X" in card
    assert "80 000 RUB" in card
    assert "Высокий" in card
    assert "Ответить бренду." in card


def test_offer_card_escapes_untrusted_html() -> None:
    analysis = LetterAnalysis(
        category=LetterCategory.COLLABORATION,
        company="<script>brand</script>",
        summary="<b>Не доверять разметке</b>",
        next_step="Проверить & подтвердить",
        priority=Priority.NORMAL,
    )

    card = format_offer_card(analysis)

    assert "<script>" not in card
    assert "&lt;script&gt;" in card
    assert "&lt;b&gt;Не доверять разметке&lt;/b&gt;" in card
    assert "Проверить &amp; подтвердить" in card


def test_demo_card_is_clearly_marked() -> None:
    analysis = LetterAnalysis(
        category=LetterCategory.COLLABORATION,
        summary="Письмо принято.",
        next_step="Проверить.",
        priority=Priority.NORMAL,
    )

    card = format_offer_card(analysis, demo=True)

    assert "Тестовая карточка" in card
    assert "без AI-анализа" in card

