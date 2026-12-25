from __future__ import annotations

import time
import uuid
from typing import Any

import httpx

from tradepulse.core.config import settings
from tradepulse.integrations.llm.base import (
    CompletionRequest,
    CompletionResult,
    ExternalLLMError,
    ExternalLLMRateLimitError,
    ExternalLLMUnavailableError,
)


def _map_http_status(provider: str, status_code: int, detail: str) -> ExternalLLMError:
    if status_code == 429:
        return ExternalLLMRateLimitError(f"{provider}: rate limit (429): {detail}")
    if status_code >= 500:
        return ExternalLLMUnavailableError(f"{provider}: upstream {status_code}: {detail}")
    return ExternalLLMError(f"{provider}: request failed ({status_code}): {detail}")


class YandexGPTClient:
    def __init__(self, timeout_seconds: float | None = None) -> None:
        self._timeout = timeout_seconds or settings.llm_timeout_seconds
        self._api_key = settings.yandex_gpt_api_key.get_secret_value()
        self._model_uri = (
            settings.yandex_gpt_model_uri
            or f"gpt://{settings.yandex_gpt_folder_id}/yandexgpt-lite/latest"
        )

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        payload: dict[str, Any] = {
            "modelUri": self._model_uri,
            "completionOptions": {
                "stream": False,
                "temperature": request.temperature,
                "maxTokens": str(request.max_tokens),
            },
            "messages": [
                {"role": "system", "text": request.system_prompt},
                {"role": "user", "text": request.user_prompt},
            ],
        }
        headers = {
            "Authorization": f"Api-Key {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    settings.yandex_gpt_url,
                    headers=headers,
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise ExternalLLMUnavailableError(f"yandex_gpt: network error: {exc}") from exc

        if response.is_error:
            raise _map_http_status("yandex_gpt", response.status_code, response.text[:300])

        data = response.json()
        alternatives = data.get("result", {}).get("alternatives", [])
        if not alternatives:
            raise ExternalLLMError("yandex_gpt: empty alternatives in response")

        text = alternatives[0].get("message", {}).get("text", "").strip()
        return CompletionResult(provider="yandex_gpt", text=text)


class GigaChatClient:
    def __init__(self, timeout_seconds: float | None = None) -> None:
        self._timeout = timeout_seconds or settings.llm_timeout_seconds
        self._auth_key = settings.gigachat_auth_key.get_secret_value()
        self._access_token: str | None = None
        self._expires_at: float = 0.0

    async def _get_access_token(self, client: httpx.AsyncClient) -> str:
        now = time.monotonic()
        if self._access_token and now < self._expires_at - 30:
            return self._access_token

        headers = {
            "Authorization": f"Basic {self._auth_key}",
            "RqUID": str(uuid.uuid4()),
            "Content-Type": "application/x-www-form-urlencoded",
        }
        try:
            response = await client.post(
                settings.gigachat_oauth_url,
                headers=headers,
                data={"scope": settings.gigachat_scope},
            )
        except httpx.HTTPError as exc:
            raise ExternalLLMUnavailableError(f"gigachat: oauth error: {exc}") from exc

        if response.is_error:
            raise _map_http_status("gigachat", response.status_code, response.text[:300])

        token_data = response.json()
        token = token_data.get("access_token")
        if not token:
            raise ExternalLLMError("gigachat: missing access_token in OAuth response")

        expires_in_ms = float(token_data.get("expires_at", 0))
        self._access_token = str(token)
        self._expires_at = now + (600.0 if expires_in_ms <= 0 else 1500.0)
        return self._access_token

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        verify_ssl = settings.gigachat_verify_ssl
        try:
            async with httpx.AsyncClient(timeout=self._timeout, verify=verify_ssl) as client:
                token = await self._get_access_token(client)
                response = await client.post(
                    settings.gigachat_chat_url,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.gigachat_model,
                        "temperature": request.temperature,
                        "max_tokens": request.max_tokens,
                        "messages": [
                            {"role": "system", "content": request.system_prompt},
                            {"role": "user", "content": request.user_prompt},
                        ],
                    },
                )
        except httpx.HTTPError as exc:
            raise ExternalLLMUnavailableError(f"gigachat: network error: {exc}") from exc

        if response.is_error:
            raise _map_http_status("gigachat", response.status_code, response.text[:300])

        data = response.json()
        choices = data.get("choices", [])
        if not choices:
            raise ExternalLLMError("gigachat: empty choices in response")

        text = choices[0].get("message", {}).get("content", "").strip()
        return CompletionResult(provider="gigachat", text=text)


def create_llm_client(provider: str | None = None) -> LLMClient:
    selected = provider or settings.llm_provider
    if selected == "yandex_gpt":
        return YandexGPTClient()
    if selected == "gigachat":
        return GigaChatClient()
    raise ValueError(f"Unsupported LLM provider: {selected}")
