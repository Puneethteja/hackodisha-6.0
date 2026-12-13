from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import websockets


MAX_AUDIO_CHUNK_BYTES = 1024 * 1024  # 1 MB per frame


class GnaniUnavailable(RuntimeError):
    pass


class GnaniStreamSession:
    """Async streaming session against Gnani Vachana wss://api.vachana.ai/stt/v3/stream."""

    def __init__(
        self,
        *,
        ws_url: str,
        api_key: str,
        model: str = "prisma-v3.0",
        language_code: str = "en-IN",
        sample_rate: int = 16000,
        timeout: float = 15.0,
    ):
        self.ws_url = ws_url
        self.api_key = api_key
        self.model = model
        self.language_code = language_code
        self.sample_rate = sample_rate
        self.timeout = timeout
        self._ws = None

    async def connect(self) -> None:
        if not self.api_key or not self.ws_url:
            raise GnaniUnavailable("Gnani Vachana credentials or WebSocket URL are not configured")
        headers = {
            "x-api-key-id": self.api_key,
            "model": self.model,
            "language_code": self.language_code,
            "x-sample-rate": str(self.sample_rate),
        }
        try:
            self._ws = await asyncio.wait_for(
                websockets.connect(self.ws_url, additional_headers=headers),
                timeout=self.timeout,
            )
        except Exception as exc:
            raise GnaniUnavailable(f"Gnani Vachana WebSocket connection failed: {type(exc).__name__}") from exc

    async def send_audio(self, chunk: bytes) -> dict[str, Any] | None:
        if not chunk:
            raise ValueError("Audio chunk cannot be empty")
        if len(chunk) > MAX_AUDIO_CHUNK_BYTES:
            raise ValueError("Audio chunk exceeds 1 MB limit")
        if self._ws is None:
            await self.connect()
        try:
            await asyncio.wait_for(self._ws.send(chunk), timeout=self.timeout)
            raw = await asyncio.wait_for(self._ws.recv(), timeout=self.timeout)
            return json.loads(raw) if isinstance(raw, str) else None
        except asyncio.TimeoutError:
            return None
        except Exception as exc:
            raise GnaniUnavailable(f"Gnani stream error: {type(exc).__name__}") from exc

    async def commit(self) -> dict[str, Any] | None:
        if self._ws is None:
            return None
        try:
            await asyncio.wait_for(self._ws.send(json.dumps({"type": "commit"})), timeout=self.timeout)
            raw = await asyncio.wait_for(self._ws.recv(), timeout=self.timeout)
            return json.loads(raw) if isinstance(raw, str) else None
        except Exception as exc:
            raise GnaniUnavailable(f"Gnani commit error: {type(exc).__name__}") from exc

    async def close(self) -> None:
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
            finally:
                self._ws = None


class GnaniProvider:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        timeout: float = 15.0,
        *,
        ws_url: str = "wss://api.vachana.ai/stt/v3/stream",
        model: str = "prisma-v3.0",
        language_code: str = "en-IN",
        sample_rate: int = 16000,
    ):
        self.api_key = api_key
        self.base_url = base_url or "https://api.vachana.ai"
        self.ws_url = ws_url
        self.model = model
        self.language_code = language_code
        self.sample_rate = sample_rate
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key and (self.ws_url or self.base_url))

    def open_stream(self, language_code: str | None = None) -> GnaniStreamSession:
        return GnaniStreamSession(
            ws_url=self.ws_url,
            api_key=self.api_key,
            model=self.model,
            language_code=language_code or self.language_code,
            sample_rate=self.sample_rate,
            timeout=self.timeout,
        )

    async def transcribe_chunk(self, session_id: str, audio: bytes, *, language_code: str | None = None) -> dict[str, Any]:
        if not self.api_key or not self.base_url:
            raise GnaniUnavailable("Gnani Vachana credentials or provider URL are not configured")
        if not audio:
            raise ValueError("Audio chunk cannot be empty")
        if len(audio) > MAX_AUDIO_CHUNK_BYTES:
            raise ValueError("Audio chunk exceeds 1 MB limit")
        lang = language_code or self.language_code
        headers = {
            "x-api-key-id": self.api_key,
            "model": self.model,
            "language_code": lang,
            "x-sample-rate": str(self.sample_rate),
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url.rstrip('/')}/stt/v3",
                    headers=headers,
                    content=audio,
                )
                response.raise_for_status()
                data = response.json()
                return {
                    "sessionId": session_id,
                    "text": data.get("text") or data.get("transcript"),
                    "language": data.get("language") or lang,
                    "confidence": data.get("confidence"),
                    "provider": "gnani",
                    "status": "real_provider_response",
                }
        except GnaniUnavailable:
            raise
        except Exception as exc:
            raise GnaniUnavailable(f"Gnani Vachana REST error: {type(exc).__name__}") from exc
