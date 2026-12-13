from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class RuleEngine:
    def __init__(self, rules_path: Path | None = None):
        if rules_path is None:
            repo_rules = Path(__file__).resolve().parents[3] / "data" / "rules_r1_r7.json"
            bundled_rules = Path(__file__).resolve().parents[1] / "data" / "rules_r1_r7.json"
            rules_path = repo_rules if repo_rules.exists() else bundled_rules
        self.rules_path = rules_path
        self.ruleset = self.load()

    def load(self) -> dict[str, Any]:
        with open(self.rules_path, "r", encoding="utf-8") as handle:
            ruleset = json.load(handle)
        self.validate(ruleset)
        return ruleset

    @staticmethod
    def validate(ruleset: dict[str, Any]) -> None:
        if not isinstance(ruleset, dict) or "rules" not in ruleset:
            raise ValueError("Invalid ruleset: rules array is required")
        if not isinstance(ruleset["rules"], list):
            raise ValueError("Invalid ruleset: rules must be an array")
        for rule in ruleset["rules"]:
            if not isinstance(rule, dict) or not {"id", "when", "level"} <= set(rule):
                raise ValueError("Invalid rule structure")
            if rule["level"] not in {"red", "amber"}:
                raise ValueError("Invalid rule level")

    def match(self, condition: dict[str, Any], state: dict[str, Any]) -> bool:
        if "all" in condition:
            return all(self.match(sub, state) for sub in condition["all"])
        if "any" in condition:
            return any(self.match(sub, state) for sub in condition["any"])
        if "sign" in condition:
            return condition["sign"] in (state.get("signs") or [])
        if "slot" in condition:
            value = state.get(condition["slot"])
            if value is None:
                return False
            if "eq" in condition:
                if isinstance(value, str) and isinstance(condition["eq"], str):
                    return value.strip().lower() == condition["eq"].strip().lower()
                return value == condition["eq"]
            if "gte" in condition:
                return _is_number(value) and value >= condition["gte"]
            return False
        if "failed_attempts_gte" in condition:
            attempts = state.get("failed_attempts", 0)
            return _is_number(attempts) and attempts >= condition["failed_attempts_gte"]
        if "interpreter_button" in condition:
            return bool(state.get("interpreter_button", False)) is bool(condition["interpreter_button"])
        return False

    def evaluate(self, state: dict[str, Any]) -> dict[str, Any]:
        fired_rules = [rule for rule in self.ruleset["rules"] if self.match(rule["when"], state)]
        fired = [rule["id"] for rule in fired_rules]
        levels = {rule["level"] for rule in fired_rules}
        level = "red" if "red" in levels else "amber" if "amber" in levels else "none"
        return {
            "fired": fired,
            "level": level,
            "version": self.ruleset.get("version", "unknown"),
            "clinicianReviewed": bool(self.ruleset.get("clinicianReviewed", False)),
            "draftNotice": "Draft rules pending clinician review",
        }

    def get_rule(self, rule_id: str) -> dict[str, Any] | None:
        return next((rule for rule in self.ruleset.get("rules", []) if rule.get("id") == rule_id), None)


def build_session_state(session: dict[str, Any], slots: list[dict[str, Any]]) -> dict[str, Any]:
    confirmed = [slot for slot in slots if slot.get("confirmed") is True]
    signs = [
        str(slot["value"]).strip().upper()
        for slot in confirmed
        if slot.get("name") in {"symptom", "sign"} and isinstance(slot.get("value"), str)
    ]
    state: dict[str, Any] = {
        "signs": signs,
        "failed_attempts": session.get("failedAttempts", 0),
        "interpreter_button": session.get("interpreterButton", False),
    }
    for slot in confirmed:
        name = slot["name"]
        value = slot["value"]
        if name == "failed_attempts" and _is_number(value):
            state["failed_attempts"] = max(int(state["failed_attempts"]), int(value))
        elif name == "interpreter_button" and isinstance(value, bool):
            state["interpreter_button"] = state["interpreter_button"] or value
        else:
            state[name] = value
    return state
