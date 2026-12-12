from __future__ import annotations

from typing import Sequence

import torch
import torch.nn as nn

from ml.vocab import FEATURE_DIM, NUM_CLASSES

MAX_PARAM_BUDGET = 1_000_000


def ensure_torch_runtime() -> None:
    """Falls back to PyTorch pure-Python pytree if optional optree C extension is unavailable."""
    try:
        import optree._C  # noqa: F401
    except ImportError:
        import torch.utils._pytree as _pytree

        _pytree._cxx_pytree_dynamo_traceable = False


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())


class TemporalBlock(nn.Module):
    """Residual dilated 1D convolution block with channel-prunable intermediate width."""

    def __init__(
        self,
        in_channels: int,
        mid_channels: int,
        out_channels: int,
        *,
        kernel_size: int = 3,
        dilation: int = 1,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        padding = ((kernel_size - 1) * dilation) // 2
        self.conv1 = nn.Conv1d(in_channels, mid_channels, kernel_size, padding=padding, dilation=dilation)
        self.bn1 = nn.BatchNorm1d(mid_channels)
        self.relu1 = nn.ReLU(inplace=True)
        self.drop = nn.Dropout(dropout)
        self.conv2 = nn.Conv1d(mid_channels, out_channels, kernel_size, padding=padding, dilation=dilation)
        self.bn2 = nn.BatchNorm1d(out_channels)
        self.downsample = (
            nn.Sequential(
                nn.Conv1d(in_channels, out_channels, kernel_size=1),
                nn.BatchNorm1d(out_channels),
            )
            if in_channels != out_channels
            else nn.Identity()
        )
        self.relu_out = nn.ReLU(inplace=True)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = self.relu1(self.bn1(self.conv1(x)))
        out = self.drop(out)
        out = self.bn2(self.conv2(out))
        res = self.downsample(x)
        return self.relu_out(out + res)


class SignTCN(nn.Module):
    """
    Lightweight 1D-TCN sign classifier (<1M parameters).
    Input shape:  (B, T=30, F=294)
    Output shape: (B, num_classes=26) logits
    """

    def __init__(
        self,
        input_dim: int = FEATURE_DIM,
        num_classes: int = NUM_CLASSES,
        block_channels: Sequence[tuple[int, int]] = ((128, 128), (128, 128), (128, 128)),
        head_dim: int = 96,
        dropout: float = 0.2,
    ) -> None:
        super().__init__()
        self.input_dim = input_dim
        self.num_classes = num_classes
        self.block_channels = [tuple(bc) for bc in block_channels]
        self.head_dim = head_dim
        self.dropout = dropout

        stem_out = self.block_channels[0][1]
        self.stem_out = stem_out
        self.stem = nn.Sequential(
            nn.Conv1d(input_dim, stem_out, kernel_size=1),
            nn.BatchNorm1d(stem_out),
            nn.ReLU(inplace=True),
        )

        blocks: list[TemporalBlock] = []
        in_ch = stem_out
        for idx, (mid_ch, out_ch) in enumerate(self.block_channels):
            dilation = 2**idx
            blocks.append(
                TemporalBlock(
                    in_ch,
                    mid_ch,
                    out_ch,
                    kernel_size=3,
                    dilation=dilation,
                    dropout=dropout * 0.75,
                )
            )
            in_ch = out_ch
        self.blocks = nn.ModuleList(blocks)

        self.classifier = nn.Sequential(
            nn.Linear(in_ch, head_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(head_dim, num_classes),
        )

        total = count_parameters(self)
        if total >= MAX_PARAM_BUDGET:
            raise ValueError(f"SignTCN exceeds 1M parameter budget: {total}")

    def forward(self, landmarks: torch.Tensor) -> torch.Tensor:
        # landmarks: (B, T, F) -> (B, F, T)
        x = landmarks.transpose(1, 2)
        x = self.stem(x)
        for block in self.blocks:
            x = block(x)
        pooled = x.mean(dim=-1)
        return self.classifier(pooled)


class SignGRU(nn.Module):
    """
    Alternative 2-layer bidirectional GRU sign classifier (<1M parameters).
    Input shape:  (B, T=30, F=294)
    Output shape: (B, num_classes=26) logits
    """

    def __init__(
        self,
        input_dim: int = FEATURE_DIM,
        num_classes: int = NUM_CLASSES,
        proj_dim: int = 128,
        hidden_dim: int = 128,
        head_dim: int = 96,
        dropout: float = 0.2,
    ) -> None:
        super().__init__()
        self.proj = nn.Sequential(
            nn.Linear(input_dim, proj_dim),
            nn.LayerNorm(proj_dim),
            nn.ReLU(inplace=True),
        )
        self.gru = nn.GRU(
            input_size=proj_dim,
            hidden_size=hidden_dim,
            num_layers=2,
            batch_first=True,
            bidirectional=True,
            dropout=dropout,
        )
        self.head = nn.Sequential(
            nn.Linear(hidden_dim * 2, head_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(head_dim, num_classes),
        )
        total = count_parameters(self)
        if total >= MAX_PARAM_BUDGET:
            raise ValueError(f"SignGRU exceeds 1M parameter budget: {total}")

    def forward(self, landmarks: torch.Tensor) -> torch.Tensor:
        x = self.proj(landmarks)
        out, _ = self.gru(x)
        pooled = out.mean(dim=1)
        return self.head(pooled)


def build_model(arch: str = "tcn", **kwargs: object) -> nn.Module:
    arch_lower = arch.lower()
    if arch_lower == "tcn":
        return SignTCN(**kwargs)  # type: ignore[arg-type]
    if arch_lower == "gru":
        return SignGRU(**kwargs)  # type: ignore[arg-type]
    raise ValueError(f"Unsupported architecture '{arch}'. Expected 'tcn' or 'gru'.")
