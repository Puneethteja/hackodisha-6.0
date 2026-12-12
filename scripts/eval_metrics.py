"""Compute unseen-signer sign recognition metrics from predictions CSV."""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def compute_metrics(rows: list[dict[str, str]]) -> dict[str, Any]:
    """Compute test-split accuracy, per-class counts, confusion pairs, and gating rates."""
    test = [r for r in rows if r.get("split") == "test"]
    n = len(test)
    correct = sum(r["y_true"] == r["y_pred"] for r in test)

    per_class: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    confusion: Counter[tuple[str, str]] = Counter()
    for r in test:
        per_class[r["y_true"]][1] += 1
        per_class[r["y_true"]][0] += int(r["y_true"] == r["y_pred"])
        if r["y_true"] != r["y_pred"]:
            confusion[(r["y_true"], r["y_pred"])] += 1

    singles = [r for r in test if r.get("decision") == "single"]
    confident_wrong = sum(r["y_true"] != r["y_pred"] for r in singles)
    gating_counts = Counter(r.get("decision", "unknown") for r in test)

    return {
        "n_test": n,
        "correct": correct,
        "top1_accuracy": (correct / n) if n else None,
        "per_class": {k: f"{a}/{b}" for k, (a, b) in sorted(per_class.items())},
        "confusion": dict(confusion),
        "n_single": len(singles),
        "confident_wrong": confident_wrong,
        "confident_wrong_rate": (confident_wrong / len(singles)) if singles else None,
        "gating": {k: f"{v / n:.1%}" for k, v in gating_counts.items()} if n else {},
    }


def main(csv_path: Path) -> None:
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    m = compute_metrics(rows)

    top1_str = f"{m['top1_accuracy']:.1%}" if m["top1_accuracy"] is not None else "N/A (0 test rows)"
    cw_str = (
        f"{m['confident_wrong_rate']:.1%}"
        if m["confident_wrong_rate"] is not None
        else "N/A (0 single decisions)"
    )
    print(f"Unseen-signer top-1: {m['correct']}/{m['n_test']} = {top1_str}")
    print("Per-class:", m["per_class"])
    print("Confusion:", m["confusion"])
    print(f"Confident-wrong: {m['confident_wrong']}/{m['n_single']} = {cw_str}")
    print("Gating:", m["gating"])


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python eval_metrics.py <preds.csv>")
    main(Path(sys.argv[1]))
