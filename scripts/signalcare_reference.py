"""Reference implementation for SignalCare emergency rules R1-R7 and transcript validator."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_RULES_PATH = DATA_DIR / "rules_r1_r7.json"

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

NUM_WORDS: dict[str, int] = {
    "once": 1,
    "one": 1,
    "ek": 1,
    "एक": 1,
    "two": 2,
    "do": 2,
    "दो": 2,
    "twice": 2,
    "three": 3,
    "teen": 3,
    "तीन": 3,
    "thrice": 3,
    "four": 4,
    "char": 4,
    "चार": 4,
    "five": 5,
    "paanch": 5,
    "panch": 5,
    "पाँच": 5,
    "पांच": 5,
    "six": 6,
    "chhah": 6,
    "chhe": 6,
    "छह": 6,
    "छः": 6,
    "seven": 7,
    "saat": 7,
    "सात": 7,
    "eight": 8,
    "aath": 8,
    "आठ": 8,
    "nine": 9,
    "nau": 9,
    "नौ": 9,
    "ten": 10,
    "das": 10,
    "दस": 10,
}

AFTER_MARKERS = (
    "after food",
    "after meals",
    "after dinner",
    "after lunch",
    "after breakfast",
    "khane ke baad",
    "khaane ke baad",
    "खाने के बाद",
)

BEFORE_MARKERS = (
    "before food",
    "before meals",
    "khane se pehle",
    "khaane se pehle",
    "खाने से पहले",
)

WEEK_MARKERS = ("week", "hafte", "हफ्ते", "हफ़्ते", "सप्ताह")
TWICE_PHRASE_MARKERS = ("morning and night", "subah aur raat", "subah shaam", "सुबह और रात", "सुबह शाम")

# Treat both ASCII word chars and Devanagari block (including matras/marks) as word characters
# so regex boundaries never split inside Devanagari words like "दोबारा" or "अनेक".
_WORD_CHAR = r"[\w\u0900-\u097f]"


def load_ruleset(path: Path = DEFAULT_RULES_PATH) -> dict[str, Any]:
    """Load the draft R1-R7 ruleset JSON with UTF-8 encoding."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def match(condition: dict[str, Any], state: dict[str, Any]) -> bool:
    """Evaluate a single rule condition node against patient session state."""
    if "all" in condition:
        return all(match(sub, state) for sub in condition["all"])
    if "any" in condition:
        return any(match(sub, state) for sub in condition["any"])
    if "sign" in condition:
        signs = state.get("signs") or []
        return condition["sign"] in signs
    if "slot" in condition:
        val = state.get(condition["slot"])
        if val is None:
            return False
        if "eq" in condition:
            return val == condition["eq"]
        if "gte" in condition:
            return _is_number(val) and val >= condition["gte"]
        return False
    if "failed_attempts_gte" in condition:
        attempts = state.get("failed_attempts", 0)
        return _is_number(attempts) and attempts >= condition["failed_attempts_gte"]
    if "interpreter_button" in condition:
        return bool(state.get("interpreter_button", False)) is bool(condition["interpreter_button"])
    return False


def evaluate(state: dict[str, Any], ruleset: dict[str, Any] | None = None) -> tuple[list[str], str]:
    """Evaluate all rules and return (fired_rule_ids, highest_alert_level)."""
    active_ruleset = ruleset if ruleset is not None else load_ruleset()
    rules = active_ruleset.get("rules", [])
    fired = [r["id"] for r in rules if match(r["when"], state)]
    levels = {r["level"] for r in rules if r["id"] in fired}
    level = "red" if "red" in levels else "amber" if "amber" in levels else "none"
    return fired, level


def transcript_numbers(transcript: str) -> set[int]:
    """Extract numeric values from digits, Devanagari numerals, and EN/HI/HG number words."""
    normalized = transcript.lower().translate(DEVANAGARI_DIGITS)
    nums = {int(x) for x in re.findall(r"\d+", normalized)}
    for word, val in NUM_WORDS.items():
        pattern = rf"(?<!{_WORD_CHAR}){re.escape(word)}(?!{_WORD_CHAR})"
        if re.search(pattern, normalized):
            nums.add(val)
    if any(w in normalized for w in WEEK_MARKERS):
        nums.add(7)
    if any(p in normalized for p in TWICE_PHRASE_MARKERS):
        nums.add(2)
    return nums


def validate(card: dict[str, Any], transcript: str) -> tuple[bool, list[str]]:
    """Validate structured card parameters against doctor speech transcript."""
    normalized = transcript.lower().translate(DEVANAGARI_DIGITS)
    nums = transcript_numbers(normalized)
    params = card.get("params", {})
    reasons: list[str] = []

    for key in ("per_day", "days", "dose_mg", "hours"):
        if key in params and params[key] not in nums:
            reasons.append(f"{key}={params[key]} not in transcript")

    if "drug" in params:
        drug = str(params["drug"]).lower().strip()
        drug_pat = rf"(?<!{_WORD_CHAR}){re.escape(drug)}(?!{_WORD_CHAR})"
        if not drug or not re.search(drug_pat, normalized):
            reasons.append("drug absent")

    timing = params.get("timing")
    if timing == "after_food" and not any(m in normalized for m in AFTER_MARKERS):
        reasons.append("after-food unsupported")
    if timing == "before_food" and not any(m in normalized for m in BEFORE_MARKERS):
        reasons.append("before-food unsupported")

    return (not reasons), reasons


def run_suite() -> tuple[int, int, int, int]:
    """Run all emergency scenarios and validator tests from JSON files."""
    ruleset = load_ruleset()
    with open(DATA_DIR / "emergency_cases_17.json", "r", encoding="utf-8") as f:
        cases = json.load(f)
    with open(DATA_DIR / "validator_tests.json", "r", encoding="utf-8") as f:
        vtests = json.load(f)

    em_pass = 0
    for c in cases:
        fired, level = evaluate(c["input"], ruleset)
        if sorted(fired) == sorted(c["expected_rules"]) and level == c["expected_level"]:
            em_pass += 1

    val_pass = 0
    for vt in vtests:
        ok, _ = validate(vt["card"], vt["transcript"])
        if ok is vt["expected_valid"]:
            val_pass += 1

    return em_pass, len(cases), val_pass, len(vtests)


if __name__ == "__main__":
    em_ok, em_tot, val_ok, val_tot = run_suite()
    print(f"Emergency rules: {em_ok}/{em_tot}")
    print(f"Validator: {val_ok}/{val_tot}")
