"""Runtime configuration and LLM-mode resolution."""
from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:  # dotenv is optional
    pass


@dataclass
class Config:
    openai_api_key: str = ""
    model: str = "gpt-4o-mini"
    base_url: str = ""          # OpenAI-compatible endpoint (Groq, Gemini, etc.); blank = OpenAI
    mode: str = "auto"          # "llm" | "mock" | "auto"
    max_iterations: int = 2     # LangGraph refine-loop budget
    request_timeout: float = 10.0

    @property
    def use_llm(self) -> bool:
        if self.mode == "llm":
            return True
        if self.mode == "mock":
            return False
        # auto: use the LLM only when a key is actually present
        return bool(self.openai_api_key)


def load_config() -> Config:
    return Config(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        model=os.getenv("LLM_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        base_url=os.getenv("LLM_BASE_URL", "").strip(),
        mode=(os.getenv("LLM_MODE", "").strip() or "auto"),
    )
