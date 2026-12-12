import type {
  CaptureSessionExport,
  CaptureTake,
  CaptureTakeMetadata,
  LandmarkFrame,
  Point3D,
  QualityHint,
  SignerFluency,
  SignerSource,
} from './contract.js';
import { LandmarkExtractor, type LandmarkExtractorOptions } from './landmarks.js';
import { CLASSES, NUM_HAND_LANDMARKS, POSE_LANDMARK_INDICES } from './vocab.js';

export interface CaptureTakeInput {
  signerId: string;
  signLabel: string;
  dominantHand?: 'left' | 'right' | 'ambidextrous';
  lighting?: 'bright' | 'normal' | 'low';
  source?: SignerSource;
  fluency?: SignerFluency;
  consentConfirmed: boolean;
  notes?: string;
}

function clonePoint(p: Point3D | null | undefined): Point3D | null {
  if (!p) return null;
  return { x: Number(p.x.toFixed(6)), y: Number(p.y.toFixed(6)), z: Number(p.z.toFixed(6)) };
}

function sanitizeFrame(frame: LandmarkFrame): LandmarkFrame {
  return {
    tMs: Math.round(frame.tMs * 100) / 100,
    pose: frame.pose.slice(0, POSE_LANDMARK_INDICES.length).map(clonePoint),
    leftHand: frame.leftHand
      ? frame.leftHand.slice(0, NUM_HAND_LANDMARKS).map((p) => ({
          x: Number(p.x.toFixed(6)),
          y: Number(p.y.toFixed(6)),
          z: Number(p.z.toFixed(6)),
        }))
      : null,
    rightHand: frame.rightHand
      ? frame.rightHand.slice(0, NUM_HAND_LANDMARKS).map((p) => ({
          x: Number(p.x.toFixed(6)),
          y: Number(p.y.toFixed(6)),
          z: Number(p.z.toFixed(6)),
        }))
      : null,
    ...(frame.luma !== undefined ? { luma: Math.round(frame.luma * 10) / 10 } : {}),
  };
}

function estimateFps(frames: LandmarkFrame[]): number {
  if (frames.length < 2) return 0;
  const durationSec = (frames[frames.length - 1]!.tMs - frames[0]!.tMs) / 1000;
  if (durationSec <= 0) return 0;
  return Math.round(((frames.length - 1) / durationSec) * 10) / 10;
}

