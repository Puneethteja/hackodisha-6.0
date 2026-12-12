# Phase 1 Spike 1 & 2 Measured Hardware Results

Measured in Chrome (`Windows NT 10.0; Win64; x64`, Chrome 158).

## Spike 1 — Browser MediaPipe Hand + Pose FPS

| Delegate | Init (ms) | Processed Frames (5s) | Effective FPS | Target (15 fps) | Mean Extract (ms) | P95 Extract (ms) |
|---|---:|---:|---:|---|---:|---:|
| GPU | 326.3 | 25 | 5 | FAIL | 203.02 | 264.8 |
| CPU | 366.2 | 80 | 16 | PASS | 62.51 | 74.3 |

**Decision:** Switched default `LandmarkExtractor` delegate in `packages/recognition/src/landmarks.ts` to `'CPU'`.

## Spike 2 — `onnxruntime-web` Browser Load & Single-Inference Latency (100 iterations)

| Model | Load Time (ms) | Mean (ms) | P50 (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|
| `sign_classifier_fp32.onnx` | 676.5 | 1.111 | 1.1 | 1.7 | 2.7 |
| `sign_classifier_pruned_fp32.onnx` | 15.5 | 0.475 | 0.5 | 0.7 | 1.1 |
| `sign_classifier_pruned_int8.onnx` | 57.6 | 0.956 | 0.9 | 1.5 | 8.1 |
