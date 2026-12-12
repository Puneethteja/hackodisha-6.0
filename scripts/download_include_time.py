#!/usr/bin/env python3
"""Download and extract ONLY the 3 INCLUDE Days_and_Time zip files from Zenodo record 4010759.

Targets:
  - Days_and_Time_1of3.zip
  - Days_and_Time_2of3.zip
  - Days_and_Time_3of3.zip
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import requests

RECORD_ID = "4010759"
TARGET_FILES = (
    "Days_and_Time_1of3.zip",
    "Days_and_Time_2of3.zip",
    "Days_and_Time_3of3.zip",
)
DEFAULT_OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "include_raw"
HEADERS = {"User-Agent": "SignalCare-DataPrep/1.0"}


def fetch_record_files(record_id: str = RECORD_ID) -> dict[str, dict[str, object]]:
    """Query Zenodo API for exact file download URLs and sizes."""
    api_url = f"https://zenodo.org/api/records/{record_id}"
    resp = requests.get(api_url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    files = {}
    for entry in data.get("files", []):
        key = entry.get("key")
        if key in TARGET_FILES:
            files[key] = {
                "url": entry["links"]["self"],
                "size": int(entry.get("size", 0)),
                "checksum": entry.get("checksum", ""),
            }
    return files


def download_file(url: str, dest: Path, expected_size: int = 0) -> int:
    """Stream-download a file to dest with resume support, skipping if already complete."""
    if dest.exists() and expected_size > 0 and dest.stat().st_size == expected_size:
        print(f"Skipping existing complete file: {dest.name} ({expected_size / (1024**2):.1f} MB)", flush=True)
        return dest.stat().st_size

    tmp = dest.with_suffix(dest.suffix + ".part")
    existing = tmp.stat().st_size if tmp.exists() else 0
    headers = dict(HEADERS)
    mode = "wb"
    if existing > 0 and (expected_size == 0 or existing < expected_size):
        headers["Range"] = f"bytes={existing}-"
        mode = "ab"
        print(f"Resuming {dest.name} from {existing / (1024**2):.1f} MB...", flush=True)

    with requests.get(url, headers=headers, stream=True, timeout=60) as resp:
        if resp.status_code == 416:
            existing = 0
            mode = "wb"
        else:
            resp.raise_for_status()
            if resp.status_code == 200 and mode == "ab":
                existing = 0
                mode = "wb"
        written = existing
        last_mb = int(written / (25 * 1024 * 1024))
        with open(tmp, mode) as out:
            for chunk in resp.iter_content(chunk_size=262144):
                if not chunk:
                    continue
                out.write(chunk)
                written += len(chunk)
                cur_mb = int(written / (25 * 1024 * 1024))
                if cur_mb > last_mb:
                    last_mb = cur_mb
                    print(f"  {dest.name}: {written / (1024**2):.1f} MB", flush=True)
    tmp.replace(dest)
    print(f"Downloaded: {dest.name} ({written / (1024**2):.1f} MB)", flush=True)
    return written


def extract_zips(out_dir: Path) -> None:
    """Extract the 3 Days_and_Time zip archives into out_dir."""
    for name in TARGET_FILES:
        zpath = out_dir / name
        if not zpath.exists():
            raise FileNotFoundError(f"Missing zip: {zpath}")
        print(f"Extracting {name}...", flush=True)
        with zipfile.ZipFile(zpath, "r") as zf:
            zf.extractall(out_dir)


def verify_classes(out_dir: Path) -> dict[str, int]:
    """Verify Today and Yesterday folders exist and count .MOV/.MP4 clips."""
    counts: dict[str, int] = {}
    for folder_name in ("73. Today", "75. Yesterday"):
        matches = list(out_dir.rglob(folder_name))
        if not matches:
            raise FileNotFoundError(f"Expected folder '{folder_name}' not found under {out_dir}")
        videos = [
            p
            for m in matches
            for p in m.rglob("*")
            if p.is_file() and p.suffix.lower() in {".mov", ".mp4"}
        ]
        counts[folder_name] = len(videos)
    return counts


def main() -> int:
    ap = argparse.ArgumentParser(description="Download & extract INCLUDE Days_and_Time zips only.")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    record_files = fetch_record_files()
    missing = [f for f in TARGET_FILES if f not in record_files]
    if missing:
        print(f"ERROR: Zenodo record {RECORD_ID} missing expected files: {missing}", file=sys.stderr)
        return 1

    total_bytes = 0
    for name in TARGET_FILES:
        info = record_files[name]
        total_bytes += download_file(str(info["url"]), args.out_dir / name, int(info["size"]))

    extract_zips(args.out_dir)
    counts = verify_classes(args.out_dir)
    print(f"Total zip size: {total_bytes / (1024**3):.2f} GB ({total_bytes} bytes)")
    print(f"Verified video counts: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
