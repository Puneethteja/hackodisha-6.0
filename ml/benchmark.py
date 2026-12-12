from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import onnxruntime as ort

from ml.dataset import (
    generate_synthetic_dataset,
    load_capture_files,
    signer_wise_split,
)
from ml.features import resample_static_sequence, static_to_position_velocity
from ml.vocab import CLASSES, FEATURE_DIM, SEQUENCE_LENGTH

NON_ACTIONABLE = {"NO-SIGN", "UNKNOWN"}


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int((p / 100.0) * len(s)))
    return s[idx]


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits)
    exps = np.exp(shifted)
    return exps / np.sum(exps)


def _confidence_gate(probs: np.ndarray) -> tuple[str, str, float, float]:
    order = np.argsort(probs)[::-1]
    c1 = CLASSES[int(order[0])]
    p1 = float(probs[int(order[0])])
    p2 = float(probs[int(order[1])]) if len(order) > 1 else 0.0
    if c1 in NON_ACTIONABLE:
        return c1, "retry", p1, p2
    if p1 >= 0.85 and (p1 - p2) >= 0.20:
        return c1, "single", p1, p2
    if p1 >= 0.60:
        return c1, "top2", p1, p2
    return c1, "retry", p1, p2


def benchmark_onnx_variant(
    name: str,
    model_path: Path,
    param_count: int | None,
    test_x: np.ndarray,
    test_y: np.ndarray,
    *,
    preds_csv_path: Path | None = None,
    load_runs: int = 10,
    latency_iters: int = 300,
) -> dict[str, Any]:
    file_size_bytes = model_path.stat().st_size

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1

    load_times: list[float] = []
    sess: ort.InferenceSession | None = None
    for _ in range(load_runs):
        t0 = time.perf_counter()
        sess = ort.InferenceSession(str(model_path), sess_options=opts, providers=["CPUExecutionProvider"])
        load_times.append((time.perf_counter() - t0) * 1000.0)
    assert sess is not None

    input_name = sess.get_inputs()[0].name
    output_name = sess.get_outputs()[0].name

    sample = test_x[:1].astype(np.float32)
    for _ in range(15):
        sess.run([output_name], {input_name: sample})

    latencies: list[float] = []
    for _ in range(latency_iters):
        t0 = time.perf_counter()
        sess.run([output_name], {input_name: sample})
        latencies.append((time.perf_counter() - t0) * 1000.0)

    top1_hits = 0
    top3_hits = 0
    pred_rows: list[dict[str, Any]] = []
    for i in range(len(test_x)):
        logits = sess.run([output_name], {input_name: test_x[i : i + 1]})[0][0]
        probs = _softmax(logits)
        top3 = np.argsort(logits)[::-1][:3]
        target = int(test_y[i])
        if int(top3[0]) == target:
            top1_hits += 1
        if target in top3.tolist():
            top3_hits += 1

        pred_label, decision, p1, p2 = _confidence_gate(probs)
        pred_rows.append(
            {
                "split": "test",
                "y_true": CLASSES[target],
                "y_pred": pred_label,
                "decision": decision,
                "p1": round(p1, 4),
                "p2": round(p2, 4),
            }
        )

    if preds_csv_path is not None:
        preds_csv_path.parent.mkdir(parents=True, exist_ok=True)
        with preds_csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["split", "y_true", "y_pred", "decision", "p1", "p2"])
            writer.writeheader()
            writer.writerows(pred_rows)

    n = max(len(test_x), 1)
    return {
        "variant": name,
        "model_path": str(model_path),
        "param_count": param_count,
        "file_size_kb": round(file_size_bytes / 1024.0, 2),
        "load_time_ms_median": round(_percentile(load_times, 50), 3),
        "inference_ms_mean": round(float(np.mean(latencies)), 3),
        "inference_ms_p95": round(_percentile(latencies, 95), 3),
        "unseen_signer_top1": round(top1_hits / n, 4),
        "unseen_signer_top3": round(top3_hits / n, 4),
        "test_samples": len(test_x),
    }


