from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ml.features import build_feature_tensor
from ml.vocab import NUM_HAND_LANDMARKS, POSE_LANDMARK_INDICES


def make_fixture() -> dict:
    rng = np.random.default_rng(2026)
    frames = []
    for t in range(19):  # non-30 length to test linear resampling parity too
        pose = []
        for idx in range(len(POSE_LANDMARK_INDICES)):
            if t == 5 and idx == 0:
                pose.append(None)  # test missing landmark handling
            else:
                pose.append({
                    "x": round(float(0.5 + 0.1 * (idx - 3) + rng.normal(0, 0.02)), 5),
                    "y": round(float(0.4 + 0.05 * idx + rng.normal(0, 0.02)), 5),
                    "z": round(float(rng.normal(0, 0.03)), 5),
                })

        left_hand = (
            [
                {
                    "x": round(float(0.65 + rng.normal(0, 0.03)), 5),
                    "y": round(float(0.55 + rng.normal(0, 0.03)), 5),
                    "z": round(float(rng.normal(0, 0.02)), 5),
                }
                for _ in range(NUM_HAND_LANDMARKS)
            ]
            if t % 4 != 0
            else None
        )
        right_hand = [
            {
                "x": round(float(0.35 + rng.normal(0, 0.03)), 5),
                "y": round(float(0.50 + rng.normal(0, 0.03)), 5),
                "z": round(float(rng.normal(0, 0.02)), 5),
            }
            for _ in range(NUM_HAND_LANDMARKS)
        ]
        frames.append(
            {
                "tMs": float(t * 33.33),
                "pose": pose,
                "leftHand": left_hand,
                "rightHand": right_hand,
            }
        )

    tensor = build_feature_tensor(frames)
    return {
        "frames": frames,
        "expectedShape": list(tensor.shape),
        "expectedFlat": [float(v) for v in tensor.reshape(-1)],
    }


def main() -> None:
    out_path = Path("shared/feature_parity_fixture.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(make_fixture(), f)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
