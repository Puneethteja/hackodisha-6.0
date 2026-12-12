from __future__ import annotations

import re
from typing import Any

from app.services.transcript_parser import normalize, extract_numbers


AFTER_MARKERS = ("after food", "after meals", "after dinner", "after lunch", "after breakfast", "khane ke baad", "khaane ke baad", "खाने के बाद")
BEFORE_MARKERS = ("before food", "before meals", "khane se pehle", "khaane se pehle", "खाने से पहले")


class InstructionValidator:
    def validate(self, card: dict[str, Any], transcript: str) -> tuple[bool, list[str]]:
        normalized = normalize(transcript)
        nums = extract_numbers(transcript)
        params = card.get("params", {})
        reasons: list[str] = []

        for key in ("per_day", "days", "dose_mg", "hours"):
            if key in params:
                value = params[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)) or value not in nums:
                    reasons.append(f"{key}={value} not traceable to transcript")

        if "drug" in params:
            drug = str(params["drug"]).lower().strip()
            pattern = rf"(?<![\w\u0900-\u097f]){re.escape(drug)}(?![\w\u0900-\u097f])"
            if not drug or not re.search(pattern, normalized):
                reasons.append("drug absent from transcript")

        timing = params.get("timing")
        if timing == "after_food" and not any(marker in normalized for marker in AFTER_MARKERS):
            reasons.append("after-food timing unsupported")
        if timing == "before_food" and not any(marker in normalized for marker in BEFORE_MARKERS):
            reasons.append("before-food timing unsupported")

        if card.get("type") == "MEDICATION" and not params:
            reasons.append("MEDICATION card has no supported parameters")

        return not reasons, reasons
