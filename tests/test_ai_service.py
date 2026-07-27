from types import SimpleNamespace

import httpx
import pytest
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)

from app.ai_service import (
    AIAuthenticationError,
    AIInvalidResponseError,
    AIQuotaError,
    AIRateLimitError,
    AIService,
    AITimeoutError,
    AIUnavailableError,
)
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


def make_http_response(status_code: int) -> httpx.Response:
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    return httpx.Response(status_code, request=request)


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


@pytest.mark.asyncio
async def test_wrong_api_key_is_translated_safely(
    caplog: pytest.LogCaptureFixture,
) -> None:
    error = AuthenticationError(
        "invalid key sk-private-value",
        response=make_http_response(401),
        body={"code": "invalid_api_key"},
    )
    service = AIService(client=FakeClient([error]), model="test-model")

    with pytest.raises(AIAuthenticationError) as caught:
        await service.analyze_letter("Письмо")

    assert "API-ключ" in caught.value.user_message
    assert "sk-private-value" not in caplog.text


@pytest.mark.asyncio
async def test_missing_quota_is_translated_safely() -> None:
    error = RateLimitError(
        "insufficient quota",
        response=make_http_response(429),
        body={"code": "insufficient_quota"},
    )
    service = AIService(client=FakeClient([error]), model="test-model")

    with pytest.raises(AIQuotaError) as caught:
        await service.analyze_letter("Письмо")

    assert "баланс" in caught.value.user_message


@pytest.mark.asyncio
async def test_rate_limit_is_translated_safely() -> None:
    error = RateLimitError(
        "too many requests",
        response=make_http_response(429),
        body={"code": "rate_limit_exceeded"},
    )
    service = AIService(client=FakeClient([error]), model="test-model")

    with pytest.raises(AIRateLimitError) as caught:
        await service.analyze_letter("Письмо")

    assert "перегружен" in caught.value.user_message


@pytest.mark.asyncio
async def test_timeout_is_translated_safely() -> None:
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    service = AIService(
        client=FakeClient([APITimeoutError(request=request)]),
        model="test-model",
    )

    with pytest.raises(AITimeoutError) as caught:
        await service.analyze_letter("Письмо")

    assert "не ответил вовремя" in caught.value.user_message


@pytest.mark.asyncio
async def test_network_error_is_translated_safely() -> None:
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    error = APIConnectionError(message="network unavailable", request=request)
    service = AIService(client=FakeClient([error]), model="test-model")

    with pytest.raises(AIUnavailableError) as caught:
        await service.analyze_letter("Письмо")

    assert "временно недоступен" in caught.value.user_message
