from __future__ import annotations

import json
import re
from typing import Any

import httpx


class FeatherlessUnavailable(RuntimeError):
    pass


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else cleaned


class FeatherlessProvider:
    def __init__(self, api_key: str, base_url: str, model: str, timeout: float = 15.0, retries: int = 2):
        self.api_key = api_key
        self.base_url = base_url or "https://api.featherless.ai/v1"
        self.model = model
        self.timeout = timeout
        self.retries = retries

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.model)

    async def draft_cards(self, transcript: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.api_key:
            raise FeatherlessUnavailable("FeatherlessAI API key is not configured")
        if not self.model:
            raise FeatherlessUnavailable("FeatherlessAI model is not configured")

        user_prompt = transcript
        if context:
            safe_ctx = json.dumps(context, ensure_ascii=False)
            user_prompt = f"Transcript: {transcript}\nContext: {safe_ctx}"

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Extract only explicit doctor instruction card fields from the source transcript. "
                        "Never diagnose, never prescribe, never invent drug names, dosages, or timings not present in the transcript. "
                        'Return strict JSON object: {"cards": [{"type": "MEDICATION|FOLLOW_UP|GENERAL", "params": {...}, "sourceSpan": "..."}]}.'
                    ),
                },
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
            "max_tokens": 512,
        }
        last_error: Exception | None = None
        for _ in range(max(1, self.retries)):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        f"{self.base_url.rstrip('/')}/chat/completions",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json=payload,
                    )
                    response.raise_for_status()
                    data = response.json()
                    content = data["choices"][0]["message"]["content"]
                    parsed = json.loads(_strip_json_fences(content))
                    cards = parsed.get("cards")
                    if not isinstance(cards, list):
                        raise ValueError("Provider returned no cards array")
                    return {"cards": cards, "provider": "llm", "real_provider_response": True}
            except Exception as exc:
                last_error = exc
        raise FeatherlessUnavailable(f"FeatherlessAI request failed: {type(last_error).__name__}")
