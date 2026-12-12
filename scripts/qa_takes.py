"""Auto-QA validator for collected SignalCare landmark JSON takes (Task T7)."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

VALID_SOURCES = {"dataset signer", "team imitation", "fluent ISL signer"}
VALID_HANDEDNESS = {"right", "left"}
VALID_FLUENCY = {"fluent", "learner", "none"}
REQUIRED_META = (
    "signer_code",
    "sign",
    "take",
    "source",
    "handedness",
    "fluency",
    "device_lighting",
)


def inspect_take(landmark_path: Path) -> dict[str, Any]:
    """Validate a single landmark JSON file and return QA status and log row."""
    with open(landmark_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    meta = payload.get("meta", {})
    frames = payload.get("frames", [])
    reasons: list[str] = []

    for field in REQUIRED_META:
        if field not in meta or meta[field] in (None, ""):
            reasons.append(f"missing_{field}")

    if meta.get("source") and meta["source"] not in VALID_SOURCES:
        reasons.append(f"invalid_source:{meta['source']}")
    if meta.get("handedness") and meta["handedness"] not in VALID_HANDEDNESS:
        reasons.append(f"invalid_handedness:{meta['handedness']}")
    if meta.get("fluency") and meta["fluency"] not in VALID_FLUENCY:
        reasons.append(f"invalid_fluency:{meta['fluency']}")

    if not frames:
        reasons.append("empty_frames")
    else:
        missing_frames = sum(
            fr.get("left_hand") is None and fr.get("right_hand") is None for fr in frames
        )
        missing_frac = missing_frames / len(frames)
        fps = float(meta.get("fps_src") or 30.0)
        n_src = int(meta.get("n_frames_src") or len(frames))
        est_missing_sec = missing_frac * (n_src / fps)
        if missing_frac > 0.3 or est_missing_sec > 0.3:
            reasons.append(f"hands_missing>{0.3:.1f}s_or_30pct({missing_frac:.2f})")

    accepted = len(reasons) == 0
    return {
        "file": landmark_path.name,
        "sign": str(meta.get("sign", "")),
        "take": str(meta.get("take", "")),
        "signer_code": str(meta.get("signer_code", "")),
        "source": str(meta.get("source", "")),
        "handedness": str(meta.get("handedness", "")),
        "fluency": str(meta.get("fluency", "")),
        "device_lighting": str(meta.get("device_lighting", "")),
        "accepted": "true" if accepted else "false",
        "reject_reason": ";".join(reasons),
    }


def run_qa(input_dir: Path, log_path: Path) -> list[dict[str, Any]]:
    """Inspect all landmark JSON files in input_dir and write collection_log.csv."""
    rows = [inspect_take(p) for p in sorted(input_dir.glob("*.json"))]
    fieldnames = [
        "file",
        "sign",
        "take",
        "signer_code",
        "source",
        "handedness",
        "fluency",
        "device_lighting",
        "accepted",
        "reject_reason",
    ]
    with open(log_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Run auto-QA on collected landmark JSON files.")
    ap.add_argument("input_dir", type=Path)
    ap.add_argument("--out-log", type=Path, default=Path("data/collection_log.csv"))
    args = ap.parse_args()
    results = run_qa(args.input_dir, args.out_log)
    accepted_count = sum(r["accepted"] == "true" for r in results)
    print(f"QA complete: {accepted_count}/{len(results)} accepted -> {args.out_log}")
