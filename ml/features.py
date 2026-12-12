from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

import numpy as np

from ml.vocab import (
    FEATURE_DIM,
    NUM_HAND_LANDMARKS,
    NUM_POSE_LANDMARKS,
    NUM_TOTAL_LANDMARKS,
    SEQUENCE_LENGTH,
    STATIC_DIM,
)

EPS = 1e-4
FALLBACK_SCALE = 0.25
LEFT_SHOULDER_SLOT = 1   # Pose index 11
RIGHT_SHOULDER_SLOT = 2  # Pose index 12


def _is_valid_point(p: Mapping[str, Any] | None) -> bool:
    if p is None:
        return False
    x = p.get("x")
    y = p.get("y")
    z = p.get("z")
    return (
        x is not None
        and y is not None
        and z is not None
        and math.isfinite(float(x))
        and math.isfinite(float(y))
        and math.isfinite(float(z))
    )


def compute_shoulder_frame(pose: Sequence[Mapping[str, Any] | None]) -> tuple[float, float, float, float]:
    """Computes (cx, cy, cz, scale) matching packages/recognition/src/features.ts identically."""
    ls = pose[LEFT_SHOULDER_SLOT] if len(pose) > LEFT_SHOULDER_SLOT else None
    rs = pose[RIGHT_SHOULDER_SLOT] if len(pose) > RIGHT_SHOULDER_SLOT else None

    if _is_valid_point(ls) and _is_valid_point(rs):
        assert ls is not None and rs is not None
        cx = 0.5 * (float(ls["x"]) + float(rs["x"]))
        cy = 0.5 * (float(ls["y"]) + float(rs["y"]))
        cz = 0.5 * (float(ls["z"]) + float(rs["z"]))
        dx = float(ls["x"]) - float(rs["x"])
        dy = float(ls["y"]) - float(rs["y"])
        scale = max(math.hypot(dx, dy), EPS)
        return cx, cy, cz, scale

    sx = sy = sz = 0.0
    count = 0
    for i in range(min(len(pose), NUM_POSE_LANDMARKS)):
        p = pose[i]
        if _is_valid_point(p):
            assert p is not None
            sx += float(p["x"])
            sy += float(p["y"])
            sz += float(p["z"])
            count += 1

    if count > 0:
        return sx / count, sy / count, sz / count, FALLBACK_SCALE

    return 0.5, 0.5, 0.0, FALLBACK_SCALE


def normalize_frame(frame: Mapping[str, Any]) -> np.ndarray:
    """Normalizes a single LandmarkFrame into a (147,) float32 vector."""
    out = np.zeros((STATIC_DIM,), dtype=np.float32)
    pose = frame.get("pose") or []
    cx, cy, cz, scale = compute_shoulder_frame(pose)
    inv_scale = 1.0 / scale

    for i in range(min(len(pose), NUM_POSE_LANDMARKS)):
        p = pose[i]
        if _is_valid_point(p):
            assert p is not None
            base = i * 3
            out[base] = np.float32((float(p["x"]) - cx) * inv_scale)
            out[base + 1] = np.float32((float(p["y"]) - cy) * inv_scale)
            out[base + 2] = np.float32((float(p["z"]) - cz) * inv_scale)

    left_offset = NUM_POSE_LANDMARKS * 3
    left_hand = frame.get("leftHand")
    if left_hand:
        for i in range(min(len(left_hand), NUM_HAND_LANDMARKS)):
            p = left_hand[i]
            if _is_valid_point(p):
                base = left_offset + i * 3
                out[base] = np.float32((float(p["x"]) - cx) * inv_scale)
                out[base + 1] = np.float32((float(p["y"]) - cy) * inv_scale)
                out[base + 2] = np.float32((float(p["z"]) - cz) * inv_scale)

    right_offset = (NUM_POSE_LANDMARKS + NUM_HAND_LANDMARKS) * 3
    right_hand = frame.get("rightHand")
    if right_hand:
        for i in range(min(len(right_hand), NUM_HAND_LANDMARKS)):
            p = right_hand[i]
            if _is_valid_point(p):
                base = right_offset + i * 3
                out[base] = np.float32((float(p["x"]) - cx) * inv_scale)
                out[base + 1] = np.float32((float(p["y"]) - cy) * inv_scale)
                out[base + 2] = np.float32((float(p["z"]) - cz) * inv_scale)

    return out


def resample_static_sequence(
    frames: Sequence[np.ndarray] | np.ndarray,
    target_length: int = SEQUENCE_LENGTH,
) -> np.ndarray:
    """Resamples variable-length static frames (N, 147) to (target_length, 147) float32."""
    out = np.zeros((target_length, STATIC_DIM), dtype=np.float32)
    n = len(frames)
    if n == 0:
        return out
    arr = np.asarray(frames, dtype=np.float32)
    if n == 1:
        out[:] = arr[0]
        return out

    denom = target_length - 1
    for t in range(target_length):
        pos = (t * (n - 1)) / denom if denom > 0 else 0.0
        lo = int(math.floor(pos))
        hi = min(lo + 1, n - 1)
        alpha = pos - lo
        if alpha == 0.0 or lo == hi:
            out[t] = arr[lo]
        else:
            out[t] = (1.0 - alpha) * arr[lo] + alpha * arr[hi]
    return out


def static_to_position_velocity(resampled_static: np.ndarray) -> np.ndarray:
    """Appends temporal velocity features to (T, 147) static sequence -> (T, 294) float32."""
    t_len, dim = resampled_static.shape
    if dim != STATIC_DIM:
        raise ValueError(f"Expected static dim {STATIC_DIM}, got {dim}")
    tensor = np.zeros((t_len, FEATURE_DIM), dtype=np.float32)
    tensor[:, :STATIC_DIM] = resampled_static
    if t_len > 1:
        tensor[1:, STATIC_DIM:] = resampled_static[1:] - resampled_static[:-1]
    return tensor


def build_feature_tensor(
    frames: Sequence[Mapping[str, Any]],
    target_length: int = SEQUENCE_LENGTH,
) -> np.ndarray:
    """Builds (30, 294) float32 tensor matching TypeScript buildFeatureTensor()."""
    assert STATIC_DIM == NUM_TOTAL_LANDMARKS * 3 and FEATURE_DIM == STATIC_DIM * 2
    normalized = [normalize_frame(f) for f in frames]
    resampled = resample_static_sequence(normalized, target_length=target_length)
    return static_to_position_velocity(resampled)
