from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional
import os


def _load_dotenv(env_path: Path) -> Dict[str, str]:
    """
    Minimal .env parser so we do not introduce an extra dependency.
    Values are also injected into os.environ if a key is missing.
    """
    data: Dict[str, str] = {}
    if not env_path.exists():
        return data

    for raw_line in env_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        data[key] = value
        os.environ.setdefault(key, value)
    return data


def _to_bool(value: Optional[str], default: bool = False) -> bool:
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _to_int(value: Optional[str], default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"Cannot parse integer from '{value}'") from exc


@dataclass(frozen=True)
class OpenAISettings:
    api_key: str
    model: str


@dataclass(frozen=True)
class OpenRouterSettings:
    api_key: str
    model: str


@dataclass(frozen=True)
class RuntimeSettings:
    environment: str
    enable_reranker: bool
    retrieval_k: int
    openai: Optional[OpenAISettings]
    openrouter: Optional[OpenRouterSettings]


def load_settings(env_path: Path | str = Path(".env")) -> RuntimeSettings:
    """
    Parse .env values into strongly-typed settings.
    """
    env_path = Path(env_path)
    _load_dotenv(env_path)

    environment = os.environ.get("DEVAL_ENVIRONMENT", "dev")
    enable_reranker = _to_bool(
        os.environ.get("DEVAL_ENABLE_RERANKER"), default=False
    )
    retrieval_k = _to_int(os.environ.get("DEVAL_RETRIEVAL_K"), default=4)

    openai_key = os.environ.get("DEVAL_OPENAI_API_KEY")
    openai_model = os.environ.get("DEVAL_OPENAI_MODEL")
    if openai_key and not openai_model:
        openai_model = "gpt-4o-mini"
    openai_settings = (
        OpenAISettings(api_key=openai_key, model=openai_model)
        if openai_key and openai_model
        else None
    )

    openrouter_key = os.environ.get("DEVAL_OPENROUTER_API_KEY")
    openrouter_model = os.environ.get("DEVAL_OPENROUTER_MODEL")
    if openrouter_key and not openrouter_model:
        openrouter_model = "anthropic/claude-3-haiku"
    openrouter_settings = (
        OpenRouterSettings(api_key=openrouter_key, model=openrouter_model)
        if openrouter_key and openrouter_model
        else None
    )

    return RuntimeSettings(
        environment=environment,
        enable_reranker=enable_reranker,
        retrieval_k=retrieval_k,
        openai=openai_settings,
        openrouter=openrouter_settings,
    )


