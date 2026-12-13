from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from app.services.instruction_validator import InstructionValidator
from app.services.transcript_parser import TranscriptParser


DATA_DIR = Path(__file__).resolve().parents[4] / "data"


class AdaptionUnavailable(RuntimeError):
    pass


class AdaptionProvider:
    def __init__(self, api_key: str, base_url: str, timeout: float = 15.0):
        self.api_key = api_key
        self.base_url = base_url or "https://api.prod.adaptionlabs.ai"
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.base_url)

    def status(self) -> dict[str, Any]:
        corpus_path = DATA_DIR / "corpus_synthetic.jsonl"
        return {
            "configured": self.configured,
            "integration": "configured_ready" if self.configured else "local_synthetic_corpus_only",
            "synthetic": True,
            "textOnly": True,
            "corpusAvailable": corpus_path.exists(),
            "allowed": "phrase corpus and parser regression data",
            "prohibited": ["sign landmarks", "pose estimation", "ISL video", "sign recognition"],
        }

    async def list_datasets(self) -> dict[str, Any]:
        if not self.configured:
            raise AdaptionUnavailable("Adaption API key is not configured")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                f"{self.base_url.rstrip('/')}/api/v1/datasets",
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()
            return response.json()

    def load_synthetic_corpus(self, corpus_path: Path | None = None) -> list[dict[str, Any]]:
        path = corpus_path or (DATA_DIR / "corpus_synthetic.jsonl")
        if path.name == "parser_test_30.json":
            raise ValueError("H2 violation: held-out parser_test_30.json must never be used by Adaption adapter")
        if not path.exists():
            raise FileNotFoundError(f"Synthetic corpus not found: {path}")
        rows: list[dict[str, Any]] = []
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    row = json.loads(line)
                    if not row.get("synthetic"):
                        raise ValueError(f"H3 violation: corpus row {row.get('id')} missing synthetic=true")
                    rows.append(row)
        return rows

    def run_parser_regression(self, corpus_path: Path | None = None) -> dict[str, Any]:
        rows = self.load_synthetic_corpus(corpus_path)
        parser = TranscriptParser()
        validator = InstructionValidator()
        validated_count = 0
        type_matches = 0
        for row in rows:
            cards = parser.parse(row["text"])
            expected_type = row.get("expected", {}).get("type")
            if any(c["type"] == expected_type for c in cards):
                type_matches += 1
            if cards and all(validator.validate(card, row["text"])[0] for card in cards):
                validated_count += 1
        return {
            "synthetic": True,
            "totalRows": len(rows),
            "typeMatches": type_matches,
            "validatorPassed": validated_count,
        }
