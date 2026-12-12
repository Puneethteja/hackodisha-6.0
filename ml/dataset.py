from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
import torch
from torch.utils.data import Dataset

from ml.augment import apply_training_augmentations
from ml.features import normalize_frame, resample_static_sequence, static_to_position_velocity
from ml.vocab import (
    CLASS_TO_IDX,
    CLASSES,
    NUM_CLASSES,
    NUM_HAND_LANDMARKS,
    NUM_POSE_LANDMARKS,
    SEQUENCE_LENGTH,
)


@dataclass(frozen=True)
class TakeSample:
    take_id: str
    signer_id: str
    label_idx: int
    label_name: str
    static_seq: np.ndarray  # shape (N, 147), float32, already shoulder-normalized
    is_synthetic: bool = False


def load_capture_files(paths: Sequence[str | Path]) -> list[TakeSample]:
    """Loads Vardhan/capture-tool JSON exports into normalized TakeSamples."""
    samples: list[TakeSample] = []
    for path in paths:
        p = Path(path)
        with p.open("r", encoding="utf-8") as f:
            payload = json.load(f)

        takes = payload["takes"] if isinstance(payload, dict) and "takes" in payload else payload
        if not isinstance(takes, list):
            raise ValueError(f"Invalid capture JSON structure in {p}")

        for idx, take in enumerate(takes):
            meta = take.get("metadata", {})
            if meta.get("consentConfirmed") is not True:
                raise ValueError(f"{p} take[{idx}]: consentConfirmed must be true")
            signer_id = str(meta.get("signerId", "")).strip()
            if not signer_id:
                raise ValueError(f"{p} take[{idx}]: missing signerId")
            label_name = str(meta.get("signLabel", "")).strip()
            if label_name not in CLASS_TO_IDX:
                raise ValueError(f"{p} take[{idx}]: unknown signLabel '{label_name}'")
            frames = take.get("frames", [])
            if not frames:
                continue

            static_seq = np.stack([normalize_frame(fr) for fr in frames], axis=0).astype(np.float32)
            samples.append(
                TakeSample(
                    take_id=str(meta.get("takeId", f"{p.stem}-{idx}")),
                    signer_id=signer_id,
                    label_idx=CLASS_TO_IDX[label_name],
                    label_name=label_name,
                    static_seq=static_seq,
                    is_synthetic=bool(meta.get("isSynthetic", False)),
                )
            )
    return samples


def signer_wise_split(
    samples: Sequence[TakeSample],
    val_ratio: float = 0.2,
    test_ratio: float = 0.2,
    seed: int = 42,
) -> tuple[list[TakeSample], list[TakeSample], list[TakeSample]]:
    """
    Splits samples strictly by signer_id so no signer ever spans train/val/test.
    Raises ValueError if fewer than 2 distinct signers exist.
    """
    signers = sorted({s.signer_id for s in samples})
    if len(signers) < 2:
        raise ValueError(
            f"Signer-wise split requires at least 2 distinct signers, found {len(signers)}: {signers}"
        )

    rng = np.random.default_rng(seed)
    perm = list(signers)
    rng.shuffle(perm)

    n = len(perm)
    n_test = max(1, int(round(n * test_ratio))) if (test_ratio > 0 and n >= 3) else 0
    n_val = max(1, int(round(n * val_ratio))) if val_ratio > 0 else 0
    if n_test + n_val >= n:
        n_val = 1
        n_test = 1 if n >= 3 and test_ratio > 0 else 0

    test_signers = set(perm[:n_test])
    val_signers = set(perm[n_test : n_test + n_val])
    train_signers = set(perm[n_test + n_val :])

    assert train_signers, "Train signer set must be non-empty"
    assert train_signers.isdisjoint(val_signers)
    assert train_signers.isdisjoint(test_signers)
    assert val_signers.isdisjoint(test_signers)

    train = [s for s in samples if s.signer_id in train_signers]
    val = [s for s in samples if s.signer_id in val_signers]
    test = [s for s in samples if s.signer_id in test_signers]
    return train, val, test


