from __future__ import annotations

import asyncio
from typing import Any

import httpx


class GnaniUnavailable(RuntimeError):
    pass


class GnaniProvider:
    def __init__(self, api_key: str, base_url: str, timeout: float = 15.0):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout

    async def transcribe_chunk(self, session_id: str, audio: bytes) -> dict[str, Any]:
        if not self.api_key or not self.base_url:
            raise GnaniUnavailable("Gnani Vachana credentials or provider URL are not configured")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url.rstrip('/')}/transcriptions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                content=audio,
            )
            response.raise_for_status()
            data = response.json()
            return {
                "sessionId": session_id,
                "text": data.get("text"),
                "language": data.get("language"),
                "provider": "gnani",
                "status": "real_provider_response",
            }
