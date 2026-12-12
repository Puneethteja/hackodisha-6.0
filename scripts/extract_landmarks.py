"""Fallback capture script: extract 30-frame MediaPipe landmarks and delete source video (H6)."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any


def _landmarks_to_list(landmark_list: Any, include_visibility: bool = False) -> list[list[float]] | None:
    if landmark_list is None:
        return None
    out: list[list[float]] = []
    for p in landmark_list.landmark:
        coords = [round(p.x, 5), round(p.y, 5), round(p.z, 5)]
        if include_visibility:
            coords.append(round(p.visibility, 3))
        out.append(coords)
    return out


def extract_video_landmarks(
    video_path: Path,
    signer: str,
    sign: str,
    take: int,
    handedness: str = "right",
    fluency: str = "none",
    lighting: str = "",
    source: str = "team imitation",
    keep_video: bool = False,
    output_dir: Path | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Extract 30 evenly sampled holistic landmark frames and safely delete source video unless keep_video=True."""
    try:
        import cv2
        import mediapipe as mp
        import numpy as np
    except ImportError as exc:
        raise RuntimeError(
            "Missing cv2/mediapipe/numpy. Install in Python 3.11/3.12 with: "
            "pip install mediapipe opencv-python numpy"
        ) from exc

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frames: list[dict[str, Any]] = []
    try:
        with mp.solutions.holistic.Holistic(model_complexity=1, min_detection_confidence=0.5) as holistic:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                res = holistic.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                frames.append(
                    {
                        "pose": _landmarks_to_list(res.pose_landmarks, include_visibility=True),
                        "left_hand": _landmarks_to_list(res.left_hand_landmarks),
                        "right_hand": _landmarks_to_list(res.right_hand_landmarks),
                    }
                )
    finally:
        cap.release()

    if not frames:
        raise SystemExit("no frames read")

    missing = sum(f["left_hand"] is None and f["right_hand"] is None for f in frames) / len(frames)
    idx = np.linspace(0, len(frames) - 1, 30).round().astype(int)
    meta = {
        "signer_code": signer,
        "sign": sign,
        "take": take,
        "source": source,
        "handedness": handedness,
        "fluency": fluency,
        "device_lighting": lighting,
        "fps_src": float(fps),
        "n_frames_src": len(frames),
        "hands_missing_frac": round(missing, 3),
        "qa_flag": "REVIEW" if missing > 0.3 else "ok",
    }

    target_dir = output_dir if output_dir is not None else Path.cwd()
    out_path = target_dir / f"{signer}_{sign}_{take:02d}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "frames": [frames[int(i)] for i in idx]}, f)

    if not keep_video and out_path.exists() and out_path.stat().st_size > 0:
        os.remove(video_path)

    return out_path, meta


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract 30-frame MediaPipe landmarks and delete source video (H6).")
    ap.add_argument("video", type=Path)
    ap.add_argument("--signer", required=True)
    ap.add_argument("--sign", required=True)
    ap.add_argument("--take", type=int, required=True)
    ap.add_argument("--handedness", default="right", choices=["right", "left"])
    ap.add_argument("--fluency", default="none", choices=["fluent", "learner", "none"])
    ap.add_argument("--lighting", default="")
    ap.add_argument("--source", default="team imitation")
    ap.add_argument("--keep-video", action="store_true")
    ap.add_argument("--output-dir", type=Path, default=None)
    args = ap.parse_args()

    out_path, meta = extract_video_landmarks(
        video_path=args.video,
        signer=args.signer,
        sign=args.sign,
        take=args.take,
        handedness=args.handedness,
        fluency=args.fluency,
        lighting=args.lighting,
        source=args.source,
        keep_video=args.keep_video,
        output_dir=args.output_dir,
    )
    print(out_path, meta["qa_flag"], f"hands missing {meta['hands_missing_frac']:.0%}")


if __name__ == "__main__":
    main()
