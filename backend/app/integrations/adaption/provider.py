from __future__ import annotations

from pathlib import Path
from typing import Any


class AdaptionProvider:
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key
        self.base_url = base_url

    def status(self) -> dict[str, Any]:
        return {
            "configured": bool(self.api_key and self.base_url),
            "integration": "not_started_without_provider_details",
            "synthetic": True,
            "textOnly": True,
            "allowed": "phrase corpus and parser regression data",
            "prohibited": ["sign landmarks", "pose estimation", "ISL video", "sign recognition"],
        }
