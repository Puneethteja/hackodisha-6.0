import json
from pathlib import Path

from app.services.rule_engine import RuleEngine
from app.services.instruction_validator import InstructionValidator


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def test_all_canonical_emergency_scenarios():
    engine = RuleEngine(DATA / "rules_r1_r7.json")
    cases = json.loads((DATA / "emergency_cases_17.json").read_text(encoding="utf-8"))
    passed = 0
    for case in cases:
        result = engine.evaluate(case["input"])
        if sorted(result["fired"]) == sorted(case["expected_rules"]) and result["level"] == case["expected_level"]:
            passed += 1
    assert passed == 17


def test_canonical_validator_cases():
    validator = InstructionValidator()
    tests = json.loads((DATA / "validator_tests.json").read_text(encoding="utf-8"))
    passed = 0
    for test in tests:
        ok, _ = validator.validate(test["card"], test["transcript"])
        if ok is test["expected_valid"]:
            passed += 1
    assert passed == 12
