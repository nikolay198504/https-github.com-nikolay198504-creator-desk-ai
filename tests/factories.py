from app.schemas import (
    BrandContact,
    BudgetInfo,
    ContentUsageRights,
    DeadlineInfo,
    DeliverablesInfo,
    ExclusivityTerms,
    LetterAnalysis,
    LetterCategory,
    NextStep,
    PaymentTerms,
    Priority,
    RecommendedAction,
    RequirementsInfo,
    RiskFlag,
    RiskSeverity,
    RiskType,
)


def make_analysis() -> LetterAnalysis:
    return LetterAnalysis(
        category=LetterCategory.ADVERTISING_OFFER,
        summary="Бренд предлагает рекламную интеграцию.",
        contact=BrandContact(
            brand_name="Fashion Brand",
            contact_name="Анна",
            contact_role="Менеджер",
            email="anna@example.com",
        ),
        budget=BudgetInfo(
            amount_min=80_000,
            amount_max=80_000,
            currency="RUB",
            raw_text="80 000 рублей",
        ),
        deliverables=DeliverablesInfo(
            collaboration_format="Рекламная интеграция",
            materials=["1 Reels", "3 Stories"],
        ),
        deadlines=DeadlineInfo(
            response_deadline="в течение двух дней",
            publication_deadline="до 15 августа",
            other_deadlines=[],
        ),
        payment_terms=PaymentTerms(details=None),
        exclusivity=ExclusivityTerms(is_mentioned=False, details=None),
        content_usage_rights=ContentUsageRights(is_mentioned=False, details=None),
        requirements=RequirementsInfo(
            requirements=["Прислать статистику аккаунта"],
            approval_steps=[],
        ),
        missing_conditions=[
            "Условия оплаты",
            "Права на использование контента",
            "Эксклюзивность",
        ],
        risk_flags=[
            RiskFlag(
                type=RiskType.UNCLEAR_PAYMENT,
                severity=RiskSeverity.MEDIUM,
                description="Не описан порядок оплаты.",
                evidence="В письме отсутствуют условия оплаты.",
            )
        ],
        priority=Priority.HIGH,
        priority_reason="Указан близкий срок ответа.",
        recommended_next_step=NextStep(
            action=RecommendedAction.REQUEST_DETAILS,
            explanation="Запросить недостающие условия до согласования.",
        ),
        clarifying_questions=[
            "Предусмотрена ли предоплата?",
            "Какие права на контент требуются бренду?",
        ],
    )

