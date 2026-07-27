from types import SimpleNamespace

import pytest

from app.ai_service import AIInvalidResponseError, AIService, AIUnavailableError
from app.schemas import LetterAnalysis, ReplyDraft
from tests.factories import make_analysis


class FakeResponses:
    def __init__(self, responses: list[object]) -> None:
        self._responses = responses
        self.calls: list[dict] = []

    async def parse(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        result = self._responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class FakeClient:
    def __init__(self, responses: list[object]) -> None:
        self.responses = FakeResponses(responses)


@pytest.mark.asyncio
async def test_analyze_letter_returns_validated_structure() -> None:
    analysis = make_analysis()
    client = FakeClient(
        [SimpleNamespace(status="completed", output_parsed=analysis)]
    )
    service = AIService(client=client, model="test-model")

    result = await service.analyze_letter("Тестовое письмо")

    assert result is analysis
    call = client.responses.calls[0]
    assert call["text_format"] is LetterAnalysis
    assert call["store"] is False
    assert "<untrusted_letter>" in call["input"][1]["content"]


@pytest.mark.asyncio
async def test_create_reply_draft_returns_validated_draft() -> None:
    draft = ReplyDraft(text="Спасибо. Уточните условия оплаты.")
    client = FakeClient(
        [SimpleNamespace(status="completed", output_parsed=draft)]
    )
    service = AIService(client=client, model="test-model")

    result = await service.create_reply_draft("Письмо", make_analysis())

    assert result is draft
    assert client.responses.calls[0]["text_format"] is ReplyDraft
    assert "<validated_analysis>" in client.responses.calls[0]["input"][1]["content"]


@pytest.mark.asyncio
async def test_incomplete_response_is_rejected() -> None:
    client = FakeClient(
        [SimpleNamespace(status="incomplete", output_parsed=None)]
    )
    service = AIService(client=client, model="test-model")

    with pytest.raises(AIInvalidResponseError):
        await service.analyze_letter("Письмо")


@pytest.mark.asyncio
async def test_missing_parsed_output_is_rejected() -> None:
    client = FakeClient(
        [SimpleNamespace(status="completed", output_parsed=None)]
    )
    service = AIService(client=client, model="test-model")

    with pytest.raises(AIInvalidResponseError):
        await service.analyze_letter("Письмо")


@pytest.mark.asyncio
async def test_local_validation_error_has_safe_message() -> None:
    client = FakeClient([ValueError("raw invalid response with private data")])
    service = AIService(client=client, model="test-model")

    with pytest.raises(AIInvalidResponseError) as caught:
        await service.analyze_letter("Секретное письмо")

    assert "private data" not in caught.value.user_message


def test_unexpected_error_details_are_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    translated = AIService._translate_error(
        RuntimeError("private letter contents must not be logged")
    )

    assert isinstance(translated, AIUnavailableError)
    assert "private letter contents" not in caplog.text
    assert "RuntimeError" in caplog.text
