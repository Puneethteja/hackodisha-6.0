import type { LandmarkFrame, SegmentationState } from './contract.js';
import { normalizeFrame } from './features.js';
import { NUM_POSE_LANDMARKS, STATIC_DIM } from './vocab.js';

export interface SegmentationConfig {
  /** Normalized per-frame hand/wrist motion energy above which signing starts. */
  startMotionThreshold: number;
  /** Normalized per-frame hand/wrist motion energy below which signing is considered still. */
  stopMotionThreshold: number;
  /** Consecutive active frames required to enter SIGNING from IDLE. */
  minActiveFrames: number;
  /** Consecutive still/missing-hand frames required to complete a sign. */
  endHoldFrames: number;
  /** Minimum frames in buffer before a completed segment is emitted for classification. */
  minSignFrames: number;
  /** Maximum buffered frames per sign segment before auto-completing. */
  maxSignFrames: number;
  /** Pre-roll frames kept in IDLE so sign onset is not clipped. */
  preRollFrames: number;
}

export const DEFAULT_SEGMENTATION_CONFIG: SegmentationConfig = {
  startMotionThreshold: 0.035,
  stopMotionThreshold: 0.015,
  minActiveFrames: 3,
  endHoldFrames: 8,
  minSignFrames: 8,
  maxSignFrames: 90,
  preRollFrames: 4,
};

function computeHandEnergy(prevNorm: Float32Array | null, currNorm: Float32Array): number {
  if (!prevNorm) return 0;
  const handStart = NUM_POSE_LANDMARKS * 3;
  let sumSq = 0;
  let count = 0;

  // Include wrists (pose slots 5 and 6 -> indices 15..20) and both hands (indices 21..146)
  const wristStart = 5 * 3;
  for (let i = wristStart; i < STATIC_DIM; i++) {
    const c = currNorm[i]!;
    const p = prevNorm[i]!;
    if (c !== 0 || p !== 0) {
      const diff = c - p;
      sumSq += diff * diff;
      count += 1;
    }
  }
  // Bias slightly toward hands region if hands are present
  void handStart;
  return count > 0 ? Math.sqrt(sumSq / count) : 0;
}

function hasAnyHand(frame: LandmarkFrame): boolean {
  return (
    (frame.leftHand !== null && frame.leftHand.length > 0) ||
    (frame.rightHand !== null && frame.rightHand.length > 0)
  );
}

/**
 * Deterministic sign segmentation state machine: IDLE -> SIGNING -> COMPLETE.
 * Supports both automatic motion-based boundaries and explicit manualStart()/manualDone() overrides.
 */
export class SegmentationStateMachine {
  private state: SegmentationState = 'IDLE';
  private readonly cfg: SegmentationConfig;
  private prevNorm: Float32Array | null = null;
  private preRoll: LandmarkFrame[] = [];
  private segmentBuffer: LandmarkFrame[] = [];
  private activeStreak = 0;
  private idleStreak = 0;
  private manualMode = false;

  constructor(config: Partial<SegmentationConfig> = {}) {
    this.cfg = { ...DEFAULT_SEGMENTATION_CONFIG, ...config };
  }

  getState(): SegmentationState {
    return this.state;
  }

  isManualMode(): boolean {
    return this.manualMode;
  }

  reset(): void {
    this.state = 'IDLE';
    this.prevNorm = null;
    this.preRoll = [];
    this.segmentBuffer = [];
    this.activeStreak = 0;
    this.idleStreak = 0;
    this.manualMode = false;
  }

  manualStart(): void {
    this.manualMode = true;
    this.state = 'SIGNING';
    this.segmentBuffer = [...this.preRoll];
    this.preRoll = [];
    this.activeStreak = 0;
    this.idleStreak = 0;
  }

  /**
   * Ends manual recording and returns the captured frames if non-empty, transitioning through COMPLETE -> IDLE.
   */
  manualDone(): LandmarkFrame[] | null {
    if (this.state !== 'SIGNING') {
      this.manualMode = false;
      this.state = 'IDLE';
      this.segmentBuffer = [];
      return null;
    }
    this.state = 'COMPLETE';
    const captured = this.segmentBuffer.length > 0 ? [...this.segmentBuffer] : null;
    this.manualMode = false;
    this.segmentBuffer = [];
    this.idleStreak = 0;
    this.activeStreak = 0;
    this.state = 'IDLE';
    return captured;
  }

  /**
   * Feeds one LandmarkFrame. Returns a completed segment when transitioning through COMPLETE, or null otherwise.
   */
  push(frame: LandmarkFrame): LandmarkFrame[] | null {
    const currNorm = normalizeFrame(frame);
    const energy = computeHandEnergy(this.prevNorm, currNorm);
    this.prevNorm = currNorm;
    const handsPresent = hasAnyHand(frame);

    if (this.manualMode && this.state === 'SIGNING') {
      this.segmentBuffer.push(frame);
      if (this.segmentBuffer.length >= this.cfg.maxSignFrames) {
        return this.manualDone();
      }
      return null;
    }

    if (this.state === 'IDLE') {
      this.preRoll.push(frame);
      if (this.preRoll.length > this.cfg.preRollFrames) {
        this.preRoll.shift();
      }

      if (handsPresent && energy >= this.cfg.startMotionThreshold) {
        this.activeStreak += 1;
        if (this.activeStreak >= this.cfg.minActiveFrames) {
          this.state = 'SIGNING';
          this.segmentBuffer = [...this.preRoll];
          this.preRoll = [];
          this.activeStreak = 0;
          this.idleStreak = 0;
        }
      } else {
        this.activeStreak = 0;
      }
      return null;
    }

    if (this.state === 'SIGNING') {
      this.segmentBuffer.push(frame);

      if (!handsPresent || energy <= this.cfg.stopMotionThreshold) {
        this.idleStreak += 1;
      } else {
        this.idleStreak = 0;
      }

      const reachedEnd =
        this.idleStreak >= this.cfg.endHoldFrames ||
        this.segmentBuffer.length >= this.cfg.maxSignFrames;

      if (reachedEnd) {
        this.state = 'COMPLETE';
        const trimEnd = Math.max(
          this.cfg.minSignFrames,
          this.segmentBuffer.length - Math.floor(this.idleStreak / 2)
        );
        const valid = this.segmentBuffer.length >= this.cfg.minSignFrames;
        const completed = valid ? this.segmentBuffer.slice(0, trimEnd) : null;

        this.segmentBuffer = [];
        this.idleStreak = 0;
        this.activeStreak = 0;
        this.state = 'IDLE';
        return completed;
      }
    }

    return null;
  }
}
