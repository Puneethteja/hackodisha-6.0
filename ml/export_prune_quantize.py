from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import onnx
import torch
import torch.nn as nn
from onnxruntime.quantization import QuantType, quantize_dynamic
from torch.utils.data import DataLoader

from ml.dataset import (
    LandmarkSequenceDataset,
    TakeSample,
    generate_synthetic_dataset,
    load_capture_files,
    signer_wise_split,
)
from ml.models import SignTCN, TemporalBlock, count_parameters, ensure_torch_runtime
from ml.train import evaluate_model, set_seed
from ml.vocab import FEATURE_DIM, NUM_CLASSES, SEQUENCE_LENGTH


def _copy_bn(src: nn.BatchNorm1d, dst: nn.BatchNorm1d, idx: torch.Tensor) -> None:
    with torch.no_grad():
        dst.weight.copy_(src.weight[idx])
        dst.bias.copy_(src.bias[idx])
        if src.running_mean is not None and dst.running_mean is not None:
            dst.running_mean.copy_(src.running_mean[idx])
        if src.running_var is not None and dst.running_var is not None:
            dst.running_var.copy_(src.running_var[idx])
        if src.num_batches_tracked is not None and dst.num_batches_tracked is not None:
            dst.num_batches_tracked.copy_(src.num_batches_tracked)


def structured_prune_tcn(model: SignTCN, keep_ratio: float = 0.5) -> SignTCN:
    """
    Physically removes the lowest L1-norm channels from SignTCN (stem, residual blocks,
    and classifier hidden layer), producing a strictly smaller SignTCN architecture.
    """
    if not (0.15 <= keep_ratio < 1.0):
        raise ValueError(f"keep_ratio must be in [0.15, 1.0), got {keep_ratio}")

    # Require uniform stream width across blocks for clean residual alignment
    stream_width = model.stem_out
    k_stream = max(16, int(round(stream_width * keep_ratio)))

    # Score shared residual stream channels across stem + all blocks' conv2 + classifier input
    with torch.no_grad():
        stream_score = model.stem[0].weight.abs().sum(dim=(1, 2))  # type: ignore[union-attr]
        for blk in model.blocks:
            assert isinstance(blk, TemporalBlock)
            stream_score = stream_score + blk.conv2.weight.abs().sum(dim=(1, 2))
        stream_score = stream_score + model.classifier[0].weight.abs().sum(dim=0)  # type: ignore[union-attr]
        stream_idx = torch.topk(stream_score, k=k_stream, largest=True).indices.sort().values

        # Score each block's intermediate channels
        mid_indices: list[torch.Tensor] = []
        new_block_channels: list[tuple[int, int]] = []
        for blk in model.blocks:
            assert isinstance(blk, TemporalBlock)
            mid_w = blk.conv1.out_channels
            k_mid = max(16, int(round(mid_w * keep_ratio)))
            mid_score = blk.conv1.weight.abs().sum(dim=(1, 2)) + blk.conv2.weight.abs().sum(dim=(0, 2))
            m_idx = torch.topk(mid_score, k=k_mid, largest=True).indices.sort().values
            mid_indices.append(m_idx)
            new_block_channels.append((k_mid, k_stream))

        # Score classifier hidden units
        head_linear1 = model.classifier[0]
        head_linear2 = model.classifier[3]
        assert isinstance(head_linear1, nn.Linear) and isinstance(head_linear2, nn.Linear)
        k_head = max(16, int(round(model.head_dim * keep_ratio)))
        head_score = head_linear1.weight.abs().sum(dim=1) + head_linear2.weight.abs().sum(dim=0)
        head_idx = torch.topk(head_score, k=k_head, largest=True).indices.sort().values

        pruned = SignTCN(
            input_dim=model.input_dim,
            num_classes=model.num_classes,
            block_channels=new_block_channels,
            head_dim=k_head,
            dropout=model.dropout,
        )

        # Copy stem
        src_stem_conv: nn.Conv1d = model.stem[0]  # type: ignore[assignment]
        dst_stem_conv: nn.Conv1d = pruned.stem[0]  # type: ignore[assignment]
        dst_stem_conv.weight.copy_(src_stem_conv.weight[stream_idx])
        if src_stem_conv.bias is not None and dst_stem_conv.bias is not None:
            dst_stem_conv.bias.copy_(src_stem_conv.bias[stream_idx])
        _copy_bn(model.stem[1], pruned.stem[1], stream_idx)  # type: ignore[arg-type]

        # Copy blocks
        for i, (src_blk, dst_blk) in enumerate(zip(model.blocks, pruned.blocks)):
            assert isinstance(src_blk, TemporalBlock) and isinstance(dst_blk, TemporalBlock)
            m_idx = mid_indices[i]

            dst_blk.conv1.weight.copy_(src_blk.conv1.weight[m_idx][:, stream_idx, :])
            if src_blk.conv1.bias is not None and dst_blk.conv1.bias is not None:
                dst_blk.conv1.bias.copy_(src_blk.conv1.bias[m_idx])
            _copy_bn(src_blk.bn1, dst_blk.bn1, m_idx)

            dst_blk.conv2.weight.copy_(src_blk.conv2.weight[stream_idx][:, m_idx, :])
            if src_blk.conv2.bias is not None and dst_blk.conv2.bias is not None:
                dst_blk.conv2.bias.copy_(src_blk.conv2.bias[stream_idx])
            _copy_bn(src_blk.bn2, dst_blk.bn2, stream_idx)

        # Copy classifier head
        dst_h1: nn.Linear = pruned.classifier[0]  # type: ignore[assignment]
        dst_h2: nn.Linear = pruned.classifier[3]  # type: ignore[assignment]
        dst_h1.weight.copy_(head_linear1.weight[head_idx][:, stream_idx])
        dst_h1.bias.copy_(head_linear1.bias[head_idx])
        dst_h2.weight.copy_(head_linear2.weight[:, head_idx])
        dst_h2.bias.copy_(head_linear2.bias)

    return pruned