class LandmarkSequenceDataset(Dataset[tuple[torch.Tensor, torch.Tensor]]):
    """PyTorch Dataset returning (features [30, 294], label_idx)."""

    def __init__(
        self,
        samples: Sequence[TakeSample],
        *,
        augment: bool = False,
        seed: int = 42,
        target_length: int = SEQUENCE_LENGTH,
    ) -> None:
        self.samples = list(samples)
        self.augment = augment
        self.target_length = target_length
        self.rng = np.random.default_rng(seed)

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        sample = self.samples[idx]
        if self.augment:
            feat = apply_training_augmentations(
                sample.static_seq,
                self.rng,
                target_length=self.target_length,
            )
        else:
            resampled = resample_static_sequence(sample.static_seq, target_length=self.target_length)
            feat = static_to_position_velocity(resampled)

        return torch.from_numpy(feat), torch.tensor(sample.label_idx, dtype=torch.long)


def _hand_template(
    wrist_xy: tuple[float, float, float],
    curl: float,
    spread: float,
    rng: np.random.Generator,
) -> list[dict[str, float]]:
    """Generates a plausible 21-landmark hand articulation in raw camera coordinates."""
    wx, wy, wz = wrist_xy
    pts: list[dict[str, float]] = []
    for lm_idx in range(NUM_HAND_LANDMARKS):
        if lm_idx == 0:
            pts.append({"x": wx, "y": wy, "z": wz})
            continue
        finger = (lm_idx - 1) // 4   # 0..4 (thumb..pinky)
        joint = (lm_idx - 1) % 4 + 1 # 1..4
        angle = (finger - 2) * 0.22 * spread
        reach = joint * 0.014 * (1.0 - 0.55 * curl * (joint / 4.0))
        dx = math.sin(angle) * reach + float(rng.normal(0, 0.0015))
        dy = -math.cos(angle) * reach + (curl * 0.012 * joint / 4.0) + float(rng.normal(0, 0.0015))
        dz = -0.004 * joint * curl + float(rng.normal(0, 0.001))
        pts.append({"x": wx + dx, "y": wy + dy, "z": wz + dz})
    return pts


