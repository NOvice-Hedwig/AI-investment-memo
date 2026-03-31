from __future__ import annotations

import json
import re
from typing import Any

from openai import OpenAI

from app.core.config import settings


class LLMClient:
    def __init__(self) -> None:
        self.client = OpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None

    def _extract_json(self, text: str) -> dict[str, Any]:
        cleaned = text.strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if not match:
                raise
            return json.loads(match.group(0))

    def complete_json(self, *, system_prompt: str, user_prompt: str, fallback: dict[str, Any]) -> dict[str, Any]:
        if settings.use_mock_llm or not self.client:
            return fallback

        try:
            response = self.client.responses.create(
                model=settings.openai_model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            text = getattr(response, "output_text", "") or ""
            if not text:
                return fallback
            return self._extract_json(text)
        except Exception:
            return fallback


llm_client = LLMClient()
