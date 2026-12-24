"""Which provider and model are active, and switching between them."""

import re
from typing import List, Optional

from ..config.settings import Settings
from .providers import PROVIDERS, AIError, ChatProvider

ALIASES = {"claude": "claude", "anthropic": "claude", "openai": "openai", "open ai": "openai",
           "chatgpt": "openai", "chat gpt": "openai", "gpt": "openai", "gemini": "gemini",
           "google ai": "gemini", "ollama": "ollama", "olama": "ollama", "local": "ollama",
           "offline": "ollama"}


def _normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


class AIManager:
    def __init__(self, settings: Settings, providers: Optional[List[ChatProvider]] = None):
        self.settings = settings
        self.providers = {p.name: p for p in (providers or [cls() for cls in PROVIDERS])}

    @property
    def config(self) -> dict:
        return self.settings.get("ai") or {}

    @property
    def provider(self) -> ChatProvider:
        name = self.config.get("provider", "ollama")
        return self.providers.get(name) or next(iter(self.providers.values()))

    def model_for(self, provider: ChatProvider) -> str:
        return self.config.get("models", {}).get(provider.name) or provider.default_model

    def select(self, provider: str, model: str = "") -> None:
        if provider not in self.providers:
            raise AIError(f"I don't know the provider {provider}.")
        models = dict(self.config.get("models", {}))
        if model:
            models[provider] = model
        self.settings.set("ai", {**self.config, "provider": provider, "models": models})

    def list_models(self, name: str = "") -> List[str]:
        provider = self.providers[name] if name else self.provider
        try:
            return provider.list_models()
        except AIError:
            raise
        except Exception as e:
            print(f"{provider.label} model list failed: {type(e).__name__}")
            hint = " Is ollama serve running?" if provider.name == "ollama" else " Check the API key."
            raise AIError(f"I couldn't reach {provider.label}.{hint}") from None

    def find_model(self, spoken: str) -> str:
        """Match 'llama 3' or 'claude haiku 5 5' to a real model id."""
        wanted = _normalise(spoken)
        matches = [m for m in self.list_models() if wanted and wanted in _normalise(m)]
        if not matches:
            raise AIError(f"{self.provider.label} has no model like {spoken}.")
        return min(matches, key=len)

    def chat(self, system: str, messages: list) -> str:
        provider = self.provider
        model = self.model_for(provider)
        if not model:
            models = self.list_models()
            if provider.name != "ollama" or not models:
                raise AIError(f"Choose a {provider.label} model in AI settings first.")
            model = models[0]
        try:
            return provider.chat(model, system, messages)
        except AIError:
            raise
        except Exception as e:
            print(f"{provider.label} request failed: {type(e).__name__}: {str(e)[:200]}")
            raise AIError(f"I couldn't get an answer from {provider.label}.") from None
