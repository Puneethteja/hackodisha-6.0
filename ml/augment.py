from __future__ import annotations

import numpy as np

from ml.features import resample_static_sequence, static_to_position_velocity
from ml.vocab import NUM_HAND_LANDMARKS, NUM_POSE_LANDMARKS, SEQUENCE_LENGTH, STATIC_DIM

# Pose slots: [0: nose, 1: L_shoulder, 2: R_shoulder, 3: L_elbow, 4: R_elbow, 5: L_wrist, 6: R_wrist]
_POSE_SWAP_PAIRS = ((1, 2), (3, 4), (5, 6))


def augment_mirror(static_seq: np.ndarray) -> np.ndarray:
    """
    Mirrors a normalized static landmark sequence (N, 147) horizontally:
    - Negates x coordinate around shoulder center (0)
    - Swaps left/right pose pairs
    - Swaps leftHand (21 landmarks) and rightHand (21 landmarks)
    """
    seq = static_seq.copy().reshape(len(static_seq), NUM_POSE_LANDMARKS + 2 * NUM_HAND_LANDMARKS, 3)
    seq[:, :, 0] *= -1.0

    for a, b in _POSE_SWAP_PAIRS:
        tmp = seq[:, a, :].copy()
        seq[:, a, :] = seq[:, b, :]
        seq[:, b, :] = tmp

    l_start = NUM_POSE_LANDMARKS
    r_start = NUM_POSE_LANDMARKS + NUM_HAND_LANDMARKS
    left_copy = seq[:, l_start : l_start + NUM_HAND_LANDMARKS, :].copy()
    seq[:, l_start : l_start + NUM_HAND_LANDMARKS, :] = seq[
        :, r_start : r_start + NUM_HAND_LANDMARKS, :
    ]
    seq[:, r_start : r_start + NUM_HAND_LANDMARKS, :] = left_copy

    return seq.reshape(len(static_seq), STATIC_DIM)


def augment_speed(
    static_seq: np.ndarray,
    rng: np.random.Generator,
    speed_range: tuple[float, float] = (0.80, 1.25),
) -> np.ndarray:
    """Resamples temporal length by a random speed factor before downstream 30-frame resampling."""
    n = len(static_seq)
    if n < 4:
        return static_seq
    factor = float(rng.uniform(speed_range[0], speed_range[1]))
    new_len = max(4, int(round(n / factor)))
    return resample_static_sequence(static_seq, target_length=new_len)


def augment_scale(
    static_seq: np.ndarray,
    rng: np.random.Generator,
    scale_range: tuple[float, float] = (0.90, 1.10),
) -> np.ndarray:
    """Applies uniform spatial scaling around shoulder origin."""
    factor = np.float32(rng.uniform(scale_range[0], scale_range[1]))
    return static_seq * factor


def augment_noise(
    static_seq: np.ndarray,
    rng: np.random.Generator,
    sigma: float = 0.008,
) -> np.ndarray:
    """Adds Gaussian jitter only to non-zero (present) landmark coordinates."""
    mask = static_seq != 0.0
    noise = rng.normal(0.0, sigma, size=static_seq.shape).astype(np.float32)
    out = static_seq.copy()
    out[mask] += noise[mask]
    return out


def apply_training_augmentations(
    static_seq: np.ndarray,
    rng: np.random.Generator,
    *,
    p_mirror: float = 0.5,
    p_speed: float = 0.7,
    p_scale: float = 0.7,
    p_noise: float = 0.8,
    target_length: int = SEQUENCE_LENGTH,
) -> np.ndarray:
    """
    Applies mirroring, speed, scale, and noise augmentations on a raw normalized sequence,
    resamples to 30 frames, and computes position + velocity features (30, 294).
    """
    seq = static_seq.astype(np.float32, copy=True)

    if rng.random() < p_mirror:
        seq = augment_mirror(seq)
    if rng.random() < p_speed:
        seq = augment_speed(seq, rng)
    if rng.random() < p_scale:
        seq = augment_scale(seq, rng)
    if rng.random() < p_noise:
        seq = augment_noise(seq, rng)

    resampled = resample_static_sequence(seq, target_length=target_length)
    return static_to_position_velocity(resampled)
