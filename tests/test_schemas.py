from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas import (
    Budget,
    LetterAnalysis,
    LetterCategory,
    LetterInput,
    Priority,
)


def test_letter_input_strips_surrounding_whitespace() -> None:
    letter = LetterInput(text="  Предлагаем рекламную интеграцию.  ")

    assert letter.text == "Предлагаем рекламную интеграцию."


def test_letter_input_rejects_empty_text() -> None:
    with pytest.raises(ValidationError):
        LetterInput(text="   ")


def test_analysis_accepts_structured_offer() -> None:
    analysis = LetterAnalysis(
        category=LetterCategory.ADVERTISING_OFFER,
        sender_name="Анна",
        company="Brand X",
        sender_email="anna@example.com",
        summary="Бренд предлагает рекламную интеграцию.",
        budget=Budget(amount=Decimal("70000"), currency="RUB", raw_text="70 000 ₽"),
        deadline="до 15 августа",
        collaboration_format="Reels и Stories",
        requirements=["Прислать статистику"],
        next_step="Ответить в течение двух дней.",
        priority=Priority.HIGH,
    )

    assert analysis.budget is not None
    assert analysis.budget.amount == Decimal("70000")
    assert analysis.sender_email == "anna@example.com"


def test_analysis_rejects_unknown_category() -> None:
    with pytest.raises(ValidationError):
        LetterAnalysis(
            category="unknown",
            summary="Тест",
            next_step="Проверить",
            priority=Priority.NORMAL,
        )

