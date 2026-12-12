"""Generate data-composition report from collection_log.csv and signers.csv (Task T10)."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def build_composition_report(
    log_path: Path = DATA_DIR / "collection_log.csv",
    signers_path: Path = DATA_DIR / "signers.csv",
) -> dict[str, Any]:
    """Summarize accepted/rejected takes per sign and per source tag."""
    with open(log_path, "r", encoding="utf-8", newline="") as f:
        log_rows = list(csv.DictReader(f))

    with open(signers_path, "r", encoding="utf-8", newline="") as f:
        signer_rows = list(csv.DictReader(f))

    accepted = [r for r in log_rows if str(r.get("accepted", "")).lower() == "true"]
    by_source = Counter(r.get("source", "unknown") for r in accepted)
    by_sign_source: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in accepted:
        by_sign_source[r.get("sign", "UNKNOWN")][r.get("source", "unknown")] += 1

    total_accepted = len(accepted)
    imitator_count = by_source.get("team imitation", 0)
    fluent_count = by_source.get("fluent ISL signer", 0)

    return {
        "total_logged": len(log_rows),
        "total_accepted": total_accepted,
        "total_rejected": len(log_rows) - total_accepted,
        "configured_signers": len(signer_rows),
        "active_accepted_signers": len({r.get("signer_code") for r in accepted if r.get("signer_code")}),
        "takes_by_source": dict(by_source),
        "imitator_share": (imitator_count / total_accepted) if total_accepted else None,
        "fluent_share": (fluent_count / total_accepted) if total_accepted else None,
        "takes_per_sign_by_source": {k: dict(v) for k, v in sorted(by_sign_source.items())},
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate SignalCare data composition report.")
    ap.add_argument("--log", type=Path, default=DATA_DIR / "collection_log.csv")
    ap.add_argument("--signers", type=Path, default=DATA_DIR / "signers.csv")
    args = ap.parse_args()
    print(json.dumps(build_composition_report(args.log, args.signers), indent=2))
