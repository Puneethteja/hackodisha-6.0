# UPSTREAM REVIEW — 2026-12-12 — branch vardhan (5cfee76) vs origin/main (80610e1) / upstream/main (3b77ef9)

## 1. SUMMARY
- `vardhan` (`5cfee76`) and `origin/main` (`80610e1`) have **0 file differences**; `upstream/main` (`3b77ef9`, Puneeth PR #6) is ahead by 17 files and fixes vocabulary alignment + adds Vardhan QA export support.
- **0 BLOCKER**, **1 HIGH** (`origin/main` still on `vocabulary.json` v1.0.0 until `3b77ef9` is merged), **5 MEDIUM**, **1 LOW**, **2 INFO**.
- Privacy invariants pass completely (no video blobs, frames, network leaks, or API keys in browser code).
- **Our files (`data/`, `scripts/`, `ts/`, `tests/`, `agent.md`, `.gitignore`) were untouched upstream.** `.gitignore` merged cleanly in `80610e1` with no conflict.
- **Collection safe to start:** Only after merging `upstream/main` (`3b77ef9`) so `capture.html` uses the 26 canonical labels (`v1.1.0`) and `source`/`fluency` fields.

---

## 2. FINDINGS

### [HIGH] F01 — `origin/main` (`80610e1`) still has misaligned `vocabulary.json` v1.0.0 (fixed in `upstream/main` `3b77ef9`)
File: `shared/vocabulary.json:7-64` (on `80610e1` / `vardhan` `5cfee76`)
Evidence:
```json
"signs": ["PAIN", "FEVER", "COUGH", "HEADACHE", "CHEST_PAIN", "BREATHING_DIFFICULTY", ...]
```
Impact: Collecting on `80610e1` would record 14 wrong/missing class names (`HEADACHE`, `CHEST_PAIN`, `FATIGUE`, etc.) instead of the canonical 26 (`HELP`, `CHEST`, `STOMACH`, `WEAKNESS`, etc.). Already fixed in `upstream/main` (`3b77ef9`, `vocabulary.json` v1.1.0).
Suggested fix: Merge `upstream/main` (`3b77ef9`) into `vardhan` and `origin/main` before any collection.
Owner: Vardhan / Puneeth

### [MEDIUM] F02 — `origin/main` (`80610e1`) lacks `source`, `fluency`, and `extract_landmarks.py` ingestion (fixed in `upstream/main` `3b77ef9`)
File: `packages/recognition/src/contract.ts:59-70` & `ml/dataset.py` (on `80610e1`)
Evidence: `CaptureTakeMetadata` on `80610e1` omits `source` and `fluency`; `upstream/main` (`3b77ef9`) adds `SignerSource`, `SignerFluency`, `exportVardhanTakes()`, and `_vardhan_frame_to_canonical()` in `ml/dataset.py`.
Impact: Without merging `3b77ef9`, browser captures lack Data Pack §5 provenance fields and `dataset.py` cannot ingest `extract_landmarks.py` files.
Suggested fix: Merge `upstream/main` (`3b77ef9`).
Owner: Vardhan

### [MEDIUM] F03 — `exportVardhanTakes()` resets take counter per session & omits device name in `device_lighting`
File: `packages/recognition/src/capture.ts:207-265` (on `upstream/main` `3b77ef9`)
Evidence:
```ts
const counters = new Map<string, number>();
...
device_lighting: take.metadata.lighting,
```
Impact: Reloading `capture.html` resets `takeNum` to `1` (risking filename collisions like `S01_PAIN_01.json` across sessions), and `device_lighting` only records `'bright'|'normal'|'low'` without device info (Data Pack §5 asks for `device and lighting`).
Suggested fix: Add an optional `device` text input in `capture.html` and a starting take offset (or timestamp suffix) in `exportVardhanTakes()`.
Owner: Puneeth

### [MEDIUM] F04 — `signer_wise_split` silently falls back to random split if any signer is absent from `signers.csv`
File: `ml/dataset.py:198-206` (on `upstream/main` `3b77ef9`)
Evidence:
```python
if signer_map and all(s.signer_id in signer_map for s in human_samples) and human_samples:
    train = ...
else:
    rng = np.random.default_rng(seed)
```
Impact: Adding a new signer (e.g. `S07`) without updating `data/signers.csv` silently ignores `signers.csv` for *all* signers and reshuffles `S05`/`S06` out of `test`. Also Format A (`extract_landmarks.py` JSON) in `load_capture_files` does not reject `qa_flag == "REVIEW"` when `collection_log` is omitted.
Suggested fix: Raise `ValueError` when `signers_csv` is provided and any human signer is unmapped (or honor mapped signers first).
Owner: Puneeth

### [MEDIUM] F05 — `feature_parity_fixture.json` & `segmentation.ts` edge-case gaps
File: `shared/feature_parity_fixture.json` & `packages/recognition/src/segmentation.ts:164-191`
Evidence: `feature_parity_fixture.json` (19 frames) tests `<30` frames and `leftHand=None`, but omits both-hands-missing, `>30` frames, `0`/`1` frame, and zero shoulder width. `segmentation.ts` treats `!handsPresent` as an idle/end-hold frame rather than rejecting `>0.3s` hands-out-of-frame takes.
Impact: Subtle parity drift on degenerate inputs would go undetected; partially occluded takes could still be classified in live mode (though `qa_takes.py` catches them in offline collection).
Suggested fix: Expand `feature_parity_fixture.json` with edge-case frames and add a missing-hand ratio check in `SegmentationStateMachine` if desired.
Owner: Puneeth

### [MEDIUM] F06 — ML and Browser test suites could not run in this environment
File: `ml/tests/test_ml_pipeline.py:7` & `packages/recognition/package.json`
Evidence: `python -m pytest -v ml/tests` failed collection (`No module named 'onnxruntime'`); `npm test` failed (`'vitest' is not recognized`, `node_modules` absent).
Impact: `ml/tests` and `recognition.test.ts` are **UNVERIFIED** on this machine.
Suggested fix: Run both suites in an environment with `onnxruntime` (Python 3.11/3.12) and `npm ci` in `packages/recognition`.
Owner: Puneeth / Vardhan

### [LOW] F07 — `CaptureTakeMetadata.dominantHand` still permits `'ambidextrous'` in `contract.ts`
File: `packages/recognition/src/contract.ts:67`
Evidence: `dominantHand: 'left' | 'right' | 'ambidextrous';` (though `capture.html` in `3b77ef9` restricts the dropdown to `right` | `left`).
Impact: Low; `exportVardhanTakes()` maps non-`'left'` to `'right'`.
Suggested fix: Align type to `'left' | 'right'` if ambidextrous is out of scope.
Owner: Puneeth

### [INFO] F08 — Privacy invariants verified clean
File: `packages/recognition/src/landmarks.ts:146-147`, `captureApp.ts:93-94`
Evidence: `drawImage`/`getImageData` only computes scalar `luma` on a `32x24` offscreen canvas; `Blob`/`createObjectURL` only downloads `application/json` landmarks. Zero `MediaRecorder`, `toDataURL`, `fetch`, `WebSocket`, `IndexedDB`, `localStorage`, or API keys found.
Impact: Compliant with PRD / H6 / H8 / H9.

### [INFO] F09 — Synthetic benchmark & parameter budget rules enforced
File: `ml/models.py:10,120,170`, `artifacts/reports/train_metrics.json`, `artifacts/reports/prune_benchmark.md`
Evidence: `SignTCN` = 350,138 params (<1M enforced); `train_metrics.json` sets `"is_synthetic_only": true`; `prune_benchmark.md` is generated by `ml/benchmark.py` with explicit synthetic-only disclaimer.

---

## 3. VERBATIM ARTIFACTS

### 3.1 `shared/vocabulary.json` (`upstream/main` `3b77ef9`, v1.1.0)
```json
{
  "version": "1.1.0",
  "sequenceLength": 30,
  "poseLandmarkIndices": [0, 11, 12, 13, 14, 15, 16],
  "numHandLandmarks": 21,
  "featureDim": 294,
  "wave1Signs": [
    "PAIN",
    "HELP",
    "CHEST",
    "STOMACH",
    "HEAD",
    "BREATHLESS",
    "FEVER",
    "VOMIT",
    "YES",
    "NO",
    "BLEEDING",
    "DIZZY"
  ],
  "signs": [
    "PAIN",
    "HELP",
    "CHEST",
    "STOMACH",
    "HEAD",
    "BREATHLESS",
    "FEVER",
    "VOMIT",
    "YES",
    "NO",
    "BLEEDING",
    "DIZZY",
    "BACK",
    "COUGH",
    "WEAKNESS",
    "DOCTOR",
    "WATER",
    "MEDICINE",
    "ALLERGY",
    "DIABETES",
    "BLOOD-PRESSURE",
    "PREGNANT",
    "TODAY",
    "YESTERDAY"
  ],
  "specialClasses": [
    "NO-SIGN",
    "UNKNOWN"
  ],
  "classes": [
    "PAIN",
    "HELP",
    "CHEST",
    "STOMACH",
    "HEAD",
    "BREATHLESS",
    "FEVER",
    "VOMIT",
    "YES",
    "NO",
    "BLEEDING",
    "DIZZY",
    "BACK",
    "COUGH",
    "WEAKNESS",
    "DOCTOR",
    "WATER",
    "MEDICINE",
    "ALLERGY",
    "DIABETES",
    "BLOOD-PRESSURE",
    "PREGNANT",
    "TODAY",
    "YESTERDAY",
    "NO-SIGN",
    "UNKNOWN"
  ]
}
```

### 3.2 `CaptureSessionExport` & Related Types (`packages/recognition/src/contract.ts`, `upstream/main` `3b77ef9`)
```ts
export interface Point3D {
  x: number;
  y: number;
  z: number;
}

export interface LandmarkFrame {
  tMs: number;
  pose: (Point3D | null)[];
  leftHand: Point3D[] | null;
  rightHand: Point3D[] | null;
  luma?: number;
}

export type SignerSource = 'team imitation' | 'fluent ISL signer' | 'dataset signer';
export type SignerFluency = 'none' | 'learner' | 'fluent';

export interface CaptureTakeMetadata {
  schemaVersion: '1.0.0';
  takeId: string;
  signerId: string;
  signLabel: string;
  dominantHand: 'left' | 'right' | 'ambidextrous';
  lighting: 'bright' | 'normal' | 'low';
  source?: SignerSource;
  fluency?: SignerFluency;
  consentConfirmed: boolean;
  capturedAt: string;
  fpsEstimate: number;
  notes?: string;
}

export interface CaptureTake {
  metadata: CaptureTakeMetadata;
  poseIndices: readonly number[];
  frames: LandmarkFrame[];
}

export interface CaptureSessionExport {
  schemaVersion: '1.0.0';
  exportedAt: string;
  deviceInfo: {
    userAgent: string;
    platform: string;
  };
  takes: CaptureTake[];
}
```

### 3.3 Export-Building Code (`packages/recognition/src/capture.ts` — headless browser not run)
```ts
  buildExportPayload(): CaptureSessionExport {
    return {
      schemaVersion: '1.0.0',
      exportedAt: new Date().toISOString(),
      deviceInfo: {
        userAgent: typeof navigator !== 'undefined' ? navigator.userAgent : 'node',
        platform: typeof navigator !== 'undefined' ? navigator.platform : process.platform,
      },
      takes: this.takes.map((t) => ({
        metadata: { ...t.metadata },
        poseIndices: [...t.poseIndices],
        frames: t.frames.map(sanitizeFrame),
      })),
    };
  }
```

### 3.4 Gating Decision Code (`packages/recognition/src/classifier.ts:37-72`)
```ts
const NON_ACTIONABLE_CLASSES = new Set(['NO-SIGN', 'UNKNOWN']);

export function applyConfidenceGate(
  probs: Float32Array | number[],
  classes: readonly string[] = CLASSES,
  thresholds: Partial<GatingThresholds> = {}
): { top3: Candidate[]; decision: Decision } {
  const cfg = { ...DEFAULT_GATING_THRESHOLDS, ...thresholds };
  const indexed: Candidate[] = [];
  for (let i = 0; i < Math.min(probs.length, classes.length); i++) {
    indexed.push({ sign: classes[i]!, p: probs[i]! });
  }
  indexed.sort((a, b) => b.p - a.p);
  const top3 = indexed.slice(0, 3);

  const first = top3[0];
  const second = top3[1];
  if (!first || NON_ACTIONABLE_CLASSES.has(first.sign)) {
    return { top3, decision: 'retry' };
  }

  const margin = second ? first.p - second.p : first.p;
  if (first.p >= cfg.singleThreshold && margin >= cfg.marginThreshold) {
    return { top3, decision: 'single' };
  }
  if (first.p >= cfg.fallbackThreshold) {
    return { top3, decision: 'top2' };
  }
  return { top3, decision: 'retry' };
}
```

### 3.5 `DEFAULT_GATING_THRESHOLDS` & `DEFAULT_SEGMENTATION_CONFIG`
```ts
export const DEFAULT_GATING_THRESHOLDS: GatingThresholds = {
  singleThreshold: 0.85,
  marginThreshold: 0.20,
  fallbackThreshold: 0.60,
};

export const DEFAULT_SEGMENTATION_CONFIG: SegmentationConfig = {
  startMotionThreshold: 0.035,
  stopMotionThreshold: 0.015,
  minActiveFrames: 3,
  endHoldFrames: 8,
  minSignFrames: 8,
  maxSignFrames: 90,
  preRollFrames: 4,
};
```

### 3.6 Synthetic-Labelling Wording (`artifacts/reports/train_metrics.json` & `prune_benchmark.md`)
- `train_metrics.json:5`: `"is_synthetic_only": true`
- `prune_benchmark.md:9`:
  `> **Note:** Accuracy figures above were measured on synthetic held-out signers for pipeline verification only, not real ISL clinical signers.`

---

## 4. LABEL DIFF TABLE (Canonical 26 vs `vocabulary.json`)
- **On `upstream/main` (`3b77ef9` v1.1.0):** All 26 indices (`0..25`) **MATCH 100%** in exact spelling and order (`PAIN, HELP, CHEST, STOMACH, HEAD, BREATHLESS, FEVER, VOMIT, YES, NO, BLEEDING, DIZZY, BACK, COUGH, WEAKNESS, DOCTOR, WATER, MEDICINE, ALLERGY, DIABETES, BLOOD-PRESSURE, PREGNANT, TODAY, YESTERDAY, NO-SIGN, UNKNOWN`).
- **On `origin/main` (`80610e1` v1.0.0):** Only `0: PAIN` matches at the same index; 14 classes are missing/renamed (`HEADACHE`, `CHEST_PAIN`, `BREATHING_DIFFICULTY`, `DIZZINESS`, `NAUSEA`, `VOMITING`, `STOMACH_PAIN`, `THROAT_PAIN`, `INJURY`, `SWELLING`, `FATIGUE`, `DAYS`, `MILD`, `SEVERE`).

---

## 5. METADATA GAP TABLE (Data Pack §5 vs `upstream/main` `3b77ef9` Export)
| Data Pack §5 Field | `CaptureTakeMetadata` (`contract.ts`) | `exportVardhanTakes()` (`capture.ts`) | Gap |
|---|---|---|---|
| `signer_code` | `signerId` | `signer_code` | OK |
| `source` | `source` (optional) | `source` (default `'team imitation'`) | OK in `3b77ef9`; missing in `80610e1` |
| `handedness` | `dominantHand` | `handedness` (`'left'`\|`'right'`) | OK |
| `fluency` | `fluency` (optional) | `fluency` (default `'none'`) | OK in `3b77ef9`; missing in `80610e1` |
| `device and lighting` | `lighting` + `deviceInfo` | `device_lighting: take.metadata.lighting` | Missing device name in `device_lighting` |
| `sign` | `signLabel` | `sign` | OK |
| `take number` | `takeId` (UUID) | `take` (`1..N` per session) | Resets on page reload |
| `consent` | `consentConfirmed` (enforced) | Not in Vardhan `meta` | Enforced at capture; absent in Format A |

---

## 6. GATING DECISION TABLE (`classifier.ts`)
| p_top1 | margin (p1−p2) | expected | actual |
|---|---|---|---|
| 0.90 | 0.30 | single | `single` |
| 0.90 | 0.10 | top2 | `top2` |
| 0.70 | 0.30 | top2 | `top2` |
| 0.55 | 0.05 | retry | `retry` |
| 0.95 (NO-SIGN) | — | retry | `retry` |
| 0.95 (UNKNOWN) | — | retry | `retry` |

---

## 7. TEST OUTPUT (Verbatim on `HEAD` `5cfee76`)
```text
$ python -m pytest -v ml/tests
ImportError while importing test module 'C:\MY-PROJECTS\hackodisha-6.0\ml\tests\test_ml_pipeline.py'.
ml\tests\test_ml_pipeline.py:7: in <module>
    import onnxruntime as ort
E   ModuleNotFoundError: No module named 'onnxruntime'
ERROR ml/tests/test_ml_pipeline.py

$ npm test (in packages/recognition)
> @signalcare/recognition@0.1.0 test
> vitest run
'vitest' is not recognized as an internal or external command,
operable program or batch file.
```

---

## 8. UNVERIFIED / BLOCKED
- `ml/tests/test_ml_pipeline.py`: **UNVERIFIED** (`onnxruntime` not installed in Python 3.14.6).
- `packages/recognition` Vitest suite & `npm run dev` / `capture.html`: **UNVERIFIED** (`node_modules` not installed; constrained to read-only review).
- `cv2` / `mediapipe`: **MISSING** on Python 3.14.6 (`ModuleNotFoundError`).
- `spike1.html` / `spike2.html`: **PENDING-HUMAN** (hardware FPS / latency spikes not run on this machine).
- ONNX model binary tensor shapes: `export_prune_quantize.py` specifies `input_names=["landmarks"]`, `output_names=["logits"]`, `dynamic_axes` batch; binary `.onnx` files not runtime-probed here due to missing `onnxruntime`.

---

## 9. QUESTIONS FOR PUNEETH
1. Can we merge `upstream/main` (`3b77ef9`) into `vardhan` / `origin/main` now so `v1.1.0` vocabulary and `exportVardhanTakes()` are live everywhere?
2. Can you add a `device` field (or append `navigator.platform`) to `device_lighting` and a starting take offset in `exportVardhanTakes()` so reloads don't overwrite `*_01.json`?
3. Should `signer_wise_split` raise `ValueError` instead of silently falling back to random splits when `signers_csv` is passed and an unmapped signer appears?

COLLECTION READY: YES-AFTER-FIXES(F01,F02,F03)
