from __future__ import annotations

import json
import re
from typing import Any, Protocol

import httpx

from ..config import Settings


class LLMProvider(Protocol):
    name: str
    model: str

    def complete_json(self, *, system: str, user: str) -> dict[str, Any]: ...

    def complete_text(self, *, system: str, user: str) -> str: ...


class FakeLLM:
    """Deterministic provider used by tests and local demos without a GPU."""

    name = "fake"
    model = "rule-based-deterministic"

    def complete_json(self, *, system: str, user: str) -> dict[str, Any]:
        return {}

    def complete_text(self, *, system: str, user: str) -> str:
        return ""


class OpenAICompatibleLLM:
    def __init__(self, settings: Settings) -> None:
        self.name = "openai_compatible"
        self.model = settings.llm_model
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key
        self.timeout = 45.0

    def _chat(self, *, system: str, user: str, json_mode: bool = False) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.1,
            "max_tokens": 1800,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        return data["choices"][0]["message"]["content"]

    def complete_json(self, *, system: str, user: str) -> dict[str, Any]:
        content = self._chat(system=system, user=user, json_mode=True)
        content = re.sub(r"^```(?:json)?\s*", "", content.strip())
        content = re.sub(r"\s*```$", "", content)
        try:
            value = json.loads(content)
            return value if isinstance(value, dict) else {}
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", content, re.S)
            if not match:
                return {}
            try:
                value = json.loads(match.group(0))
                return value if isinstance(value, dict) else {}
            except json.JSONDecodeError:
                return {}

    def complete_text(self, *, system: str, user: str) -> str:
        return self._chat(system=system, user=user, json_mode=False).strip()


def get_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider.lower() in {"openai", "openai_compatible", "deepseek", "ollama", "local"}:
        return OpenAICompatibleLLM(settings)
    return FakeLLM()