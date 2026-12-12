"""Comprehensive tests for SignalCare Data Science track deliverables and H1-H11 invariants."""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SCRIPTS_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import data_composition_report  # noqa: E402
import eval_metrics  # noqa: E402
import eval_parser_corpus  # noqa: E402
import extract_landmarks  # noqa: E402
import make_corpus  # noqa: E402
import qa_takes  # noqa: E402
import signalcare_reference  # noqa: E402


def test_verbatim_dataset_counts_and_devanagari_integrity() -> None:
    p30 = json.loads((DATA_DIR / "parser_test_30.json").read_text(encoding="utf-8"))
    e17 = json.loads((DATA_DIR / "emergency_cases_17.json").read_text(encoding="utf-8"))
    vt = json.loads((DATA_DIR / "validator_tests.json").read_text(encoding="utf-8"))

    assert len(p30) == 30
    assert len(e17) == 17
    assert len(vt) == 12
    # Ensure PDF OCR vowel-matra spacing bug is absent in Devanagari phrases 29 and 30
    assert p30[28]["phrase"] == "दिन में दो बार खाने के बाद दवाई लें।"
    assert p30[29]["phrase"] == "तीन दिन बाद वापस आइए।"


def test_emergency_rules_17_and_type_guards() -> None:
    em_ok, em_tot, val_ok, val_tot = signalcare_reference.run_suite()
    assert (em_ok, em_tot) == (17, 17)
    assert (val_ok, val_tot) == (12, 12)

    ruleset = signalcare_reference.load_ruleset()
    assert signalcare_reference.evaluate({"signs": ["BREATHLESS"]}, ruleset) == (["R3"], "red")
    # String or bool slot values must not crash or trigger numeric >=
    assert signalcare_reference.evaluate(
        {"signs": ["PAIN"], "location": "stomach", "severity": "4"}, ruleset
    ) == ([], "none")
    assert signalcare_reference.evaluate(
        {"signs": ["PAIN"], "location": "stomach", "severity": True}, ruleset
    ) == ([], "none")
    assert signalcare_reference.evaluate({"signs": ["PAIN"], "location": "stomach"}, ruleset) == (
        [],
        "none",
    )


def test_validator_devanagari_boundaries_and_phrases() -> None:
    # "अनेक" must not match "एक"=1; "दोबारा" must not match "दो"=2
    nums = signalcare_reference.transcript_numbers("अनेक बार दोबारा आइए।")
    assert 1 not in nums
    assert 2 not in nums

    ok_once, _ = signalcare_reference.validate(
        {"type": "MEDICATION", "params": {"per_day": 1, "timing": "after_food"}},
        "Take this syrup once a day after dinner.",
    )
    assert ok_once

    ok_morning_night, _ = signalcare_reference.validate(
        {"type": "MEDICATION", "params": {"per_day": 2, "timing": "after_food", "days": 5}},
        "Take this medicine morning and night after food, and come back after five days.",
    )
    assert ok_morning_night


