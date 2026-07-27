"""Validated data contracts for letters, analysis, and reply drafts."""

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class SchemaModel(BaseModel):
    """Base model used for strict AI structured outputs."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LetterCategory(StrEnum):
    """Categories supported by the MVP."""

    ADVERTISING_OFFER = "advertising_offer"
    COLLABORATION = "collaboration"
    CLIENT_REQUEST = "client_request"
    INVITATION = "invitation"
    IMPORTANT_MESSAGE = "important_message"
    SPAM = "spam"


class Priority(StrEnum):
    """Urgency of processing, not commercial value or brand reliability."""

    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class RiskSeverity(StrEnum):
    """How much attention a confirmed risk flag requires."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RiskType(StrEnum):
    """Risk types that can be supported by evidence from the letter."""

    UNCLEAR_PAYMENT = "unclear_payment"
    BROAD_USAGE_RIGHTS = "broad_usage_rights"
    PERPETUAL_USAGE_RIGHTS = "perpetual_usage_rights"
    EXCLUSIVITY = "exclusivity"
    TIGHT_DEADLINE = "tight_deadline"
    UNCLEAR_DELIVERABLES = "unclear_deliverables"
    UNUSUAL_REQUEST = "unusual_request"
    OTHER = "other"


class RecommendedAction(StrEnum):
    """Safe next actions; automatic acceptance is intentionally absent."""

    REQUEST_DETAILS = "request_details"
    REVIEW_OFFER = "review_offer"
    RESPOND_WITHOUT_COMMITMENT = "respond_without_commitment"
    IGNORE_SPAM = "ignore_spam"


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


class BrandContact(SchemaModel):
    """Brand and contact details explicitly present in the letter."""

    brand_name: str | None
    contact_name: str | None
    contact_role: str | None
    email: EmailStr | None


class BudgetInfo(SchemaModel):
    """Exact amount or range without inventing missing numbers."""

    amount_min: Decimal | None
    amount_max: Decimal | None
    currency: str | None
    raw_text: str | None

    @field_validator("amount_min", "amount_max")
    @classmethod
    def reject_negative_amounts(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and value < 0:
            raise ValueError("Бюджет не может быть отрицательным")
        return value


class DeliverablesInfo(SchemaModel):
    """Collaboration format and requested content materials."""

    collaboration_format: str | None
    materials: list[str]


class DeadlineInfo(SchemaModel):
    """Deadlines kept in the wording provided by the sender."""

    response_deadline: str | None
    publication_deadline: str | None
    other_deadlines: list[str]


class PaymentTerms(SchemaModel):
    """Payment conditions exactly as stated in the letter."""

    details: str | None


class ExclusivityTerms(SchemaModel):
    """Whether exclusivity is mentioned and what it requires."""

    is_mentioned: bool
    details: str | None


class ContentUsageRights(SchemaModel):
    """Rights requested by the brand to reuse creator content."""

    is_mentioned: bool
    details: str | None


class RequirementsInfo(SchemaModel):
    """Requirements and approval stages stated in the offer."""

    requirements: list[str]
    approval_steps: list[str]


class RiskFlag(SchemaModel):
    """A possible concern backed by explicit evidence from the letter."""

    type: RiskType
    severity: RiskSeverity
    description: str
    evidence: str

    @field_validator("description", "evidence")
    @classmethod
    def reject_empty_risk_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Описание риска и подтверждение не могут быть пустыми")
        return value


class NextStep(SchemaModel):
    """A non-binding action suggested to the user."""

    action: RecommendedAction
    explanation: str


class LetterAnalysis(SchemaModel):
    """Strict structured analysis used to support a human decision."""

    category: LetterCategory
    summary: str
    contact: BrandContact
    budget: BudgetInfo
    deliverables: DeliverablesInfo
    deadlines: DeadlineInfo
    payment_terms: PaymentTerms
    exclusivity: ExclusivityTerms
    content_usage_rights: ContentUsageRights
    requirements: RequirementsInfo
    missing_conditions: list[str]
    risk_flags: list[RiskFlag]
    priority: Priority
    priority_reason: str
    recommended_next_step: NextStep
    clarifying_questions: list[str]


class ReplyDraft(SchemaModel):
    """A draft that is shown to the user but never sent automatically."""

    text: str

    @field_validator("text")
    @classmethod
    def reject_empty_draft(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Черновик ответа не может быть пустым")
        return value
