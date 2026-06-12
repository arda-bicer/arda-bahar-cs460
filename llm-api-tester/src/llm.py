"""Thin wrapper around the chat LLM with safe JSON parsing.

The wrapper degrades gracefully: if langchain-openai is not installed or no API
key is configured, ``available`` is False and callers fall back to the
deterministic heuristic generator. This guarantees the pipeline always runs.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

from .config import Config


def _extract_json(text: str) -> Any:
    """Pull the first JSON value out of an LLM response (handles code fences)."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    # Try direct parse first
    try:
        return json.loads(text)
    except Exception:
        pass
    # Fall back to the largest {...} or [...] span
    for opener, closer in (("[", "]"), ("{", "}")):
        start, end = text.find(opener), text.rfind(closer)
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except Exception:
                continue
    raise ValueError("No JSON found in LLM response")


class LLMClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._llm = None
        self.available = False
        if not cfg.use_llm:
            return
        try:
            from langchain_openai import ChatOpenAI

            self._llm = ChatOpenAI(
                model=cfg.model,
                api_key=cfg.openai_api_key,
                base_url=cfg.base_url or None,   # set for Groq/Gemini/OpenRouter, etc.
                temperature=0.2,
                timeout=60,
            )
            self.available = True
        except Exception as exc:  # missing package / bad config
            print(f"[llm] LLM unavailable, using heuristic fallback: {exc}")
            self.available = False

    def _call(self, system: str, user: str) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage

        resp = self._llm.invoke([SystemMessage(content=system), HumanMessage(content=user)])
        return resp.content if isinstance(resp.content, str) else str(resp.content)

    # -- public API -----------------------------------------------------------
    def generate_cases(self, op_brief: str) -> Optional[list[dict]]:
        if not self.available:
            return None
        system = (
            "You are an expert API test engineer. Given one OpenAPI operation, "
            "produce a diverse set of black-box test cases that probe the "
            "operation's contract: a valid happy-path case, plus negative cases "
            "for missing required inputs, wrong types, constraint violations "
            "(e.g. negative numbers where a minimum is declared), non-existent "
            "resources, and any business rules implied by the description "
            "(e.g. pagination limits). Respond with ONLY a JSON array. Each "
            "element must have keys: name, scenario (one of: valid, not_found, "
            "missing_required, wrong_type, constraint_violation, pagination, "
            "server_error), path_params (object), query_params (object), body "
            "(object or null), expected_status (int), assertions (array of "
            "objects like {\"type\":\"max_array_len\",\"path\":\"users\",\"value\":1}), "
            "and rationale (string)."
        )
        try:
            raw = self._call(system, op_brief)
            data = _extract_json(raw)
            return data if isinstance(data, list) else None
        except Exception as exc:
            print(f"[llm] generation failed, falling back: {exc}")
            return None

    def explain_failure(self, context: str) -> Optional[dict]:
        if not self.available:
            return None
        system = (
            "You are a senior backend engineer doing root-cause analysis on an "
            "automated API test failure. Given the request, the expected vs "
            "actual response, and the contract excerpt, respond with ONLY a JSON "
            "object with keys: severity (low|medium|high), hypothesis (likely "
            "root cause in 1-2 sentences), suggested_fix (concrete code-level fix)."
        )
        try:
            raw = self._call(system, context)
            data = _extract_json(raw)
            return data if isinstance(data, dict) else None
        except Exception as exc:
            print(f"[llm] debug analysis failed, falling back: {exc}")
            return None
