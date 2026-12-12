from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
VOCAB_PATH = REPO_ROOT / "shared" / "vocabulary.json"


def load_vocabulary(path: Path = VOCAB_PATH) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


_VOCAB = load_vocabulary()

VOCAB_VERSION: str = _VOCAB["version"]
SEQUENCE_LENGTH: int = int(_VOCAB["sequenceLength"])
POSE_LANDMARK_INDICES: tuple[int, ...] = tuple(_VOCAB["poseLandmarkIndices"])
NUM_POSE_LANDMARKS: int = len(POSE_LANDMARK_INDICES)
NUM_HAND_LANDMARKS: int = int(_VOCAB["numHandLandmarks"])
NUM_TOTAL_LANDMARKS: int = NUM_POSE_LANDMARKS + 2 * NUM_HAND_LANDMARKS
STATIC_DIM: int = NUM_TOTAL_LANDMARKS * 3
FEATURE_DIM: int = int(_VOCAB["featureDim"])

SIGNS: tuple[str, ...] = tuple(_VOCAB["signs"])
SPECIAL_CLASSES: tuple[str, ...] = tuple(_VOCAB["specialClasses"])
CLASSES: tuple[str, ...] = tuple(_VOCAB["classes"])
NUM_CLASSES: int = len(CLASSES)
CLASS_TO_IDX: dict[str, int] = {name: i for i, name in enumerate(CLASSES)}
IDX_TO_CLASS: dict[int, str] = {i: name for i, name in enumerate(CLASSES)}
