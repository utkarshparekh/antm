from __future__ import annotations

import httpx
from typing import Any, Iterable, Mapping, Optional

from .settings import OpenAISettings, OpenRouterSettings


class LLMClient:
    """
    Minimal chat-completions wrapper so downstream planners can remain
    agnostic to the provider (OpenAI vs OpenRouter).
    """

    def complete(
        self,
        messages: Iterable[Mapping[str, str]],
        **kwargs: Any,
    ) -> Mapping[str, Any]:
        raise NotImplementedError


class OpenAIClient(LLMClient):
    def __init__(
        self,
        settings: OpenAISettings,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 60.0,
    ) -> None:
        self.settings = settings
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {settings.api_key}",
                "Content-Type": "application/json",
            },
        )

    def complete(
        self,
        messages: Iterable[Mapping[str, str]],
        **kwargs: Any,
    ) -> Mapping[str, Any]:
        payload = {
            "model": self.settings.model,
            "messages": list(messages),
            **kwargs,
        }
        response = self._client.post("/chat/completions", json=payload)
        response.raise_for_status()
        return response.json()


class OpenRouterClient(LLMClient):
    def __init__(
        self,
        settings: OpenRouterSettings,
        timeout: float = 60.0,
    ) -> None:
        self.settings = settings
        self._client = httpx.Client(
            base_url="https://openrouter.ai/api/v1",
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {settings.api_key}",
                "HTTP-Referer": "https://hack.theoryvc.com",
                "X-Title": "ANTM Hackathon Agent",
                "Content-Type": "application/json",
            },
        )

    def complete(
        self,
        messages: Iterable[Mapping[str, str]],
        **kwargs: Any,
    ) -> Mapping[str, Any]:
        payload = {
            "model": self.settings.model,
            "messages": list(messages),
            **kwargs,
        }
        response = self._client.post("/chat/completions", json=payload)
        response.raise_for_status()
        return response.json()


def build_llm_clients(
    openai_settings: Optional[OpenAISettings],
    openrouter_settings: Optional[OpenRouterSettings],
) -> dict[str, LLMClient]:
    """
    Factory that instantiates only the clients we have credentials for.
    """
    clients: dict[str, LLMClient] = {}
    if openai_settings:
        clients["openai"] = OpenAIClient(openai_settings)
    if openrouter_settings:
        clients["openrouter"] = OpenRouterClient(openrouter_settings)
    if not clients:
        raise RuntimeError(
            "No LLM providers configured. Populate DEVAL_OPENAI_* and/or "
            "DEVAL_OPENROUTER_* in .env."
        )
    return clients


