"""
DataMind AI - central configuration.

All runtime knobs live here so that the rest of the code never reads
``os.environ`` directly.  Credentials are only ever read from environment
variables (or a local ``.env`` file) and are never written to disk by the app.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv is optional but recommended
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except Exception:  # pragma: no cover - dotenv missing should not crash the app
    pass


BASE_DIR = Path(__file__).resolve().parent
SAMPLE_DIR = BASE_DIR / "data" / "samples"
TMP_DIR = BASE_DIR / "data" / "tmp"


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "y"}


@dataclass(frozen=True)
class LLMSettings:
    """Resolved provider configuration."""

    provider: str = "local"
    model: str = ""
    api_key: str = ""
    base_url: str = ""
    temperature: float = 0.2
    max_tokens: int = 1200
    timeout_seconds: int = 60
    enabled: bool = False

    @property
    def label(self) -> str:
        if not self.enabled:
            return "Local analysis mode (no LLM)"
        return f"{self.provider} · {self.model}"


@dataclass(frozen=True)
class Settings:
    app_name: str = "DataMind AI"
    tagline: str = "Your Intelligent Data Analyst"
    version: str = "1.0.0"

    # ---- uploads ----
    max_file_size_mb: int = 250
    allowed_extensions: tuple[str, ...] = (
        ".csv",
        ".xlsx",
        ".xlsm",
        ".xls",
        ".json",
        ".txt",
        ".tsv",
        ".pdf",
        ".docx",
    )
    max_sheets: int = 25
    preview_rows: int = 100
    max_chat_rows: int = 5000
    max_rows: int = 500_000

    # ---- analysis ----
    max_numeric_columns_for_correlation: int = 25
    outlier_z_threshold: float = 3.0
    outlier_iqr_multiplier: float = 1.5
    max_insights: int = 12
    max_chart_categories: int = 15

    # ---- agent ----
    agent_max_iterations: int = 6
    agent_max_rows_returned: int = 50

    # ---- llm ----
    llm: LLMSettings = field(default_factory=LLMSettings)

    # ---- flags ----
    allow_external_processing: bool = False
    ocr_enabled: bool = False
    log_level: str = "INFO"


def _resolve_llm() -> LLMSettings:
    requested = (os.getenv("LLM_PROVIDER") or "auto").strip().lower()

    candidates = {
        "groq": {
            "key_env": "GROQ_API_KEY",
            "model_env": "GROQ_MODEL",
            "default_model": "llama-3.3-70b-versatile",
            "base_url": "https://api.groq.com/openai/v1",
        },
        "openai": {
            "key_env": "OPENAI_API_KEY",
            "model_env": "OPENAI_MODEL",
            "default_model": "gpt-4o-mini",
            "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        },
        "gemini": {
            "key_env": "GEMINI_API_KEY",
            "model_env": "GEMINI_MODEL",
            "default_model": "gemini-2.0-flash",
            "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        },
    }

    order = [requested] if requested not in {"auto", "local", "none"} else ["groq", "openai", "gemini"]
    if requested in {"local", "none"}:
        return LLMSettings()

    for name in order:
        cfg = candidates.get(name)
        if not cfg:
            continue
        key = (os.getenv(cfg["key_env"]) or "").strip()
        if not key:
            continue
        return LLMSettings(
            provider=name,
            model=(os.getenv(cfg["model_env"]) or cfg["default_model"]).strip(),
            api_key=key,
            base_url=cfg["base_url"],
            temperature=_env_float("LLM_TEMPERATURE", 0.2),
            max_tokens=_env_int("LLM_MAX_TOKENS", 1200),
            timeout_seconds=_env_int("LLM_TIMEOUT_SECONDS", 60),
            enabled=True,
        )

    return LLMSettings()


def _build_settings() -> Settings:
    return Settings(
        max_file_size_mb=_env_int("MAX_FILE_SIZE_MB", 250),
        preview_rows=_env_int("PREVIEW_ROWS", 100),
        max_chat_rows=_env_int("MAX_CHAT_ROWS", 5000),
        max_rows=max(1_000, _env_int("MAX_ROWS", 500_000)),
        max_insights=_env_int("MAX_INSIGHTS", 12),
        max_chart_categories=_env_int("MAX_CHART_CATEGORIES", 15),
        agent_max_iterations=_env_int("AGENT_MAX_ITERATIONS", 6),
        agent_max_rows_returned=_env_int("AGENT_MAX_ROWS_RETURNED", 50),
        allow_external_processing=_env_bool("ALLOW_EXTERNAL_PROCESSING", False),
        ocr_enabled=_env_bool("OCR_ENABLED", False),
        log_level=(os.getenv("LOG_LEVEL") or "INFO").upper(),
        llm=_resolve_llm(),
    )


SETTINGS = _build_settings()

PROVIDER_HELP = {
    "groq": "LLM_PROVIDER=groq + GROQ_API_KEY (free tier: https://console.groq.com/keys)",
    "openai": "LLM_PROVIDER=openai + OPENAI_API_KEY (https://platform.openai.com/api-keys)",
    "gemini": "LLM_PROVIDER=gemini + GEMINI_API_KEY (https://aistudio.google.com/apikey)",
    "local": "No key needed - deterministic local analysis engine is used.",
}
