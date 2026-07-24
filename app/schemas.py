"""Validated data contracts for letters and their analysis."""

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class LetterCategory(StrEnum):
    """Categories supported by the MVP."""

    ADVERTISING_OFFER = "advertising_offer"
    COLLABORATION = "collaboration"
    CLIENT_REQUEST = "client_request"
    INVITATION = "invitation"
    IMPORTANT_MESSAGE = "important_message"
    SPAM = "spam"


class Priority(StrEnum):
    """Operational priority, not a financial valuation."""

    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class LetterInput(BaseModel):
    """A test letter manually submitted through Telegram."""

    model_config = ConfigDict(str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=10_000)
    sender_hint: str | None = Field(default=None, max_length=200)
    subject_hint: str | None = Field(default=None, max_length=300)

    @field_validator("text")
    @classmethod
    def reject_whitespace_only_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Текст письма не может состоять только из пробелов")
        return value


class Budget(BaseModel):
    """A monetary amount plus the original wording from the letter."""

    model_config = ConfigDict(str_strip_whitespace=True)

    amount: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(
        default=None,
        min_length=3,
        max_length=3,
        pattern=r"^[A-Z]{3}$",
    )
    raw_text: str | None = Field(default=None, max_length=200)


class LetterAnalysis(BaseModel):
    """Structured result expected from the future AI analysis."""

    model_config = ConfigDict(str_strip_whitespace=True)

    category: LetterCategory
    sender_name: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    sender_email: EmailStr | None = None
    subject: str | None = Field(default=None, max_length=300)
    summary: str = Field(min_length=1, max_length=1_000)
    budget: Budget | None = None
    deadline: str | None = Field(default=None, max_length=200)
    collaboration_format: str | None = Field(default=None, max_length=500)
    requirements: list[str] = Field(default_factory=list, max_length=20)
    next_step: str = Field(min_length=1, max_length=500)
    priority: Priority


def build_demo_analysis() -> LetterAnalysis:
    """Return deterministic placeholder data used before AI integration."""
    return LetterAnalysis(
        category=LetterCategory.COLLABORATION,
        sender_name="Не определено",
        company="Тестовый бренд",
        summary="Письмо принято. AI-анализ будет подключён на следующем этапе.",
        next_step="Проверить исходный текст письма.",
        priority=Priority.NORMAL,
    )

