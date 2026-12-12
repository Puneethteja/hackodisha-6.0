# Phase 1 Spike 1 & 2 Measured Hardware Results

Measured in Chrome (`Windows NT 10.0; Win64; x64`, Chrome 158).

## Spike 1 — Browser MediaPipe Hand + Pose FPS

| Delegate | Init (ms) | Processed Frames (5s) | Effective FPS | Target (15 fps) | Mean Extract (ms) | P95 Extract (ms) |
|---|---:|---:|---:|---|---:|---:|
| CPU | 247.3 | 126 | 25.2 | PASS | 39.31 | 42.7 |
| GPU | 167.8 | 42 | 8.4 | FAIL | 120.55 | 114.1 |

**Decision:** Default `LandmarkExtractor` delegate in `packages/recognition/src/landmarks.ts` is `'CPU'` (`25.2 fps` vs `8.4 fps` GPU).

## Spike 2 — `onnxruntime-web` Browser Load & Single-Inference Latency (100 iterations)

| Model | Load Time (ms) | Mean (ms) | P50 (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|
| `sign_classifier_fp32.onnx` | 431.5 | 0.726 | 0.7 | 1.3 | 1.9 |
| `sign_classifier_pruned_fp32.onnx` | 12.3 | 0.272 | 0.3 | 0.4 | 0.4 |
| `sign_classifier_pruned_int8.onnx` | 34.3 | 0.460 | 0.4 | 0.8 | 2.5 |