def format_markdown_table(rows: list[dict[str, Any]], is_synthetic: bool) -> str:
    header = [
        "| Variant | Params | Size (KB) | Load Time (ms) | Inference Mean (ms) | Inference P95 (ms) | Unseen-Signer Top-1 | Unseen-Signer Top-3 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        params_str = f"{r['param_count']:,}" if r["param_count"] is not None else "—"
        header.append(
            f"| {r['variant']} | {params_str} | {r['file_size_kb']:.2f} | "
            f"{r['load_time_ms_median']:.3f} | {r['inference_ms_mean']:.3f} | "
            f"{r['inference_ms_p95']:.3f} | {r['unseen_signer_top1']*100:.2f}% | "
            f"{r['unseen_signer_top3']*100:.2f}% |"
        )
    if is_synthetic:
        header.append(
            "\n> **Note:** Accuracy figures above were measured on synthetic held-out signers for pipeline verification only, not real ISL clinical signers."
        )
    return "\n".join(header) + "\n"


def run_benchmark(
    manifest_path: Path,
    test_samples: list[Any],
    *,
    report_dir: Path = Path("artifacts/reports"),
) -> dict[str, Any]:
    with manifest_path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    if not test_samples:
        raise ValueError(
            "No unseen-signer test samples available. Ensure at least 3 distinct accepted signers exist (e.g. S05/S06 in data/signers.csv)."
        )
    x_list = [
        static_to_position_velocity(resample_static_sequence(s.static_seq, SEQUENCE_LENGTH))
        for s in test_samples
    ]
    test_x = np.stack(x_list, axis=0).astype(np.float32)
    test_y = np.array([s.label_idx for s in test_samples], dtype=np.int64)
    assert test_x.shape[1:] == (SEQUENCE_LENGTH, FEATURE_DIM)

    variants = [
        ("baseline_fp32", Path(manifest["models"]["baseline_fp32"]), manifest["baseline_params"]),
        ("pruned_fp32", Path(manifest["models"]["pruned_fp32"]), manifest["pruned_params"]),
        ("pruned_int8", Path(manifest["models"]["pruned_int8"]), manifest["pruned_params"]),
    ]

    report_dir.mkdir(parents=True, exist_ok=True)
    rows = [
        benchmark_onnx_variant(
            name,
            path,
            params,
            test_x,
            test_y,
            preds_csv_path=report_dir / f"preds_{name}.csv",
        )
        for name, path, params in variants
    ]

    is_synthetic = all(s.is_synthetic for s in test_samples)
    md = format_markdown_table(rows, is_synthetic=is_synthetic)

    with (report_dir / "prune_benchmark.json").open("w", encoding="utf-8") as f:
        json.dump({"is_synthetic_only": is_synthetic, "results": rows}, f, indent=2)
    with (report_dir / "prune_benchmark.md").open("w", encoding="utf-8") as f:
        f.write("# SignalCare Prune Track Benchmark\n\n" + md)

    return {"markdown": md, "results": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark float32, pruned, and INT8 ONNX models")
    parser.add_argument("--manifest", type=Path, default=Path("artifacts/models/manifest.json"))
    parser.add_argument("--data", nargs="*", default=[])
    parser.add_argument("--collection-log", type=Path, default=None)
    parser.add_argument("--signers-csv", type=Path, default=Path("data/signers.csv"))
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.data:
        samples = load_capture_files(args.data, collection_log=args.collection_log)
    elif args.synthetic:
        samples = generate_synthetic_dataset(num_signers=12, takes_per_class_per_signer=4, seed=args.seed)
    else:
        raise SystemExit("Provide --data or --synthetic for unseen-signer benchmark.")

    _, _, test_s = signer_wise_split(
        samples,
        val_ratio=0.2,
        test_ratio=0.2,
        seed=args.seed,
        signers_csv=args.signers_csv,
    )
    res = run_benchmark(args.manifest, test_s)
    print(res["markdown"])


if __name__ == "__main__":
    main()
