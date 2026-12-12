#!/usr/bin/env python3
"""verify_split.py — independent guard for H4 + finding F04. Run BEFORE training.
Usage: python verify_split.py data/signers.csv <takes_dir | session_export.json>"""
import csv, json, sys, os, glob
from collections import defaultdict, Counter

def load_signers(p):
    with open(p, newline="", encoding="utf-8") as f:
        return {r["signer_code"].strip(): r["split"].strip().lower() for r in csv.DictReader(f)}

def load_takes(path):
    files = sorted(glob.glob(os.path.join(path, "*.json"))) if os.path.isdir(path) else [path]
    out = []
    for fp in files:
        with open(fp, encoding="utf-8") as f: d = json.load(f)
        for t in (d.get("takes") or [d]):
            m = t.get("meta") or t.get("metadata") or {}
            out.append({"signer": m.get("signer_code") or m.get("signerId"),
                        "source": m.get("source", "team imitation"),
                        "qa": str(m.get("qa_flag", "ok"))})
    return out

def verify(signers_csv, takes_path):
    smap, takes = load_signers(signers_csv), load_takes(takes_path)
    errs, warns = [], []
    if not takes: errs.append("no takes found")
    unmapped = sorted({t["signer"] for t in takes if t["signer"] not in smap})
    if unmapped: errs.append(f"UNMAPPED SIGNERS {unmapped}: dataset.py would SILENTLY randomise the split (F04)")
    bysplit = defaultdict(set)
    for t in takes:
        s = smap.get(t["signer"])
        if s: bysplit[s].add(t["signer"])
    for a, b in (("train","val"), ("train","test"), ("val","test")):
        ov = bysplit[a] & bysplit[b]
        if ov: errs.append(f"SIGNER LEAK {a}/{b}: {sorted(ov)}")
    ds = [t for t in takes if smap.get(t["signer"]) == "test" and t["source"] == "dataset signer"]
    if ds: errs.append(f"H4 VIOLATION: {len(ds)} dataset-signer takes in TEST (train-only)")
    if len(bysplit["test"]) < 2: warns.append(f"test has {len(bysplit['test'])} signer(s); PRD wants >=2")
    flagged = [t for t in takes if t["qa"].upper().startswith("REVIEW")]
    if flagged: warns.append(f"{len(flagged)} REVIEW-flagged takes present (Format A does not auto-reject)")
    print(f"takes={len(takes)} | " + str({k: sorted(v) for k, v in sorted(bysplit.items())}))
    print("sources:", dict(Counter(t["source"] for t in takes)))
    for w in warns: print("WARN:", w)
    for e in errs: print("FAIL:", e)
    print("SPLIT VERDICT:", "UNSAFE - DO NOT TRAIN" if errs else "SAFE")
    return 1 if errs else 0

if __name__ == "__main__":
    sys.exit(verify(sys.argv[1], sys.argv[2]))
