"""OpenAI integration for structured analysis and reply drafting."""

import logging
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)
from pydantic import ValidationError

from app.prompts import (
    ANALYSIS_SYSTEM_PROMPT,
    REPLY_SYSTEM_PROMPT,
    build_analysis_input,
    build_reply_input,
)
from app.schemas import LetterAnalysis, ReplyDraft

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Base error with a safe message that can be shown in Telegram."""

    user_message = "Не удалось обработать письмо с помощью AI. Попробуйте позже."


class AIAuthenticationError(AIServiceError):
    """The configured API key is invalid or unavailable."""

    user_message = "Не удалось авторизоваться в AI-сервисе. Проверьте API-ключ."


class AIQuotaError(AIServiceError):
    """The API account has no available quota."""

    user_message = (
        "AI-сервис недоступен из-за ограничения аккаунта. "
        "Проверьте баланс и лимиты OpenAI API."
    )


class AIRateLimitError(AIServiceError):
    """The API is temporarily rate limited."""

    user_message = "AI-сервис временно перегружен. Попробуйте ещё раз немного позже."


class AITimeoutError(AIServiceError):
    """The API did not answer in time."""

    user_message = "AI-сервис не ответил вовремя. Попробуйте ещё раз позже."


class AIInvalidResponseError(AIServiceError):
    """The API response is incomplete, refused, or fails validation."""

    user_message = (
        "AI не смог корректно обработать это сообщение. "
        "Проверьте текст или попробуйте другой пример."
    )


class AIUnavailableError(AIServiceError):
    """A temporary connection or server failure."""

    user_message = "AI-сервис временно недоступен. Попробуйте ещё раз позже."


class AIService:
    """Generate validated analysis and drafts without side effects."""

    def __init__(self, client: Any, model: str) -> None:
        self._client = client
        self._model = model

    async def analyze_letter(self, letter_text: str) -> LetterAnalysis:
        """Analyze an untrusted letter into the strict decision-support schema."""
        try:
            response = await self._client.responses.parse(
                model=self._model,
                input=[
                    {"role": "developer", "content": ANALYSIS_SYSTEM_PROMPT},
                    {"role": "user", "content": build_analysis_input(letter_text)},
                ],
                text_format=LetterAnalysis,
                store=False,
            )
        except Exception as error:
            raise self._translate_error(error) from error

        return self._extract_parsed(response, LetterAnalysis)

    async def create_reply_draft(
        self,
        letter_text: str,
        analysis: LetterAnalysis,
    ) -> ReplyDraft:
        """Create a non-binding draft that is never sent automatically."""
        try:
            response = await self._client.responses.parse(
                model=self._model,
                input=[
                    {"role": "developer", "content": REPLY_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": build_reply_input(
                            letter_text,
                            analysis.model_dump_json(indent=2),
                        ),
                    },
                ],
                text_format=ReplyDraft,
                store=False,
            )
        except Exception as error:
            raise self._translate_error(error) from error

        return self._extract_parsed(response, ReplyDraft)

    @staticmethod
    def _extract_parsed(response: Any, expected_type: type[Any]) -> Any:
        if getattr(response, "status", None) != "completed":
            logger.warning("OpenAI returned a non-completed response")
            raise AIInvalidResponseError

        parsed = getattr(response, "output_parsed", None)
        if parsed is None or not isinstance(parsed, expected_type):
            logger.warning("OpenAI returned no validated structured output")
            raise AIInvalidResponseError

        return parsed

    @staticmethod
    def _translate_error(error: Exception) -> AIServiceError:
        if isinstance(error, AuthenticationError):
            logger.error("OpenAI authentication failed")
            return AIAuthenticationError()

        if isinstance(error, RateLimitError):
            error_code = getattr(error, "code", None)
            if error_code == "insufficient_quota":
                logger.error("OpenAI quota is unavailable")
                return AIQuotaError()
            logger.warning("OpenAI rate limit reached")
            return AIRateLimitError()

        if isinstance(error, APITimeoutError):
            logger.warning("OpenAI request timed out")
            return AITimeoutError()

        if isinstance(error, APIConnectionError):
            logger.warning("OpenAI connection failed")
            return AIUnavailableError()

        if isinstance(error, APIStatusError):
            logger.error(
                "OpenAI API returned an error status",
                extra={"status_code": error.status_code},
            )
            return AIUnavailableError()

        if isinstance(error, (ValidationError, ValueError, TypeError)):
            logger.warning("OpenAI response failed local validation")
            return AIInvalidResponseError()

        logger.error(
            "Unexpected OpenAI integration error of type %s",
            type(error).__name__,
        )
        return AIUnavailableError()
