from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
import pytest
import torch

from ml.augment import apply_training_augmentations, augment_mirror
from ml.dataset import generate_synthetic_dataset, load_capture_files, signer_wise_split
from ml.export_prune_quantize import export_onnx, quantize_onnx_int8, structured_prune_tcn
from ml.features import build_feature_tensor, normalize_frame
from ml.models import MAX_PARAM_BUDGET, SignGRU, SignTCN, count_parameters
from ml.vocab import CLASSES, FEATURE_DIM, NUM_CLASSES, SEQUENCE_LENGTH, STATIC_DIM


def test_vocabulary_counts():
    assert len(CLASSES) == 26
    assert "NO-SIGN" in CLASSES
    assert "UNKNOWN" in CLASSES
    assert NUM_CLASSES == 26


def test_models_under_1m_parameters():
    tcn = SignTCN()
    gru = SignGRU()
    assert count_parameters(tcn) < MAX_PARAM_BUDGET
    assert count_parameters(gru) < MAX_PARAM_BUDGET

    x = torch.randn(2, SEQUENCE_LENGTH, FEATURE_DIM)
    assert tcn(x).shape == (2, NUM_CLASSES)
    assert gru(x).shape == (2, NUM_CLASSES)


def test_signer_wise_split_disjoint():
    samples = generate_synthetic_dataset(num_signers=6, takes_per_class_per_signer=1, seed=7)
    train, val, test = signer_wise_split(samples, val_ratio=0.2, test_ratio=0.2, seed=7)
    tr_s = {s.signer_id for s in train}
    va_s = {s.signer_id for s in val}
    te_s = {s.signer_id for s in test}
    assert tr_s and va_s and te_s
    assert tr_s.isdisjoint(va_s)
    assert tr_s.isdisjoint(te_s)
    assert va_s.isdisjoint(te_s)


def test_shoulder_normalization_invariance():
    # Identical normalized pose shifted and scaled in camera space should produce identical features
    def make_frame(cx: float, cy: float, sw: float) -> dict:
        pose = [
            {"x": cx, "y": cy - 0.5 * sw, "z": 0.0},
            {"x": cx + 0.5 * sw, "y": cy, "z": 0.0},
            {"x": cx - 0.5 * sw, "y": cy, "z": 0.0},
            None,
            None,
            None,
            None,
        ]
        right_hand = [{"x": cx - 0.2 * sw, "y": cy + 0.1 * sw, "z": 0.05 * sw} for _ in range(21)]
        return {"tMs": 0.0, "pose": pose, "leftHand": None, "rightHand": right_hand}

    f1 = normalize_frame(make_frame(0.5, 0.5, 0.30))
    f2 = normalize_frame(make_frame(0.35, 0.65, 0.18))
    np.testing.assert_allclose(f1, f2, atol=1e-5)


def test_mirror_augmentation_swaps_hands_and_negates_x():
    seq = np.zeros((5, STATIC_DIM), dtype=np.float32)
    # Put x=0.4 in leftHand[0] (offset 7*3 = 21)
    seq[:, 21] = 0.4
    seq[:, 22] = 0.2
    mirrored = augment_mirror(seq)
    # Expect leftHand[0] moved to rightHand[0] (offset (7+21)*3 = 84) with negated x
    assert np.allclose(mirrored[:, 21], 0.0)
    assert np.allclose(mirrored[:, 84], -0.4)
    assert np.allclose(mirrored[:, 85], 0.2)


def test_training_augmentations_shape():
    rng = np.random.default_rng(123)
    seq = rng.normal(0, 0.2, size=(20, STATIC_DIM)).astype(np.float32)
    out = apply_training_augmentations(seq, rng)
    assert out.shape == (SEQUENCE_LENGTH, FEATURE_DIM)
    assert out.dtype == np.float32


def test_structured_pruning_export_and_int8(tmp_path: Path):
    model = SignTCN()
    base_params = count_parameters(model)
    pruned = structured_prune_tcn(model, keep_ratio=0.5)
    pruned_params = count_parameters(pruned)
    assert pruned_params < base_params * 0.4

    fp32_onnx = export_onnx(pruned, tmp_path / "pruned_fp32.onnx")
    int8_onnx = quantize_onnx_int8(fp32_onnx, tmp_path / "pruned_int8.onnx")

    x = np.random.randn(1, SEQUENCE_LENGTH, FEATURE_DIM).astype(np.float32)
    sess_fp32 = ort.InferenceSession(str(fp32_onnx), providers=["CPUExecutionProvider"])
    sess_int8 = ort.InferenceSession(str(int8_onnx), providers=["CPUExecutionProvider"])

    out_fp32 = sess_fp32.run(["logits"], {"landmarks": x})[0]
    out_int8 = sess_int8.run(["logits"], {"landmarks": x})[0]
    assert out_fp32.shape == (1, NUM_CLASSES)
    assert out_int8.shape == (1, NUM_CLASSES)


def test_capture_export_loader_compatibility(tmp_path: Path):
    export_payload = {
        "schemaVersion": "1.0.0",
        "exportedAt": "2026-12-12T15:00:00Z",
        "deviceInfo": {"userAgent": "test", "platform": "test"},
        "takes": [
            {
                "metadata": {
                    "schemaVersion": "1.0.0",
                    "takeId": "t1",
                    "signerId": "signer_01",
                    "signLabel": "PAIN",
                    "dominantHand": "right",
                    "lighting": "normal",
                    "consentConfirmed": True,
                    "capturedAt": "2026-12-12T15:00:00Z",
                    "fpsEstimate": 30.0,
                },
                "poseIndices": [0, 11, 12, 13, 14, 15, 16],
                "frames": [
                    {
                        "tMs": 0.0,
                        "pose": [{"x": 0.5, "y": 0.5, "z": 0.0}] * 7,
                        "leftHand": None,
                        "rightHand": [{"x": 0.4, "y": 0.5, "z": 0.0}] * 21,
                    }
                ]
                * 10,
            }
        ],
    }
    p = tmp_path / "capture.json"
    p.write_text(json.dumps(export_payload), encoding="utf-8")
    loaded = load_capture_files([p])
    assert len(loaded) == 1
    assert loaded[0].label_name == "PAIN"
    tensor = build_feature_tensor(export_payload["takes"][0]["frames"])
    assert tensor.shape == (SEQUENCE_LENGTH, FEATURE_DIM)
