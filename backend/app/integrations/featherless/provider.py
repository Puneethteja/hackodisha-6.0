from __future__ import annotations

from typing import Any

import httpx


class FeatherlessUnavailable(RuntimeError):
    pass


class FeatherlessProvider:
    def __init__(self, api_key: str, base_url: str, model: str, timeout: float = 15.0, retries: int = 2):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout = timeout
        self.retries = retries

    async def draft_cards(self, transcript: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.api_key:
            raise FeatherlessUnavailable("FeatherlessAI API key is not configured")
        if not self.model:
            raise FeatherlessUnavailable("FeatherlessAI model is not configured")

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "Extract only explicit doctor instruction card fields from the source transcript. Never diagnose or prescribe. Return JSON with cards[].",
                },
                {"role": "text", "content": transcript},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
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
                    import json
                    parsed = json.loads(content)
                    cards = parsed.get("cards")
                    if not isinstance(cards, list):
                        raise ValueError("Provider returned no cards array")
                    return {"cards": cards, "provider": "llm", "real_provider_response": True}
            except Exception as exc:
                last_error = exc
        raise FeatherlessUnavailable(f"FeatherlessAI request failed: {type(last_error).__name__}")