def generate_synthetic_dataset(
    num_signers: int = 12,
    takes_per_class_per_signer: int = 4,
    seed: int = 42,
) -> list[TakeSample]:
    """
    Generates synthetic landmark takes across multiple simulated signers for
    pipeline verification, pruning/quantisation benchmarking, and unit tests.
    NOT real ISL clinical data.
    """
    rng = np.random.default_rng(seed)

    # Deterministic per-class kinematic prototypes so classes are distinct yet realistic
    class_rng = np.random.default_rng(1001)
    prototypes: dict[int, dict[str, np.ndarray | float]] = {}
    for cls_idx, cls_name in enumerate(CLASSES):
        prototypes[cls_idx] = {
            "r_start": class_rng.uniform([-0.35, -0.35, -0.15], [0.45, 0.35, 0.05]),
            "r_end": class_rng.uniform([-0.35, -0.35, -0.15], [0.45, 0.35, 0.05]),
            "l_start": class_rng.uniform([-0.45, -0.35, -0.15], [0.35, 0.35, 0.05]),
            "l_end": class_rng.uniform([-0.45, -0.35, -0.15], [0.35, 0.35, 0.05]),
            "freq": float(class_rng.uniform(0.5, 2.2)),
            "amp": float(class_rng.uniform(0.03, 0.14)),
            "curl": float(class_rng.uniform(0.1, 0.9)),
            "spread": float(class_rng.uniform(0.5, 1.4)),
            "two_hands": bool(cls_idx % 3 != 0),
            "is_nosign": cls_name == "NO-SIGN",
            "is_unknown": cls_name == "UNKNOWN",
        }

    samples: list[TakeSample] = []
    for s_idx in range(num_signers):
        signer_id = f"synth_signer_{s_idx:02d}"
        # Signer-specific anthropometry & camera placement (tested across unseen signers)
        shoulder_w = float(rng.uniform(0.24, 0.38))
        cx = float(rng.uniform(0.42, 0.58))
        cy = float(rng.uniform(0.46, 0.60))

        for cls_idx, cls_name in enumerate(CLASSES):
            proto = prototypes[cls_idx]
            for take_i in range(takes_per_class_per_signer):
                n_frames = int(rng.integers(24, 44))
                frames = []

                # Per-take random perturbation
                take_jitter = rng.normal(0.0, 0.03, size=3)
                for t in range(n_frames):
                    u = t / max(n_frames - 1, 1)
                    ls = {"x": cx + 0.5 * shoulder_w, "y": cy, "z": 0.0}
                    rs = {"x": cx - 0.5 * shoulder_w, "y": cy, "z": 0.0}
                    nose = {"x": cx, "y": cy - 0.55 * shoulder_w, "z": -0.04}

                    if proto["is_nosign"]:
                        # Hands resting near waist with minimal jitter
                        rw = (cx - 0.55 * shoulder_w, cy + 0.85 * shoulder_w, 0.02)
                        lw = (cx + 0.55 * shoulder_w, cy + 0.85 * shoulder_w, 0.02)
                        right_hand = _hand_template(rw, 0.8, 0.4, rng) if rng.random() > 0.35 else None
                        left_hand = None
                    elif proto["is_unknown"]:
                        # Random erratic trajectory unlike any vocabulary prototype
                        rw = (
                            cx + float(rng.uniform(-0.7, 0.7)) * shoulder_w,
                            cy + float(rng.uniform(-0.7, 0.7)) * shoulder_w,
                            float(rng.uniform(-0.2, 0.1)),
                        )
                        right_hand = _hand_template(rw, float(rng.random()), float(rng.uniform(0.3, 1.5)), rng)
                        left_hand = None
                    else:
                        r_pos = (
                            (1 - u) * proto["r_start"]  # type: ignore[operator]
                            + u * proto["r_end"]        # type: ignore[operator]
                            + take_jitter
                        )
                        osc = math.sin(2.0 * math.pi * float(proto["freq"]) * u) * float(proto["amp"])
                        rw = (
                            cx + float(r_pos[0]) * shoulder_w,
                            cy + (float(r_pos[1]) + osc) * shoulder_w,
                            float(r_pos[2]) * shoulder_w,
                        )
                        right_hand = _hand_template(
                            rw, float(proto["curl"]), float(proto["spread"]), rng
                        )

                        if proto["two_hands"]:
                            l_pos = (
                                (1 - u) * proto["l_start"]  # type: ignore[operator]
                                + u * proto["l_end"]        # type: ignore[operator]
                                + take_jitter
                            )
                            lw = (
                                cx + float(l_pos[0]) * shoulder_w,
                                cy + (float(l_pos[1]) - osc) * shoulder_w,
                                float(l_pos[2]) * shoulder_w,
                            )
                            left_hand = _hand_template(
                                lw, float(proto["curl"]), float(proto["spread"]), rng
                            )
                        else:
                            lw = (cx + 0.55 * shoulder_w, cy + 0.75 * shoulder_w, 0.02)
                            left_hand = None

                    pose = [
                        nose,
                        ls,
                        rs,
                        {"x": ls["x"] + 0.15 * shoulder_w, "y": cy + 0.45 * shoulder_w, "z": 0.0},
                        {"x": rs["x"] - 0.15 * shoulder_w, "y": cy + 0.45 * shoulder_w, "z": 0.0},
                        {"x": lw[0], "y": lw[1], "z": lw[2]},
                        {"x": rw[0], "y": rw[1], "z": rw[2]},
                    ]
                    assert len(pose) == NUM_POSE_LANDMARKS
                    frames.append(
                        {
                            "tMs": float(t * 33.3),
                            "pose": pose,
                            "leftHand": left_hand,
                            "rightHand": right_hand,
                        }
                    )

                static_seq = np.stack([normalize_frame(fr) for fr in frames], axis=0).astype(
                    np.float32
                )
                samples.append(
                    TakeSample(
                        take_id=f"{signer_id}-{cls_name}-{take_i}",
                        signer_id=signer_id,
                        label_idx=cls_idx,
                        label_name=cls_name,
                        static_seq=static_seq,
                        is_synthetic=True,
                    )
                )

    return samples
