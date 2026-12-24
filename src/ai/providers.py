"""One class per API style. Keys come from the environment (.env)."""

import os
from abc import ABC, abstractmethod
from typing import Dict, List

# Models that support Anthropic's server-side refusal fallback.
_FALLBACK_MODELS = ("claude-fable-5", "claude-opus-5", "claude-sonnet-5-5", "claude-sonnet-5-6")


class AIError(Exception):
    """An error with a message that is safe to speak."""


class ChatProvider(ABC):
    name = ""
    label = ""
    key_env = ""          # empty: no key needed
    default_model = ""    # empty: the user must choose one

    def __init__(self):
        self._client = None
        self._client_key = None

    @property
    def api_key(self) -> str:
        return os.getenv(self.key_env, "").strip() if self.key_env else ""

    @property
    def configured(self) -> bool:
        return not self.key_env or bool(self.api_key)

    def client(self):
        if not self.configured:
            raise AIError(f"{self.label} needs {self.key_env}. Add it in AI settings.")
        if self._client is None or self._client_key != self.api_key:
            self._client, self._client_key = self._create_client(), self.api_key
        return self._client

    @abstractmethod
    def _create_client(self): ...

    @abstractmethod
    def list_models(self) -> List[str]: ...

    @abstractmethod
    def chat(self, model: str, system: str, messages: List[Dict[str, str]]) -> str: ...


class ClaudeProvider(ChatProvider):
    name, label, key_env = "claude", "Claude", "ANTHROPIC_API_KEY"
    default_model = "claude-opus-5-6"

    @property
    def configured(self) -> bool:
        # The SDK also accepts an auth token or an `ant auth login` profile.
        profile = os.path.expanduser("~/.config/anthropic")
        return bool(self.api_key or os.getenv("ANTHROPIC_AUTH_TOKEN") or os.path.isdir(profile))

    def _create_client(self):
        import anthropic

        return anthropic.Anthropic(timeout=60)

    def list_models(self) -> List[str]:
        return [m.id for m in self.client().models.list()]

    def chat(self, model, system, messages):
        request = {"model": model, "max_tokens": 16000, "system": system, "messages": messages}
        client = self.client()
        if model.startswith(_FALLBACK_MODELS):
            response = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **request)
        else:
            response = client.messages.create(**request)
        if response.stop_reason == "refusal":
            raise AIError("Claude declined to answer that.")
        return "".join(b.text for b in response.content if b.type == "text").strip()


class OpenAICompatibleProvider(ChatProvider):
    """Base for services that speak the OpenAI chat API."""

    base_url = None

    def _create_client(self):
        from openai import OpenAI

        return OpenAI(api_key=self.api_key or "not-needed", base_url=self.base_url, timeout=60)

    def _is_chat_model(self, model: str) -> bool:
        skip = ("embed", "tts", "whisper", "audio", "image", "dall-e", "moderation",
                "realtime", "transcribe", "veo", "imagen")
        return not any(word in model for word in skip)

    def list_models(self) -> List[str]:
        ids = (m.id.removeprefix("models/") for m in self.client().models.list())
        return sorted(m for m in ids if self._is_chat_model(m))

    def chat(self, model, system, messages):
        response = self.client().chat.completions.create(
            model=model, messages=[{"role": "system", "content": system}, *messages])
        return (response.choices[0].message.content or "").strip()


class OpenAIProvider(OpenAICompatibleProvider):
    name, label, key_env = "openai", "OpenAI", "OPENAI_API_KEY"

    def _is_chat_model(self, model):
        return model.startswith(("gpt", "o1", "o3", "o4", "chatgpt")) and super()._is_chat_model(model)


class GeminiProvider(OpenAICompatibleProvider):
    name, label, key_env = "gemini", "Gemini", "GEMINI_API_KEY"
    base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"

    def _is_chat_model(self, model):
        return model.startswith("gemini") and super()._is_chat_model(model)


class OllamaProvider(OpenAICompatibleProvider):
    name, label = "ollama", "Ollama"

    @property
    def base_url(self):
        return os.getenv("OLLAMA_HOST_URL", "http://localhost:11434").rstrip("/") + "/v1"


PROVIDERS = (ClaudeProvider, OpenAIProvider, GeminiProvider, OllamaProvider)
