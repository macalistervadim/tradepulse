from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class ExternalLLMError(Exception):
    """Базовая ошибка внешнего LLM-провайдера."""


class ExternalLLMRateLimitError(ExternalLLMError):
    """Превышен лимит запросов (HTTP 429)."""


class ExternalLLMUnavailableError(ExternalLLMError):
    """Временная недоступность провайдера, таймаут или 5xx."""


@dataclass(frozen=True)
class CompletionRequest:
    system_prompt: str
    user_prompt: str
    temperature: float = 0.2
    max_tokens: int = 500


@dataclass(frozen=True)
class CompletionResult:
    provider: str
    text: str


class LLMClient(Protocol):
    async def complete(self, request: CompletionRequest) -> CompletionResult:
        """Выполняет запрос к LLM и возвращает текст ответа."""
