import type { LandmarkFrame, Point3D } from './contract.js';
import {
  FEATURE_DIM,
  NUM_HAND_LANDMARKS,
  NUM_POSE_LANDMARKS,
  NUM_TOTAL_LANDMARKS,
  SEQUENCE_LENGTH,
  STATIC_DIM,
} from './vocab.js';

const EPS = 1e-4;
const FALLBACK_SCALE = 0.25;
const LEFT_SHOULDER_SLOT = 1;  // corresponds to MediaPipe Pose index 11
const RIGHT_SHOULDER_SLOT = 2; // corresponds to MediaPipe Pose index 12

function isValidPoint(p: Point3D | null | undefined): p is Point3D {
  return (
    p !== null &&
    p !== undefined &&
    Number.isFinite(p.x) &&
    Number.isFinite(p.y) &&
    Number.isFinite(p.z)
  );
}

/**
 * Computes shoulder-center origin and shoulder-width scale for a single frame.
 * Matches ml/features.py `compute_shoulder_frame` identically.
 */
export function computeShoulderFrame(pose: (Point3D | null)[]): {
  cx: number;
  cy: number;
  cz: number;
  scale: number;
} {
  const ls = pose[LEFT_SHOULDER_SLOT];
  const rs = pose[RIGHT_SHOULDER_SLOT];

  if (isValidPoint(ls) && isValidPoint(rs)) {
    const cx = 0.5 * (ls.x + rs.x);
    const cy = 0.5 * (ls.y + rs.y);
    const cz = 0.5 * (ls.z + rs.z);
    const dx = ls.x - rs.x;
    const dy = ls.y - rs.y;
    const scale = Math.max(Math.hypot(dx, dy), EPS);
    return { cx, cy, cz, scale };
  }

  let sx = 0;
  let sy = 0;
  let sz = 0;
  let count = 0;
  for (let i = 0; i < NUM_POSE_LANDMARKS; i++) {
    const p = pose[i];
    if (isValidPoint(p)) {
      sx += p.x;
      sy += p.y;
      sz += p.z;
      count += 1;
    }
  }
  if (count > 0) {
    return {
      cx: sx / count,
      cy: sy / count,
      cz: sz / count,
      scale: FALLBACK_SCALE,
    };
  }

  return { cx: 0.5, cy: 0.5, cz: 0.0, scale: FALLBACK_SCALE };
}

/**
 * Normalizes a single LandmarkFrame into a 147-dim Float32Array:
 * [pose(7 * 3), leftHand(21 * 3), rightHand(21 * 3)] normalized by shoulder center & width.
 * Absent landmarks stay 0.
 */
export function normalizeFrame(frame: LandmarkFrame): Float32Array {
  const out = new Float32Array(STATIC_DIM);
  const { cx, cy, cz, scale } = computeShoulderFrame(frame.pose);
  const invScale = 1.0 / scale;

  for (let i = 0; i < NUM_POSE_LANDMARKS; i++) {
    const p = frame.pose[i];
    if (isValidPoint(p)) {
      const base = i * 3;
      out[base] = (p.x - cx) * invScale;
      out[base + 1] = (p.y - cy) * invScale;
      out[base + 2] = (p.z - cz) * invScale;
    }
  }

  const leftOffset = NUM_POSE_LANDMARKS * 3;
  if (frame.leftHand) {
    const limit = Math.min(frame.leftHand.length, NUM_HAND_LANDMARKS);
    for (let i = 0; i < limit; i++) {
      const p = frame.leftHand[i];
      if (isValidPoint(p)) {
        const base = leftOffset + i * 3;
        out[base] = (p.x - cx) * invScale;
        out[base + 1] = (p.y - cy) * invScale;
        out[base + 2] = (p.z - cz) * invScale;
      }
    }
  }

  const rightOffset = (NUM_POSE_LANDMARKS + NUM_HAND_LANDMARKS) * 3;
  if (frame.rightHand) {
    const limit = Math.min(frame.rightHand.length, NUM_HAND_LANDMARKS);
    for (let i = 0; i < limit; i++) {
      const p = frame.rightHand[i];
      if (isValidPoint(p)) {
        const base = rightOffset + i * 3;
        out[base] = (p.x - cx) * invScale;
        out[base + 1] = (p.y - cy) * invScale;
        out[base + 2] = (p.z - cz) * invScale;
      }
    }
  }

  return out;
}

/**
 * Resamples variable-length normalized static frames to `targetLength` (30) via linear interpolation.
 */
export function resampleStaticSequence(
  frames: Float32Array[],
  targetLength: number = SEQUENCE_LENGTH
): Float32Array {
  const out = new Float32Array(targetLength * STATIC_DIM);
  const n = frames.length;
  if (n === 0) {
    return out;
  }
  if (n === 1) {
    const first = frames[0]!;
    for (let t = 0; t < targetLength; t++) {
      out.set(first, t * STATIC_DIM);
    }
    return out;
  }

  const denom = targetLength - 1;
  for (let t = 0; t < targetLength; t++) {
    const pos = denom > 0 ? (t * (n - 1)) / denom : 0;
    const lo = Math.floor(pos);
    const hi = Math.min(lo + 1, n - 1);
    const alpha = pos - lo;
    const fLo = frames[lo]!;
    const fHi = frames[hi]!;
    const outOffset = t * STATIC_DIM;

    if (alpha === 0 || lo === hi) {
      out.set(fLo, outOffset);
    } else {
      const oneMinus = 1.0 - alpha;
      for (let d = 0; d < STATIC_DIM; d++) {
        out[outOffset + d] = oneMinus * fLo[d]! + alpha * fHi[d]!;
      }
    }
  }
  return out;
}

/**
 * Builds the model input tensor data of shape [1, 30, 294] (flattened row-major Float32Array):
 * each frame is [normalized_positions(147), temporal_velocity(147)].
 * Velocity at frame 0 is 0; at frame t > 0 it is pos[t] - pos[t - 1].
 */
export function buildFeatureTensor(
  frames: LandmarkFrame[],
  targetLength: number = SEQUENCE_LENGTH
): Float32Array {
  if (STATIC_DIM !== NUM_TOTAL_LANDMARKS * 3 || FEATURE_DIM !== STATIC_DIM * 2) {
    throw new Error(`Invalid feature dimensions: STATIC_DIM=${STATIC_DIM}, FEATURE_DIM=${FEATURE_DIM}`);
  }

  const normalizedFrames = frames.map((f) => normalizeFrame(f));
  const resampled = resampleStaticSequence(normalizedFrames, targetLength);
  const tensor = new Float32Array(targetLength * FEATURE_DIM);

  for (let t = 0; t < targetLength; t++) {
    const posSrcOffset = t * STATIC_DIM;
    const dstOffset = t * FEATURE_DIM;

    for (let d = 0; d < STATIC_DIM; d++) {
      const curr = resampled[posSrcOffset + d]!;
      tensor[dstOffset + d] = curr;
      if (t > 0) {
        const prev = resampled[(t - 1) * STATIC_DIM + d]!;
        tensor[dstOffset + STATIC_DIM + d] = curr - prev;
      }
    }
  }

  return tensor;
}
