from __future__ import annotations

import re
from typing import Any


DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NUM_WORDS = {
    "once": 1, "one": 1, "ek": 1, "एक": 1,
    "twice": 2, "two": 2, "do": 2, "दो": 2,
    "three": 3, "teen": 3, "तीन": 3, "thrice": 3,
    "four": 4, "char": 4, "चार": 4,
    "five": 5, "paanch": 5, "panch": 5, "पाँच": 5, "पांच": 5,
    "six": 6, "chhah": 6, "chhe": 6, "छह": 6, "छः": 6,
    "seven": 7, "saat": 7, "सात": 7,
    "eight": 8, "aath": 8, "आठ": 8,
    "nine": 9, "nau": 9, "नौ": 9,
    "ten": 10, "das": 10, "दस": 10,
}

KNOWN_DRUGS = (
    "paracetamol",
    "ibuprofen",
    "aspirin",
    "amoxicillin",
    "cetirizine",
    "azithromycin",
    "pantoprazole",
    "metformin",
)


def normalize(text: str) -> str:
    return text.lower().translate(DEVANAGARI_DIGITS)


def extract_numbers(text: str) -> set[int]:
    normalized = normalize(text)
    values = {int(value) for value in re.findall(r"\d+", normalized)}
    for word, value in NUM_WORDS.items():
        if re.search(rf"(?<![\w\u0900-\u097f]){re.escape(word)}(?![\w\u0900-\u097f])", normalized):
            values.add(value)
    if re.search(r"\b(?:week|hafte|h?afte)\b|हफ्ते|हफ़्ते|सप्ताह", normalized):
        values.add(7)
    if re.search(r"morning and night|subah aur raat|subah shaam|सुबह और रात|सुबह शाम", normalized):
        values.add(2)
    return values


class TranscriptParser:
    def parse(self, transcript: str) -> list[dict[str, Any]]:
        text = transcript.strip()
        normalized = normalize(text)
        cards: list[dict[str, Any]] = []
        nums = sorted(extract_numbers(text))

        medication_markers = (
            "take ", "लें", "lena", "len ", "दवाई", "गोली", "goli",
            "medicine", "tablet", "capsule", "ointment", "syrup",
        )
        med_params: dict[str, Any] = {}
        is_medication = any(marker in normalized for marker in medication_markers) or any(
            re.search(rf"\b{drug}\b", normalized) for drug in KNOWN_DRUGS
        )

        if is_medication:
            drug_match = re.search(
                rf"\b({'|'.join(KNOWN_DRUGS)})\b",
                normalized,
            )
            if drug_match:
                med_params["drug"] = drug_match.group(1)

            dose_match = re.search(r"\b(\d+)\s*(?:mg|milligram)", normalized)
            if dose_match:
                med_params["dose_mg"] = int(dose_match.group(1))

            if re.search(r"once|एक बार|one time|\b1\s*(?:time|baar|बार)", normalized):
                med_params["per_day"] = 1
            elif re.search(
                r"twice|two times|दो बार|morning and night|subah aur raat|subah shaam|सुबह और रात|सुबह शाम|din mein do baar|दिन में दो बार|\b2\s*(?:times?|baar|बार)",
                normalized,
            ):
                med_params["per_day"] = 2
            elif re.search(r"three times|तीन बार|teen baar|thrice|three daily|\b3\s*(?:times?|baar|बार)", normalized):
                med_params["per_day"] = 3

            if any(
                m in normalized
                for m in (
                    "after food", "after dinner", "after lunch", "after breakfast",
                    "after meals", "खाने के बाद", "khane ke baad", "khaane ke baad",
                )
            ):
                med_params["timing"] = "after_food"
            elif any(
                m in normalized
                for m in (
                    "before food", "before meals", "खाने से पहले", "khane se pehle", "khaane se pehle",
                )
            ):
                med_params["timing"] = "before_food"

            if re.search(r"(?:day|days|din|दिन)", normalized):
                for candidate in nums:
                    if candidate not in (med_params.get("per_day"), med_params.get("dose_mg")):
                        med_params["days"] = candidate
                        break

            cards.append({
                "type": "MEDICATION",
                "params": med_params,
                "sourceSpan": text,
                "validated": False,
                "doctorApproved": False,
                "verify_manually": True,
            })

        follow_up_triggered = bool(
            re.search(
                r"come back|return|follow[\s-]?up|review|wapas|dobara|वापस|दोबारा|फॉलो-अप",
                normalized,
            )
        )
        if follow_up_triggered:
            fu_params: dict[str, Any] = {}
            if re.search(r"\b(?:week|hafte)\b|हफ्ते|हफ़्ते|सप्ताह", normalized) and 7 in nums:
                fu_params["days"] = 7
            else:
                candidates = [
                    n for n in nums
                    if n not in (med_params.get("per_day"), med_params.get("dose_mg"))
                ]
                if candidates:
                    fu_params["days"] = candidates[0]
            if fu_params:
                cards.append({
                    "type": "FOLLOW_UP",
                    "params": fu_params,
                    "sourceSpan": text,
                    "validated": False,
                    "doctorApproved": False,
                    "verify_manually": True,
                })

        if not cards:
            cards.append({
                "type": "GENERAL",
                "params": {"text": text},
                "sourceSpan": text,
                "validated": False,
                "doctorApproved": False,
                "verify_manually": True,
            })
        return cards
