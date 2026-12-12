import * as ort from 'onnxruntime-web';
import {
  DEFAULT_GATING_THRESHOLDS,
  type Candidate,
  type Decision,
  type GatingThresholds,
} from './contract.js';
import { CLASSES, FEATURE_DIM, SEQUENCE_LENGTH } from './vocab.js';

export function softmax(logits: Float32Array | number[]): Float32Array {
  const n = logits.length;
  const probs = new Float32Array(n);
  if (n === 0) return probs;

  let maxVal = -Infinity;
  for (let i = 0; i < n; i++) {
    const v = logits[i]!;
    if (v > maxVal) maxVal = v;
  }

  let sum = 0;
  for (let i = 0; i < n; i++) {
    const e = Math.exp(logits[i]! - maxVal);
    probs[i] = e;
    sum += e;
  }

  if (sum > 0) {
    const inv = 1 / sum;
    for (let i = 0; i < n; i++) {
      probs[i] = probs[i]! * inv;
    }
  }
  return probs;
}

const NON_ACTIONABLE_CLASSES = new Set(['NO-SIGN', 'UNKNOWN']);

/**
 * Extracts top-3 candidates and computes the confidence gating decision:
 * - 'single' if top1 is a valid sign, p1 >= singleThreshold (0.85), and (p1 - p2) >= marginThreshold (0.20)
 * - 'top2'   if top1 is a valid sign and p1 >= fallbackThreshold (0.60)
 * - 'retry'  otherwise (or when top-1 is NO-SIGN / UNKNOWN)
 */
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

export interface OnnxClassifierOptions {
  modelUrl: string;
  classes?: readonly string[];
  gating?: Partial<GatingThresholds>;
  executionProviders?: ort.InferenceSession.SessionOptions['executionProviders'];
  wasmPaths?: string;
}

export interface ClassificationResult {
  top3: Candidate[];
  decision: Decision;
  inferenceMs: number;
}

export class OnnxSignClassifier {
  private session: ort.InferenceSession | null = null;
  private inputName = 'landmarks';
  private outputName = 'logits';
  private readonly classes: readonly string[];
  private readonly gating: Partial<GatingThresholds>;
  private readonly options: OnnxClassifierOptions;
  public loadTimeMs = 0;

  constructor(options: OnnxClassifierOptions) {
    this.options = options;
    this.classes = options.classes ?? CLASSES;
    this.gating = options.gating ?? {};
  }

  async init(): Promise<void> {
    if (this.session) return;
    if (this.options.wasmPaths) {
      ort.env.wasm.wasmPaths = this.options.wasmPaths;
    }
    if (typeof crossOriginIsolated !== 'undefined' && !crossOriginIsolated) {
      ort.env.wasm.numThreads = 1;
    }

    const t0 = performance.now();
    this.session = await ort.InferenceSession.create(this.options.modelUrl, {
      executionProviders: this.options.executionProviders ?? ['wasm'],
      graphOptimizationLevel: 'all',
    });
    this.loadTimeMs = performance.now() - t0;

    if (this.session.inputNames.length > 0) {
      this.inputName = this.session.inputNames[0]!;
    }
    if (this.session.outputNames.length > 0) {
      this.outputName = this.session.outputNames[0]!;
    }
  }

  async classify(featureTensorData: Float32Array): Promise<ClassificationResult> {
    if (!this.session) {
      throw new Error('OnnxSignClassifier.init() must be called before classify()');
    }
    const expectedLen = SEQUENCE_LENGTH * FEATURE_DIM;
    if (featureTensorData.length !== expectedLen) {
      throw new Error(
        `Expected ${expectedLen} floats (${SEQUENCE_LENGTH}x${FEATURE_DIM}), got ${featureTensorData.length}`
      );
    }

    const t0 = performance.now();
    const inputTensor = new ort.Tensor('float32', featureTensorData, [
      1,
      SEQUENCE_LENGTH,
      FEATURE_DIM,
    ]);
    const outputs = await this.session.run({ [this.inputName]: inputTensor });
    const outTensor = outputs[this.outputName];
    if (!outTensor) {
      throw new Error(`Missing output tensor "${this.outputName}"`);
    }

    const logits = outTensor.data as Float32Array;
    const probs = softmax(logits);
    const { top3, decision } = applyConfidenceGate(probs, this.classes, this.gating);
    const inferenceMs = performance.now() - t0;

    return { top3, decision, inferenceMs };
  }

  async close(): Promise<void> {
    if (this.session) {
      await this.session.release();
      this.session = null;
    }
  }
}
