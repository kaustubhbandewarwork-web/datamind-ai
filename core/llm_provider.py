"""
Modular LLM provider layer.

Design goals
------------
* One small interface (``LLMProvider.chat``) so the agent never cares which
  vendor is behind it.
* OpenAI-compatible wire format for Groq / OpenAI / Gemini (Google exposes an
  OpenAI-compatible endpoint), so a single HTTP client covers all three.
* A ``LocalProvider`` that reports "not available" - the agent then falls back
  to the deterministic local planner, which still answers questions correctly.
* No key ever leaves memory; nothing is written to disk.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Sequence

import requests

from config import PROVIDER_HELP, SETTINGS, LLMSettings


# --------------------------------------------------------------------------- #
# data structures
# --------------------------------------------------------------------------- #
@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = ""
    usage: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    raw: dict[str, Any] | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


class LLMError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# base
# --------------------------------------------------------------------------- #
class LLMProvider:
    name = "base"
    enabled = False

    def __init__(self, settings: LLMSettings):
        self.settings = settings

    @property
    def model(self) -> str:
        return self.settings.model

    @property
    def label(self) -> str:
        return self.settings.label

    def chat(
        self,
        messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:  # pragma: no cover - overridden
        raise NotImplementedError

    def health(self) -> tuple[bool, str]:
        """Cheap connectivity probe used by the Settings page."""
        response = self.chat(
            [
                {"role": "system", "content": "You are a health check. Reply with OK only."},
                {"role": "user", "content": "ping"},
            ],
            max_tokens=5,
            temperature=0.0,
        )
        if response.ok:
            return True, f"Connected · {self.label}"
        return False, response.error or "Unknown error"


# --------------------------------------------------------------------------- #
# local (no key) provider
# --------------------------------------------------------------------------- #
class LocalProvider(LLMProvider):
    """Placeholder provider - the deterministic planner takes over."""

    name = "local"

    @property
    def enabled(self) -> bool:  # type: ignore[override]
        return False

    def chat(self, messages, tools=None, tool_choice="auto", temperature=None, max_tokens=None) -> LLMResponse:
        return LLMResponse(error="local-mode", content="")

    def health(self) -> tuple[bool, str]:
        return True, "Local analysis mode active (no external LLM)."


# --------------------------------------------------------------------------- #
# OpenAI-compatible provider (Groq / OpenAI / Gemini)
# --------------------------------------------------------------------------- #
class OpenAICompatProvider(LLMProvider):
    def __init__(self, settings: LLMSettings):
        super().__init__(settings)
        self.name = settings.provider
        self.enabled = settings.enabled
        self._session = requests.Session()

    # ---- wire helpers ----------------------------------------------------
    def _endpoint(self) -> str:
        base = self.settings.base_url.rstrip("/")
        return f"{base}/chat/completions"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }

    def _payload(
        self,
        messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] | None,
        tool_choice: str,
        temperature: float | None,
        max_tokens: int | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.settings.model,
            "messages": list(messages),
            "temperature": self.settings.temperature if temperature is None else temperature,
            "max_tokens": self.settings.max_tokens if max_tokens is None else max_tokens,
        }
        if tools:
            payload["tools"] = list(tools)
            payload["tool_choice"] = tool_choice
        return payload

    # ---- public API ------------------------------------------------------
    def chat(
        self,
        messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        payload = self._payload(messages, tools, tool_choice, temperature, max_tokens)
        started = time.time()
        try:
            response = self._session.post(
                self._endpoint(),
                headers=self._headers(),
                json=payload,
                timeout=self.settings.timeout_seconds,
            )
        except requests.exceptions.Timeout:
            return LLMResponse(error=f"{self.name}: request timed out after {self.settings.timeout_seconds}s.")
        except requests.exceptions.RequestException as exc:
            return LLMResponse(error=f"{self.name}: network error ({exc.__class__.__name__}).")

        elapsed = round(time.time() - started, 2)
        if response.status_code >= 400:
            detail = self._extract_error(response)
            return LLMResponse(error=f"{self.name} API error {response.status_code}: {detail}")

        try:
            data = response.json()
        except ValueError:
            return LLMResponse(error=f"{self.name}: response was not valid JSON.")

        choices = data.get("choices") or []
        if not choices:
            return LLMResponse(error=f"{self.name}: empty response.", raw=data)

        message = choices[0].get("message", {}) or {}
        tool_calls = []
        for call in message.get("tool_calls") or []:
            function = call.get("function", {}) or {}
            raw_args = function.get("arguments") or "{}"
            try:
                parsed = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except (json.JSONDecodeError, TypeError, ValueError):
                parsed = {}
            tool_calls.append(
                ToolCall(
                    id=call.get("id") or f"call_{len(tool_calls)}",
                    name=function.get("name", ""),
                    arguments=parsed if isinstance(parsed, dict) else {},
                )
            )

        return LLMResponse(
            content=(message.get("content") or "").strip(),
            tool_calls=tool_calls,
            finish_reason=choices[0].get("finish_reason", ""),
            usage={"elapsed_s": elapsed, **(data.get("usage") or {})},
            raw=data,
        )

    @staticmethod
    def _extract_error(response: requests.Response) -> str:
        try:
            body = response.json()
            if isinstance(body, dict):
                err = body.get("error")
                if isinstance(err, dict):
                    return str(err.get("message") or err)
                if err:
                    return str(err)
                return json.dumps(body)[:300]
        except ValueError:
            pass
        return response.text[:300]


# --------------------------------------------------------------------------- #
# factory
# --------------------------------------------------------------------------- #
_CACHED: LLMProvider | None = None


def build_provider(force_refresh: bool = False) -> LLMProvider:
    global _CACHED
    if _CACHED is not None and not force_refresh:
        return _CACHED
    settings = SETTINGS.llm
    if settings.enabled:
        _CACHED = OpenAICompatProvider(settings)
    else:
        _CACHED = LocalProvider(settings)
    return _CACHED


def provider_status() -> list[dict[str, Any]]:
    """Configuration summary for the Settings page (never exposes the key)."""
    import os

    rows = []
    for name, key_env in (("groq", "GROQ_API_KEY"), ("openai", "OPENAI_API_KEY"), ("gemini", "GEMINI_API_KEY")):
        has_key = bool((os.getenv(key_env) or "").strip())
        rows.append(
            {
                "provider": name,
                "configured": has_key,
                "active": SETTINGS.llm.enabled and SETTINGS.llm.provider == name,
                "help": PROVIDER_HELP.get(name, ""),
            }
        )
    rows.append(
        {
            "provider": "local",
            "configured": not SETTINGS.llm.enabled,
            "active": not SETTINGS.llm.enabled,
            "help": PROVIDER_HELP["local"],
        }
    )
    return rows