def finetune_pruned(
    model: SignTCN,
    train_samples: list[TakeSample],
    val_samples: list[TakeSample],
    *,
    epochs: int = 15,
    batch_size: int = 32,
    lr: float = 5e-4,
    seed: int = 42,
) -> SignTCN:
    set_seed(seed)
    device = torch.device("cpu")
    model = model.to(device)

    train_ds = LandmarkSequenceDataset(train_samples, augment=True, seed=seed)
    val_ds = LandmarkSequenceDataset(val_samples, augment=False, seed=seed)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_val = -1.0
    best_state: dict[str, torch.Tensor] | None = None

    for _ in range(epochs):
        model.train()
        for x, y in train_loader:
            optimizer.zero_grad()
            loss = criterion(model(x.to(device)), y.to(device))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            optimizer.step()
        scheduler.step()

        metrics = evaluate_model(model, val_loader, device)
        if metrics["top1_accuracy"] >= best_val:
            best_val = metrics["top1_accuracy"]
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)
    return model


def export_onnx(model: nn.Module, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    model_cpu = model.cpu().eval()
    dummy = torch.randn(1, SEQUENCE_LENGTH, FEATURE_DIM, dtype=torch.float32)

    torch.onnx.export(
        model_cpu,
        (dummy,),
        str(out_path),
        export_params=True,
        opset_version=17,
        do_constant_folding=True,
        input_names=["landmarks"],
        output_names=["logits"],
        dynamic_axes={"landmarks": {0: "batch"}, "logits": {0: "batch"}},
        dynamo=False,
    )
    onnx_model = onnx.load(str(out_path))
    onnx.checker.check_model(onnx_model)
    return out_path


def quantize_onnx_int8(fp32_path: Path, int8_path: Path) -> Path:
    int8_path.parent.mkdir(parents=True, exist_ok=True)
    quantize_dynamic(
        model_input=str(fp32_path),
        model_output=str(int8_path),
        weight_type=QuantType.QUInt8,
    )
    onnx_model = onnx.load(str(int8_path))
    onnx.checker.check_model(onnx_model)
    return int8_path


def run_export_prune_quantize(
    checkpoint_path: Path,
    train_samples: list[TakeSample],
    val_samples: list[TakeSample],
    *,
    keep_ratio: float = 0.5,
    finetune_epochs: int = 15,
    output_dir: Path = Path("artifacts/models"),
    seed: int = 42,
) -> dict[str, Any]:
    ensure_torch_runtime()
    ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    if ckpt.get("arch", "tcn") != "tcn":
        raise ValueError("Structured pruning pipeline targets SignTCN checkpoint.")

    baseline = SignTCN()
    baseline.load_state_dict(ckpt["state_dict"])
    baseline.eval()

    output_dir.mkdir(parents=True, exist_ok=True)
    fp32_path = export_onnx(baseline, output_dir / "sign_classifier_fp32.onnx")

    pruned = structured_prune_tcn(baseline, keep_ratio=keep_ratio)
    pruned = finetune_pruned(
        pruned,
        train_samples,
        val_samples,
        epochs=finetune_epochs,
        seed=seed,
    )
    pruned_ckpt = checkpoint_path.parent / "sign_tcn_pruned_fp32.pt"
    torch.save(
        {
            "arch": "tcn",
            "block_channels": pruned.block_channels,
            "head_dim": pruned.head_dim,
            "state_dict": pruned.state_dict(),
            "param_count": count_parameters(pruned),
        },
        pruned_ckpt,
    )
    pruned_fp32_path = export_onnx(pruned, output_dir / "sign_classifier_pruned_fp32.onnx")
    pruned_int8_path = quantize_onnx_int8(
        pruned_fp32_path, output_dir / "sign_classifier_pruned_int8.onnx"
    )

    manifest = {
        "baseline_params": count_parameters(baseline),
        "pruned_params": count_parameters(pruned),
        "keep_ratio": keep_ratio,
        "models": {
            "baseline_fp32": str(fp32_path),
            "pruned_fp32": str(pruned_fp32_path),
            "pruned_int8": str(pruned_int8_path),
        },
    }
    with (output_dir / "manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Export, prune, fine-tune & INT8 quantise SignTCN")
    parser.add_argument("--checkpoint", type=Path, default=Path("artifacts/checkpoints/sign_tcn_fp32.pt"))
    parser.add_argument("--data", nargs="*", default=[], help="Capture JSON files or directories")
    parser.add_argument("--collection-log", type=Path, default=None)
    parser.add_argument("--signers-csv", type=Path, default=Path("data/signers.csv"))
    parser.add_argument("--synthetic", action="store_true", help="Use synthetic dataset")
    parser.add_argument("--keep-ratio", type=float, default=0.5)
    parser.add_argument("--finetune-epochs", type=int, default=15)
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/models"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.data:
        samples = load_capture_files(args.data, collection_log=args.collection_log)
    elif args.synthetic:
        samples = generate_synthetic_dataset(num_signers=12, takes_per_class_per_signer=4, seed=args.seed)
    else:
        raise SystemExit("Provide --data or --synthetic for fine-tuning.")

    train_s, val_s, _ = signer_wise_split(
        samples,
        val_ratio=0.2,
        test_ratio=0.2,
        seed=args.seed,
        signers_csv=args.signers_csv,
    )
    manifest = run_export_prune_quantize(
        args.checkpoint,
        train_s,
        val_s,
        keep_ratio=args.keep_ratio,
        finetune_epochs=args.finetune_epochs,
        output_dir=args.output_dir,
        seed=args.seed,
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
