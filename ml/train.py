from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import confusion_matrix, f1_score
from torch.utils.data import DataLoader

from ml.dataset import (
    LandmarkSequenceDataset,
    TakeSample,
    generate_synthetic_dataset,
    load_capture_files,
    signer_wise_split,
)
from ml.models import build_model, count_parameters, ensure_torch_runtime
from ml.vocab import CLASSES, NUM_CLASSES


def set_seed(seed: int) -> None:
    ensure_torch_runtime()
    np.random.seed(seed)
    torch.manual_seed(seed)


@torch.no_grad()
def evaluate_model(
    model: nn.Module,
    loader: DataLoader[tuple[torch.Tensor, torch.Tensor]],
    device: torch.device,
) -> dict[str, Any]:
    model.eval()
    all_preds: list[int] = []
    all_top3_hits: list[int] = []
    all_targets: list[int] = []

    for x, y in loader:
        x = x.to(device)
        logits = model(x)
        probs = torch.softmax(logits, dim=-1).cpu()
        top3 = torch.topk(probs, k=min(3, probs.shape[-1]), dim=-1).indices
        preds = top3[:, 0]

        for i in range(len(y)):
            target = int(y[i].item())
            all_targets.append(target)
            all_preds.append(int(preds[i].item()))
            all_top3_hits.append(1 if target in top3[i].tolist() else 0)

    n = len(all_targets)
    if n == 0:
        return {
            "samples": 0,
            "top1_accuracy": 0.0,
            "top3_accuracy": 0.0,
            "macro_f1": 0.0,
            "per_class_accuracy": {c: 0.0 for c in CLASSES},
            "confusion_matrix": [],
        }

    top1 = sum(int(p == t) for p, t in zip(all_preds, all_targets)) / n
    top3_acc = sum(all_top3_hits) / n
    macro_f1 = float(
        f1_score(all_targets, all_preds, labels=list(range(NUM_CLASSES)), average="macro", zero_division=0)
    )
    cm = confusion_matrix(all_targets, all_preds, labels=list(range(NUM_CLASSES)))

    per_class_acc: dict[str, float] = {}
    for cls_idx, cls_name in enumerate(CLASSES):
        total_c = int(cm[cls_idx].sum())
        per_class_acc[cls_name] = round(float(cm[cls_idx, cls_idx]) / total_c, 4) if total_c > 0 else 0.0

    return {
        "samples": len(all_targets),
        "top1_accuracy": round(top1, 4),
        "top3_accuracy": round(top3_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class_accuracy": per_class_acc,
        "confusion_matrix": cm.tolist(),
    }


def train_pipeline(
    train_samples: list[TakeSample],
    val_samples: list[TakeSample],
    test_samples: list[TakeSample],
    *,
    arch: str = "tcn",
    epochs: int = 35,
    batch_size: int = 32,
    lr: float = 1e-3,
    seed: int = 42,
    checkpoint_dir: Path = Path("artifacts/checkpoints"),
    report_dir: Path = Path("artifacts/reports"),
) -> dict[str, Any]:
    set_seed(seed)
    device = torch.device("cpu")

    train_ds = LandmarkSequenceDataset(train_samples, augment=True, seed=seed)
    val_ds = LandmarkSequenceDataset(val_samples, augment=False, seed=seed)
    test_ds = LandmarkSequenceDataset(test_samples, augment=False, seed=seed)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=False)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False) if test_samples else None

    model = build_model(arch).to(device)
    param_count = count_parameters(model)
    assert param_count < 1_000_000, f"Parameter budget exceeded: {param_count}"

    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_val_top1 = -1.0
    best_state: dict[str, torch.Tensor] | None = None
    history: list[dict[str, float]] = []

    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        total_items = 0

        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model(x)
            loss = criterion(logits, y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            optimizer.step()

            running_loss += float(loss.item()) * x.size(0)
            total_items += x.size(0)

        scheduler.step()
        val_metrics = evaluate_model(model, val_loader, device)
        avg_loss = running_loss / max(total_items, 1)
        history.append(
            {
                "epoch": epoch,
                "train_loss": round(avg_loss, 4),
                "val_top1": val_metrics["top1_accuracy"],
                "val_top3": val_metrics["top3_accuracy"],
                "val_macro_f1": val_metrics["macro_f1"],
            }
        )

        if val_metrics["top1_accuracy"] >= best_val_top1:
            best_val_top1 = val_metrics["top1_accuracy"]
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    ckpt_path = checkpoint_dir / f"sign_{arch}_fp32.pt"
    torch.save(
        {
            "arch": arch,
            "state_dict": model.state_dict(),
            "param_count": param_count,
            "classes": list(CLASSES),
        },
        ckpt_path,
    )

    val_final = evaluate_model(model, val_loader, device)
    test_final = evaluate_model(model, test_loader, device) if test_loader else None

    summary = {
        "arch": arch,
        "param_count": param_count,
        "checkpoint": str(ckpt_path),
        "is_synthetic_only": all(s.is_synthetic for s in train_samples + val_samples + test_samples),
        "splits": {
            "train_signers": sorted({s.signer_id for s in train_samples}),
            "val_signers": sorted({s.signer_id for s in val_samples}),
            "test_signers": sorted({s.signer_id for s in test_samples}),
            "train_takes": len(train_samples),
            "val_takes": len(val_samples),
            "test_takes": len(test_samples),
        },
        "val_metrics": val_final,
        "test_metrics": test_final,
        "history": history,
    }

    report_path = report_dir / "train_metrics.json"
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Train SignalCare sign classifier")
    parser.add_argument("--data", nargs="*", default=[], help="Capture JSON files or directories")
    parser.add_argument("--collection-log", type=Path, default=None, help="Optional collection_log.csv to skip rejected takes")
    parser.add_argument("--signers-csv", type=Path, default=Path("data/signers.csv"), help="Optional signers.csv split mapping")
    parser.add_argument("--synthetic", action="store_true", help="Use synthetic dataset for pipeline verification")
    parser.add_argument("--arch", choices=["tcn", "gru"], default="tcn")
    parser.add_argument("--epochs", type=int, default=35)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.data:
        samples = load_capture_files(args.data, collection_log=args.collection_log)
    elif args.synthetic:
        samples = generate_synthetic_dataset(num_signers=12, takes_per_class_per_signer=4, seed=args.seed)
    else:
        raise SystemExit("Provide --data <json files or dir...> or --synthetic for verification.")

    train_s, val_s, test_s = signer_wise_split(
        samples,
        val_ratio=0.2,
        test_ratio=0.2,
        seed=args.seed,
        signers_csv=args.signers_csv,
    )
    summary = train_pipeline(
        train_s,
        val_s,
        test_s,
        arch=args.arch,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        seed=args.seed,
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "history"}, indent=2))


if __name__ == "__main__":
    main()
