import { describe, expect, it } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import * as ort from 'onnxruntime-web';

import {
  applyConfidenceGate,
  assessFrameQuality,
  buildFeatureTensor,
  CLASSES,
  FEATURE_DIM,
  LandmarkCaptureTool,
  normalizeFrame,
  SegmentationStateMachine,
  SEQUENCE_LENGTH,
  softmax,
  validateCaptureExport,
  type LandmarkFrame,
} from '../index.js';

function makeFrame(
  tMs: number,
  handOffset = 0,
  luma = 120,
  includeHand = true
): LandmarkFrame {
  const pose = [
    { x: 0.5, y: 0.35, z: 0.0 },
    { x: 0.65, y: 0.5, z: 0.0 },
    { x: 0.35, y: 0.5, z: 0.0 },
    { x: 0.7, y: 0.65, z: 0.0 },
    { x: 0.3, y: 0.65, z: 0.0 },
    { x: 0.65, y: 0.75, z: 0.0 },
    { x: 0.35 + handOffset, y: 0.55 + handOffset, z: 0.0 },
  ];
  const rightHand = includeHand
    ? Array.from({ length: 21 }, (_, i) => ({
        x: 0.35 + handOffset + i * 0.002,
        y: 0.55 + handOffset - i * 0.002,
        z: -0.01,
      }))
    : null;
  return { tMs, pose, leftHand: null, rightHand, luma };
}

describe('Python <-> TypeScript Feature Parity', () => {
  it('matches Python build_feature_tensor within 1e-5', () => {
    const fixturePath = resolve(__dirname, '../../../../shared/feature_parity_fixture.json');
    if (!existsSync(fixturePath)) {
      throw new Error(`Missing parity fixture at ${fixturePath}`);
    }
    const fixture = JSON.parse(readFileSync(fixturePath, 'utf-8')) as {
      frames: LandmarkFrame[];
      expectedShape: number[];
      expectedFlat: number[];
    };

    const actual = buildFeatureTensor(fixture.frames);
    expect(actual.length).toBe(SEQUENCE_LENGTH * FEATURE_DIM);
    expect(actual.length).toBe(fixture.expectedFlat.length);

    let maxDiff = 0;
    for (let i = 0; i < actual.length; i++) {
      const diff = Math.abs(actual[i]! - fixture.expectedFlat[i]!);
      if (diff > maxDiff) maxDiff = diff;
    }
    expect(maxDiff).toBeLessThan(1e-5);
  });

  it('normalizes translation and scale identically', () => {
    const f1 = normalizeFrame(makeFrame(0, 0.05));
    const f2 = normalizeFrame({
      tMs: 0,
      pose: [
        { x: 0.4, y: 0.425, z: 0 },
        { x: 0.475, y: 0.5, z: 0 },
        { x: 0.325, y: 0.5, z: 0 },
        { x: 0.5, y: 0.575, z: 0 },
        { x: 0.3, y: 0.575, z: 0 },
        { x: 0.475, y: 0.625, z: 0 },
        { x: 0.35, y: 0.55, z: 0 },
      ],
      leftHand: null,
      rightHand: Array.from({ length: 21 }, (_, i) => ({
        x: 0.35 + i * 0.001,
        y: 0.55 - i * 0.001,
        z: -0.005,
      })),
    });
    for (let i = 0; i < f1.length; i++) {
      expect(Math.abs(f1[i]! - f2[i]!)).toBeLessThan(1e-5);
    }
  });
});

describe('Quality Assessment & Confidence Gating', () => {
  it('flags too_dark, hands_out_of_frame, and ok accurately', () => {
    expect(assessFrameQuality(makeFrame(0, 0, 20, true))).toBe('too_dark');
    expect(assessFrameQuality(makeFrame(0, 0, 120, false))).toBe('hands_out_of_frame');
    expect(assessFrameQuality(makeFrame(0, 0, 120, true))).toBe('ok');
  });

  it('enforces 0.85 / 0.20 margin / 0.60 confidence gating rules', () => {
    const probsSingle = new Float32Array(CLASSES.length).fill(0.002);
    probsSingle[0] = 0.88;
    probsSingle[1] = 0.05;
    expect(applyConfidenceGate(probsSingle).decision).toBe('single');

    const probsTightMargin = new Float32Array(CLASSES.length).fill(0.001);
    probsTightMargin[0] = 0.86;
    probsTightMargin[1] = 0.70;
    expect(applyConfidenceGate(probsTightMargin).decision).toBe('top2');

    const probsTop2 = new Float32Array(CLASSES.length).fill(0.005);
    probsTop2[0] = 0.68;
    probsTop2[1] = 0.20;
    expect(applyConfidenceGate(probsTop2).decision).toBe('top2');

    const probsRetry = new Float32Array(CLASSES.length).fill(0.02);
    probsRetry[0] = 0.45;
    expect(applyConfidenceGate(probsRetry).decision).toBe('retry');

    const probsNoSign = new Float32Array(CLASSES.length).fill(0.001);
    probsNoSign[CLASSES.indexOf('NO-SIGN')] = 0.96;
    expect(applyConfidenceGate(probsNoSign).decision).toBe('retry');
  });
});

