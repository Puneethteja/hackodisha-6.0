# `ml/` — Sign Classifier, Pruning & INT8 Quantisation

PyTorch sign classifier (`SignTCN` / `SignGRU`, `<1M` parameters), signer-wise training pipeline, ONNX export, structured channel pruning + fine-tuning, INT8 quantisation, and Prune Track benchmark.

> **Data provenance note:** Models currently in `../artifacts/models/` were trained on synthetic landmark sequences (`ml/dataset.py`) to verify the pipeline end-to-end. Re-run the commands below with real signer JSON exports from `/capture.html` before clinical demo evaluation.

## Commands (run from repository root)

### 1. Train (Signer-Wise Split Only)
```bash
# With real capture JSONs:
python -m ml.train --data path/to/takes --collection-log data/collection_log.csv --epochs 40

# Pipeline verification on synthetic signers:
python -m ml.train --synthetic --epochs 25
```

### 2. ONNX Export, Structured Pruning, Fine-Tuning & INT8 Quantisation
```bash
python -m ml.export_prune_quantize --data path/to/takes --collection-log data/collection_log.csv --keep-ratio 0.5 --finetune-epochs 15
```

### 3. Prune Track Comparison Benchmark
Outputs `artifacts/reports/prune_benchmark.md` and `artifacts/reports/prune_benchmark.json`:
```bash
python -m ml.benchmark --data path/to/takes --collection-log data/collection_log.csv
```

### 4. Tests
```bash
python -m pytest -v ml/tests
```