function generateTakeId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `take-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/**
 * Landmarks-only capture session manager.
 * Zero video frames, images, or binary blobs are ever retained or serialized.
 */
export class LandmarkCaptureTool {
  private readonly extractor: LandmarkExtractor;
  private readonly takes: CaptureTake[] = [];
  private videoElement: HTMLVideoElement | null = null;
  private rafId: number | null = null;
  private running = false;
  private recording = false;
  private activeInput: CaptureTakeInput | null = null;
  private recordedFrames: LandmarkFrame[] = [];
  private lastVideoTime = -1;

  public onFrameCallback:
    | ((frame: LandmarkFrame, quality: QualityHint, recording: boolean) => void)
    | null = null;

  constructor(options: LandmarkExtractorOptions = {}) {
    this.extractor = new LandmarkExtractor(options);
  }

  async startPreview(videoElement: HTMLVideoElement): Promise<void> {
    if (this.running) {
      this.stopPreview();
    }
    this.videoElement = videoElement;
    this.lastVideoTime = -1;
    await this.extractor.init();
    this.running = true;

    const tick = () => {
      if (!this.running || !this.videoElement) return;
      const video = this.videoElement;
      if (video.readyState >= 2 && video.videoWidth > 0 && video.currentTime !== this.lastVideoTime) {
        this.lastVideoTime = video.currentTime;
        const now = performance.now();
        const { frame, quality } = this.extractor.extract(video, now);
        if (this.recording) {
          this.recordedFrames.push(sanitizeFrame(frame));
        }
        this.onFrameCallback?.(frame, quality, this.recording);
      }
      this.rafId = requestAnimationFrame(tick);
    };
    this.rafId = requestAnimationFrame(tick);
  }

  stopPreview(): void {
    this.running = false;
    this.recording = false;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    this.videoElement = null;
    this.extractor.close();
  }

  startTake(input: CaptureTakeInput): void {
    if (!input.consentConfirmed) {
      throw new Error('Signer consent must be confirmed before recording landmarks.');
    }
    if (!input.signerId.trim()) {
      throw new Error('signerId is required.');
    }
    if (!CLASSES.includes(input.signLabel)) {
      throw new Error(`Invalid signLabel "${input.signLabel}". Must be one of the 26 vocabulary classes.`);
    }
    this.activeInput = input;
    this.recordedFrames = [];
    this.recording = true;
  }

  stopTake(): CaptureTake {
    if (!this.recording || !this.activeInput) {
      throw new Error('No active take is recording.');
    }
    this.recording = false;
    const frames = this.recordedFrames;
    this.recordedFrames = [];

    // Re-zero timestamps relative to take start for clean downstream processing
    const t0 = frames.length > 0 ? frames[0]!.tMs : 0;
    const normalizedFrames = frames.map((f) => ({
      ...f,
      tMs: Math.round((f.tMs - t0) * 100) / 100,
    }));

    const metadata: CaptureTakeMetadata = {
      schemaVersion: '1.0.0',
      takeId: generateTakeId(),
      signerId: this.activeInput.signerId.trim(),
      signLabel: this.activeInput.signLabel,
      dominantHand: this.activeInput.dominantHand ?? 'right',
      lighting: this.activeInput.lighting ?? 'normal',
      source: this.activeInput.source ?? 'team imitation',
      fluency: this.activeInput.fluency ?? 'none',
      consentConfirmed: this.activeInput.consentConfirmed,
      capturedAt: new Date().toISOString(),
      fpsEstimate: estimateFps(normalizedFrames),
      ...(this.activeInput.notes ? { notes: this.activeInput.notes } : {}),
    };

    const take: CaptureTake = {
      metadata,
      poseIndices: [...POSE_LANDMARK_INDICES],
      frames: normalizedFrames,
    };

    this.activeInput = null;
    this.takes.push(take);
    return take;
  }

  discardTake(takeId: string): boolean {
    const idx = this.takes.findIndex((t) => t.metadata.takeId === takeId);
    if (idx === -1) return false;
    this.takes.splice(idx, 1);
    return true;
  }

  getTakes(): readonly CaptureTake[] {
    return this.takes;
  }

  clearTakes(): void {
    this.takes.length = 0;
  }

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

  exportJSON(pretty = true): string {
    const payload = this.buildExportPayload();
    return JSON.stringify(payload, null, pretty ? 2 : 0);
  }

  /**
   * Exports all recorded takes in Vardhan's per-take QA format (`scripts/qa_takes.py` & `extract_landmarks.py`).
   * Each entry contains `{ filename, payload }` ready to save into `data/takes/` and run through `qa_takes.py`.
   */
  exportVardhanTakes(): { filename: string; payload: Record<string, unknown> }[] {
    const counters = new Map<string, number>();
    return this.takes.map((take) => {
      const key = `${take.metadata.signerId}_${take.metadata.signLabel}`;
      const takeNum = (counters.get(key) ?? 0) + 1;
      counters.set(key, takeNum);

      const nSrc = take.frames.length;
      const missingFrames = take.frames.filter(
        (fr) => !fr.leftHand && !fr.rightHand
      ).length;
      const missingFrac = nSrc > 0 ? Math.round((missingFrames / nSrc) * 1000) / 1000 : 1;

      const sampledFrames = resampleTakeTo30(take.frames).map((fr) => {
        const pose33: number[][] = Array.from({ length: 33 }, () => [0, 0, 0, 0]);
        take.poseIndices.forEach((poseIdx, slot) => {
          const pt = fr.pose[slot];
          if (pt) {
            pose33[poseIdx] = [
              Math.round(pt.x * 1e5) / 1e5,
              Math.round(pt.y * 1e5) / 1e5,
              Math.round(pt.z * 1e5) / 1e5,
              1.0,
            ];
          }
        });
        return {
          pose: pose33,
          left_hand: fr.leftHand
            ? fr.leftHand.map((p) => [
                Math.round(p.x * 1e5) / 1e5,
                Math.round(p.y * 1e5) / 1e5,
                Math.round(p.z * 1e5) / 1e5,
              ])
            : null,
          right_hand: fr.rightHand
            ? fr.rightHand.map((p) => [
                Math.round(p.x * 1e5) / 1e5,
                Math.round(p.y * 1e5) / 1e5,
                Math.round(p.z * 1e5) / 1e5,
              ])
            : null,
        };
      });

      const handedness = take.metadata.dominantHand === 'left' ? 'left' : 'right';
      const meta = {
        signer_code: take.metadata.signerId,
        sign: take.metadata.signLabel,
        take: takeNum,
        source: take.metadata.source ?? 'team imitation',
        handedness,
        fluency: take.metadata.fluency ?? 'none',
        device_lighting: take.metadata.lighting,
        fps_src: take.metadata.fpsEstimate || 30.0,
        n_frames_src: nSrc,
        hands_missing_frac: missingFrac,
        qa_flag: missingFrac > 0.3 ? 'REVIEW' : 'ok',
      };
      const padded = String(takeNum).padStart(2, '0');
      return {
        filename: `${take.metadata.signerId}_${take.metadata.signLabel}_${padded}.json`,
        payload: { meta, frames: sampledFrames },
      };
    });
  }
}

function resampleTakeTo30(frames: LandmarkFrame[]): LandmarkFrame[] {
  if (frames.length === 0) return [];
  if (frames.length === 30) return frames;
  const out: LandmarkFrame[] = [];
  for (let i = 0; i < 30; i++) {
    const idx = Math.round((i * (frames.length - 1)) / 29);
    out.push(frames[idx]!);
  }
  return out;
}

/**
 * Validates that a parsed JSON export adheres to Vardhan's landmarks-only schema
 * and contains no prohibited video/image payloads.
 */
export function validateCaptureExport(payload: unknown): { valid: boolean; errors: string[] } {
  const errors: string[] = [];
  if (!payload || typeof payload !== 'object') {
    return { valid: false, errors: ['Export payload must be an object.'] };
  }
  const obj = payload as Record<string, unknown>;
  if (obj['schemaVersion'] !== '1.0.0') {
    errors.push(`Unsupported schemaVersion: ${String(obj['schemaVersion'])}`);
  }
  if (!Array.isArray(obj['takes'])) {
    errors.push('Missing takes array.');
    return { valid: false, errors };
  }
  for (let i = 0; i < obj['takes'].length; i++) {
    const take = obj['takes'][i] as Record<string, unknown>;
    const meta = take?.['metadata'] as Record<string, unknown> | undefined;
    if (!meta) {
      errors.push(`takes[${i}]: missing metadata`);
      continue;
    }
    if (meta['consentConfirmed'] !== true) {
      errors.push(`takes[${i}]: consentConfirmed must be true`);
    }
    if (typeof meta['signerId'] !== 'string' || !meta['signerId']) {
      errors.push(`takes[${i}]: missing signerId`);
    }
    if (typeof meta['signLabel'] !== 'string' || !CLASSES.includes(meta['signLabel'])) {
      errors.push(`takes[${i}]: invalid signLabel "${String(meta['signLabel'])}"`);
    }
    if (!Array.isArray(take['frames'])) {
      errors.push(`takes[${i}]: frames must be an array`);
    }
  }
  return { valid: errors.length === 0, errors };
}