describe('Segmentation State Machine (IDLE -> SIGNING -> COMPLETE)', () => {
  it('segments automatic motion burst and resets to IDLE', () => {
    const sm = new SegmentationStateMachine({
      minActiveFrames: 2,
      endHoldFrames: 4,
      minSignFrames: 5,
    });
    expect(sm.getState()).toBe('IDLE');

    // Still frames stay IDLE
    for (let i = 0; i < 4; i++) {
      expect(sm.push(makeFrame(i * 33, 0))).toBeNull();
      expect(sm.getState()).toBe('IDLE');
    }

    // Active motion enters SIGNING
    for (let i = 0; i < 6; i++) {
      expect(sm.push(makeFrame((4 + i) * 33, i * 0.04))).toBeNull();
    }
    expect(sm.getState()).toBe('SIGNING');

    // Hold still to COMPLETE
    let completed: LandmarkFrame[] | null = null;
    for (let i = 0; i < 5; i++) {
      const res = sm.push(makeFrame((10 + i) * 33, 0.2));
      if (res) completed = res;
    }
    expect(completed).not.toBeNull();
    expect(completed!.length).toBeGreaterThanOrEqual(5);
    expect(sm.getState()).toBe('IDLE');
  });

  it('supports manualStart() and manualDone()', () => {
    const sm = new SegmentationStateMachine();
    sm.manualStart();
    expect(sm.getState()).toBe('SIGNING');
    sm.push(makeFrame(0, 0));
    sm.push(makeFrame(33, 0.05));
    const seg = sm.manualDone();
    expect(seg).not.toBeNull();
    expect(seg!.length).toBe(2);
    expect(sm.getState()).toBe('IDLE');
  });
});

describe('Landmark Capture Tool Export', () => {
  it('enforces consent and exports strictly landmarks-only JSON (plus Vardhan QA format)', () => {
    const tool = new LandmarkCaptureTool();
    expect(() =>
      tool.startTake({
        signerId: 'S01',
        signLabel: 'WEAKNESS',
        consentConfirmed: false,
      })
    ).toThrow(/consent/i);

    const parsed = JSON.parse(tool.exportJSON()) as Record<string, unknown>;
    expect(validateCaptureExport(parsed).valid).toBe(true);
    expect(JSON.stringify(parsed)).not.toMatch(/videoBlob|data:image|base64/i);
    expect(CLASSES).toContain('WEAKNESS');
    expect(CLASSES).toContain('BLOOD-PRESSURE');
    expect(tool.exportVardhanTakes()).toEqual([]);
  });
});

describe('ONNX Runtime Web Inference Parity', () => {
  it('loads and runs baseline FP32, pruned FP32, and pruned INT8 ONNX models', async () => {
    const models = [
      'sign_classifier_fp32.onnx',
      'sign_classifier_pruned_fp32.onnx',
      'sign_classifier_pruned_int8.onnx',
    ];
    for (const file of models) {
      const modelPath = resolve(__dirname, '../../../../artifacts/models', file);
      if (!existsSync(modelPath)) {
        throw new Error(`Missing exported ONNX model at ${modelPath}`);
      }
      const session = await ort.InferenceSession.create(modelPath, {
        executionProviders: ['cpu'],
      });
      const dummy = new Float32Array(SEQUENCE_LENGTH * FEATURE_DIM).fill(0.05);
      const input = new ort.Tensor('float32', dummy, [1, SEQUENCE_LENGTH, FEATURE_DIM]);
      const out = await session.run({ [session.inputNames[0]!]: input });
      const logits = out[session.outputNames[0]!]!.data as Float32Array;
      const probs = softmax(logits);
      expect(probs.length).toBe(CLASSES.length);
      const sum = probs.reduce((a, b) => a + b, 0);
      expect(Math.abs(sum - 1.0)).toBeLessThan(1e-4);
      await session.release();
    }
  });
});
