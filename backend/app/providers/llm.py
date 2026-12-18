from abc import ABC, abstractmethod
from typing import Any
import requests
from backend.app.config import settings


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 240) -> str:
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 240) -> str:
        lines = [ln.strip() for ln in user_prompt.splitlines() if ln.strip()]
        summary = " ".join(lines[:3])
        return summary[:max_tokens]


class HostedLLMProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model
        self._fallback = MockLLMProvider()

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 240) -> str:
        if not self.api_key:
            return self._fallback.generate(system_prompt, user_prompt, max_tokens)
        try:
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "max_tokens": max_tokens,
                    "temperature": 0.2,
                },
                timeout=12,
            )
            if resp.status_code == 200:
                payload: dict[str, Any] = resp.json()
                choices = payload.get("choices", [])
                if choices:
                    return str(choices[0]["message"]["content"]).strip()
        except Exception:
            pass
        return self._fallback.generate(system_prompt, user_prompt, max_tokens)


def get_llm_provider() -> LLMProvider:
    if settings.llm_provider.lower() == "hosted" and settings.llm_api_key:
        return HostedLLMProvider(api_key=settings.llm_api_key, model=settings.llm_model)
    return MockLLMProvider()
