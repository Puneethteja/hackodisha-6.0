"""Synthetic-corpus parser regression harness (Task T9, strictly separate from parser_test_30.json)."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Callable

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def baseline_type_classifier(text: str) -> str:
    """Minimal deterministic baseline classifier for harness smoke testing only."""
    t = text.lower()
    if any(k in t for k in ("emergency", "इमरजेंसी")):
        return "EMERGENCY_RETURN"
    if any(k in t for k in ("do not eat", "कुछ न खाएँ", "kuch mat khana")):
        return "FASTING"
    if any(k in t for k in ("follow-up", "review", "फॉलो-अप", "दोबारा दिखाइए")):
        return "FOLLOW_UP"
    if any(k in t for k in ("rest", "आराम", "aaram")):
        return "REST"
    if any(k in t for k in ("water", "fluids", "तरल", "paani")):
        return "FLUIDS"
    if any(k in t for k in ("mg", "tablet", "गोली", "goli", "दवाई")):
        if "bedtime" in t or "सोने से पहले" in t or "sone se pehle" in t:
            return "OTHER"
        return "MEDICATION"
    if any(k in t for k in ("test", "ecg", "scan", "टेस्ट", "ईसीजी", "स्कैन")):
        return "TEST"
    return "OTHER"


def evaluate_corpus(
    corpus_path: Path = DATA_DIR / "corpus_synthetic.jsonl",
    predict_type: Callable[[str], str] = baseline_type_classifier,
) -> dict[str, object]:
    """Evaluate a card-type predictor on the synthetic corpus (blocks held-out test set per H2)."""
    if corpus_path.name == "parser_test_30.json":
        raise ValueError("H2 violation: regression harness must never run on parser_test_30.json")

    with open(corpus_path, "r", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]

    per_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    total_ok = 0
    for r in rows:
        if not r.get("synthetic"):
            raise ValueError(f"H3 violation: row {r.get('id')} missing synthetic=true")
        expected_type = r["expected"]["type"]
        pred_type = predict_type(r["text"])
        hit = int(pred_type == expected_type)
        total_ok += hit
        per_type[expected_type][0] += hit
        per_type[expected_type][1] += 1

    return {
        "n_rows": len(rows),
        "overall_accuracy": (total_ok / len(rows)) if rows else 0.0,
        "per_type": {k: f"{a}/{b}" for k, (a, b) in sorted(per_type.items())},
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Run parser regression harness on synthetic corpus.")
    ap.add_argument("--corpus", type=Path, default=DATA_DIR / "corpus_synthetic.jsonl")
    args = ap.parse_args()
    summary = evaluate_corpus(args.corpus)
    print(json.dumps(summary, indent=2))
