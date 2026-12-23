"""Unified LLM client supporting OpenAI via HTTPX with offline deterministic fallback."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

import httpx

from platform.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Calls configured LLM provider or falls back to deterministic heuristics."""

    def __init__(self) -> None:
        self.api_key = settings.openai_api_key
        self.model = settings.openai_model

    @property
    def is_live_llm_available(self) -> bool:
        return bool(self.api_key) and not self.api_key.startswith("sk-your-")

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Request a structured JSON response from the LLM, or return fallback."""
        if not self.is_live_llm_available:
            return fallback

        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "temperature": 0.2,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)
        except Exception as exc:
            logger.warning("Live LLM JSON completion failed (%s); using fallback.", exc)
            return fallback

    def complete_text(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback: str,
    ) -> str:
        """Request a plain-text/Markdown completion from the LLM, or return fallback."""
        if not self.is_live_llm_available:
            return fallback

        try:
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "temperature": 0.3,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            logger.warning("Live LLM text completion failed (%s); using fallback.", exc)
            return fallback
