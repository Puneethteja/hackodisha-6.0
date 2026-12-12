# `@signalcare/recognition` (Puneeth — Browser ML & Capture)

In-browser MediaPipe landmark extraction, landmarks-only capture tool, `onnxruntime-web` sign classifier, and Phase 1 Spike 1 & 2 benchmarks.

## Quick Start

```bash
cd packages/recognition
npm install
npm run sync:assets   # copies ONNX models from ../../artifacts/models/ to public/models/
npm run dev           # starts http://localhost:5174/
```

Pages served on `http://localhost:5174/`:
- `/` — Launcher
- `/capture.html` — Landmarks-only data collection tool for Vardhan (zero video frames/blobs stored)
- `/spike1.html` — PRD 13.4 Spike 1: MediaPipe Hand + Pose browser FPS benchmark
- `/spike2.html` — PRD 13.4 Spike 2: `onnxruntime-web` model load & inference latency benchmark

## Frozen Contract for Raghavendra (Kiosk UI)

Defined in [`src/contract.ts`](./src/contract.ts) with shared vocabulary in [`../../shared/vocabulary.json`](../../shared/vocabulary.json):

```ts
import { SignalCareRecognizer } from '@signalcare/recognition';

const recognizer = new SignalCareRecognizer({
  modelUrl: '/models/sign_classifier_pruned_int8.onnx',
});

recognizer.onQuality((hint) => {
  // 'hands_out_of_frame' | 'too_dark' | 'ok'
});

recognizer.onCandidates((top3, decision) => {
  // top3: [{ sign: string, p: number }][], decision: 'single' | 'top2' | 'retry'
});

await recognizer.start(videoElement);
// Manual overrides: recognizer.manualStart(), recognizer.manualDone(), recognizer.stop()
```

## Verification

```bash
npm test
npm run typecheck
npm run build
npm run build:pages
```
