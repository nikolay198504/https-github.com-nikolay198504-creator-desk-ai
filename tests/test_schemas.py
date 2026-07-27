from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas import (
    BudgetInfo,
    LetterAnalysis,
    LetterInput,
    RiskFlag,
    RiskSeverity,
    RiskType,
)
from tests.factories import make_analysis


def test_letter_input_strips_surrounding_whitespace() -> None:
    letter = LetterInput(text="  Предлагаем рекламную интеграцию.  ")

    assert letter.text == "Предлагаем рекламную интеграцию."


def test_letter_input_rejects_empty_text() -> None:
    with pytest.raises(ValidationError):
        LetterInput(text="   ")


def test_complete_analysis_passes_validation() -> None:
    analysis = make_analysis()

    assert analysis.budget.amount_min == Decimal("80000")
    assert analysis.contact.brand_name == "Fashion Brand"
    assert analysis.missing_conditions == [
        "Условия оплаты",
        "Права на использование контента",
        "Эксклюзивность",
    ]


def test_unknown_values_are_explicitly_nullable() -> None:
    analysis = make_analysis()
    data = analysis.model_dump()
    data["contact"] = {
        "brand_name": None,
        "contact_name": None,
        "contact_role": None,
        "email": None,
    }
    data["budget"] = {
        "amount_min": None,
        "amount_max": None,
        "currency": None,
        "raw_text": None,
    }

    validated = LetterAnalysis.model_validate(data)

    assert validated.contact.brand_name is None
    assert validated.budget.amount_min is None


def test_budget_rejects_negative_amount() -> None:
    with pytest.raises(ValidationError):
        BudgetInfo(
            amount_min=-1,
            amount_max=None,
            currency="RUB",
            raw_text="-1 рубль",
        )


def test_contact_rejects_invalid_email() -> None:
    data = make_analysis().model_dump()
    data["contact"]["email"] = "not-an-email"

    with pytest.raises(ValidationError):
        LetterAnalysis.model_validate(data)


def test_risk_requires_non_empty_evidence() -> None:
    with pytest.raises(ValidationError):
        RiskFlag(
            type=RiskType.UNCLEAR_PAYMENT,
            severity=RiskSeverity.MEDIUM,
            description="Неясная оплата",
            evidence=" ",
        )


def test_unknown_category_is_rejected() -> None:
    data = make_analysis().model_dump()
    data["category"] = "unknown"

    with pytest.raises(ValidationError):
        LetterAnalysis.model_validate(data)


def test_automatic_acceptance_is_not_supported() -> None:
    data = make_analysis().model_dump()
    data["recommended_next_step"]["action"] = "accept_offer"

    with pytest.raises(ValidationError):
        LetterAnalysis.model_validate(data)


def test_ai_schema_requires_every_declared_field() -> None:
    schema = LetterAnalysis.model_json_schema()

    def assert_required_fields(node: object) -> None:
        if isinstance(node, dict):
            properties = node.get("properties")
            if properties:
                assert set(node.get("required", [])) == set(properties)
                assert node.get("additionalProperties") is False
            for value in node.values():
                assert_required_fields(value)
        elif isinstance(node, list):
            for value in node:
                assert_required_fields(value)

    assert_required_fields(schema)


def test_email_and_decimal_schema_use_supported_json_schema_shapes() -> None:
    schema = LetterAnalysis.model_json_schema()
    definitions = schema["$defs"]

    email_variants = definitions["BrandContact"]["properties"]["email"]["anyOf"]
    assert {"type": "string", "format": "email"} in email_variants
    assert {"type": "null"} in email_variants

    amount_variants = definitions["BudgetInfo"]["properties"]["amount_min"]["anyOf"]
    assert {"type": "number"} in amount_variants
    assert {"type": "null"} in amount_variants
    assert any(
        item.get("type") == "string" and "pattern" in item
        for item in amount_variants
    )
