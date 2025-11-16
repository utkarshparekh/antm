"""
Entry point helpers for the fresh workflow.

Running this module will ensure .env settings are parsed and both
OpenAI/OpenRouter clients are available for downstream components.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from .core.settings import RuntimeSettings, load_settings
from .core.llm_clients import LLMClient, build_llm_clients


class BootstrapContext:
    def __init__(self, settings: RuntimeSettings, llms: Dict[str, LLMClient]):
        self.settings = settings
        self.llms = llms


def bootstrap(env_path: Path | str = Path(".env")) -> BootstrapContext:
    settings = load_settings(env_path=env_path)
    llms = build_llm_clients(settings.openai, settings.openrouter)
    return BootstrapContext(settings=settings, llms=llms)


if __name__ == "__main__":
    ctx = bootstrap()
    print("Environment:", ctx.settings.environment)
    print("LLM providers:", ", ".join(ctx.llms.keys()))