def test_synthetic_corpus_h1_h2_h3_compliance() -> None:
    rows = [
        json.loads(line)
        for line in (DATA_DIR / "corpus_synthetic.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    held_out = make_corpus.load_held_out()
    assert len(rows) == 172
    assert all(r.get("synthetic") is True for r in rows)

    seen = set()
    for r in rows:
        norm = make_corpus.normalize_phrase(r["text"])
        assert norm not in held_out
        assert norm not in seen
        seen.add(norm)

    assert {r["lang"] for r in rows} == {"en", "hi", "hg"}
    assert len({r["type"] for r in rows}) == 8


def test_eval_metrics_normal_and_zero_division_guards(tmp_path: Path) -> None:
    csv_path = tmp_path / "preds.csv"
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["split", "y_true", "y_pred", "decision"])
        w.writerow(["train", "PAIN", "PAIN", "single"])
        w.writerow(["test", "PAIN", "PAIN", "single"])
        w.writerow(["test", "HELP", "FEVER", "top2"])
        w.writerow(["test", "FEVER", "FEVER", "retry"])

    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        metrics = eval_metrics.compute_metrics(list(csv.DictReader(f)))
    assert metrics["n_test"] == 3
    assert metrics["correct"] == 2
    assert metrics["confident_wrong"] == 0
    assert metrics["confident_wrong_rate"] == 0.0

    # Zero single decisions & empty test split must not raise ZeroDivisionError
    no_singles = [{"split": "test", "y_true": "PAIN", "y_pred": "HELP", "decision": "retry"}]
    m_ns = eval_metrics.compute_metrics(no_singles)
    assert m_ns["confident_wrong_rate"] is None

    m_empty = eval_metrics.compute_metrics([])
    assert m_empty["top1_accuracy"] is None
    assert m_empty["confident_wrong_rate"] is None


def test_qa_takes_and_composition_report(tmp_path: Path) -> None:
    valid_take = tmp_path / "S01_PAIN_01.json"
    valid_take.write_text(
        json.dumps(
            {
                "meta": {
                    "signer_code": "S01",
                    "sign": "PAIN",
                    "take": 1,
                    "source": "team imitation",
                    "handedness": "right",
                    "fluency": "none",
                    "device_lighting": "laptop bright",
                    "fps_src": 30,
                    "n_frames_src": 30,
                },
                "frames": [{"left_hand": [[0.1, 0.2, 0.0]], "right_hand": None}] * 30,
            }
        ),
        encoding="utf-8",
    )
    bad_take = tmp_path / "S01_PAIN_02.json"
    bad_take.write_text(
        json.dumps(
            {
                "meta": {
                    "signer_code": "S01",
                    "sign": "PAIN",
                    "take": 2,
                    "source": "team imitation",
                    "handedness": "right",
                    "fluency": "none",
                    "device_lighting": "dim",
                    "fps_src": 30,
                    "n_frames_src": 30,
                },
                "frames": [{"left_hand": None, "right_hand": None}] * 15
                + [{"left_hand": [[0.1, 0.2, 0.0]], "right_hand": None}] * 15,
            }
        ),
        encoding="utf-8",
    )
    log_path = tmp_path / "collection_log.csv"
    rows = qa_takes.run_qa(tmp_path, log_path)
    assert len(rows) == 2
    assert rows[0]["accepted"] == "true"
    assert rows[1]["accepted"] == "false"
    assert "hands_missing" in rows[1]["reject_reason"]

    rep = data_composition_report.build_composition_report(log_path, DATA_DIR / "signers.csv")
    assert rep["total_accepted"] == 1
    assert rep["total_rejected"] == 1
    assert rep["imitator_share"] == 1.0

    # Empty repo log must report cleanly
    empty_rep = data_composition_report.build_composition_report(
        DATA_DIR / "collection_log.csv", DATA_DIR / "signers.csv"
    )
    assert empty_rep["total_logged"] == 0
    assert empty_rep["imitator_share"] is None


def test_parser_regression_harness_blocks_held_out() -> None:
    with pytest.raises(ValueError, match="H2 violation"):
        eval_parser_corpus.evaluate_corpus(DATA_DIR / "parser_test_30.json")

    summary = eval_parser_corpus.evaluate_corpus(DATA_DIR / "corpus_synthetic.jsonl")
    assert summary["n_rows"] == 172
    assert summary["overall_accuracy"] > 0.9


def test_extract_landmarks_missing_mediapipe_message(tmp_path: Path) -> None:
    dummy_video = tmp_path / "clip.mp4"
    dummy_video.write_bytes(b"")
    with pytest.raises(RuntimeError, match="Missing cv2/mediapipe/numpy"):
        extract_landmarks.extract_video_landmarks(
            video_path=dummy_video, signer="S01", sign="PAIN", take=1
        )


def test_python_and_typescript_rule_parity() -> None:
    ts_test = ROOT / "ts" / "rules_evaluator.test.ts"
    proc = subprocess.run(["node", str(ts_test)], capture_output=True, text=True, check=True)
    assert "17/17" in proc.stdout

    # Verify exact per-case array & level parity between Python and TS via Node one-liner
    node_script = """
    import fs from 'node:fs';
    import { evaluateRules } from './ts/rules_evaluator.ts';
    const ruleset = JSON.parse(fs.readFileSync('./data/rules_r1_r7.json', 'utf8'));
    const cases = JSON.parse(fs.readFileSync('./data/emergency_cases_17.json', 'utf8'));
    const out = cases.map(c => ({ id: c.id, ...evaluateRules(c.input, ruleset) }));
    console.log(JSON.stringify(out));
    """
    ts_proc = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    ts_results = json.loads(ts_proc.stdout)

    ruleset = signalcare_reference.load_ruleset()
    cases = json.loads((DATA_DIR / "emergency_cases_17.json").read_text(encoding="utf-8"))
    for c, ts_res in zip(cases, ts_results, strict=True):
        py_fired, py_level = signalcare_reference.evaluate(c["input"], ruleset)
        assert py_fired == ts_res["fired"]
        assert py_level == ts_res["level"]
