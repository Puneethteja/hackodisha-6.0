import type {
  CandidatesListener,
  GatingThresholds,
  LandmarkFrame,
  QualityHint,
  QualityListener,
  Recognizer,
} from './contract.js';
import { buildFeatureTensor } from './features.js';
import { LandmarkExtractor, type LandmarkExtractorOptions } from './landmarks.js';
import { OnnxSignClassifier } from './classifier.js';
import { SegmentationStateMachine, type SegmentationConfig } from './segmentation.js';

export interface SignalCareRecognizerOptions {
  modelUrl: string;
  wasmPaths?: string;
  landmarkOptions?: LandmarkExtractorOptions;
  segmentation?: Partial<SegmentationConfig>;
  gating?: Partial<GatingThresholds>;
  /** Minimum interval between MediaPipe detections in ms (default 33ms ~ 30Hz cap). */
  minFrameIntervalMs?: number;
}

/**
 * In-browser ISL recognition module implementing the frozen Phase 1 contract
 * for Raghavendra's kiosk UI.
 */
export class SignalCareRecognizer implements Recognizer {
  private readonly extractor: LandmarkExtractor;
  private readonly classifier: OnnxSignClassifier;
  private readonly segmenter: SegmentationStateMachine;
  private readonly minFrameIntervalMs: number;

  private readonly qualityListeners = new Set<QualityListener>();
  private readonly candidateListeners = new Set<CandidatesListener>();

  private videoElement: HTMLVideoElement | null = null;
  private rafId: number | null = null;
  private running = false;
  private lastVideoTime = -1;
  private lastProcessMs = 0;
  private lastQuality: QualityHint | null = null;
  private inferInFlight = false;

  constructor(options: SignalCareRecognizerOptions) {
    this.extractor = new LandmarkExtractor(options.landmarkOptions);
    this.classifier = new OnnxSignClassifier({
      modelUrl: options.modelUrl,
      ...(options.wasmPaths !== undefined ? { wasmPaths: options.wasmPaths } : {}),
      ...(options.gating !== undefined ? { gating: options.gating } : {}),
    });
    this.segmenter = new SegmentationStateMachine(options.segmentation);
    this.minFrameIntervalMs = options.minFrameIntervalMs ?? 33;
  }

  async start(videoElement: HTMLVideoElement): Promise<void> {
    if (this.running) {
      this.stop();
    }
    this.videoElement = videoElement;
    this.segmenter.reset();
    this.lastVideoTime = -1;
    this.lastQuality = null;

    await Promise.all([this.extractor.init(), this.classifier.init()]);

    this.running = true;
    const loop = () => {
      if (!this.running || !this.videoElement) return;
      this.tick();
      this.rafId = requestAnimationFrame(loop);
    };
    this.rafId = requestAnimationFrame(loop);
  }

  stop(): void {
    this.running = false;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    this.videoElement = null;
    this.segmenter.reset();
    this.extractor.close();
    void this.classifier.close();
  }

  onQuality(listener: QualityListener): () => void {
    this.qualityListeners.add(listener);
    return () => {
      this.qualityListeners.delete(listener);
    };
  }

  onCandidates(listener: CandidatesListener): () => void {
    this.candidateListeners.add(listener);
    return () => {
      this.candidateListeners.delete(listener);
    };
  }

  manualStart(): void {
    this.segmenter.manualStart();
  }

  manualDone(): void {
    const segment = this.segmenter.manualDone();
    if (segment && segment.length > 0) {
      void this.classifySegment(segment);
    } else {
      this.emitCandidates([], 'retry');
    }
  }

  private tick(): void {
    const video = this.videoElement;
    if (!video || video.readyState < 2 || video.videoWidth === 0) return;

    const now = performance.now();
    if (now - this.lastProcessMs < this.minFrameIntervalMs) return;
    if (video.currentTime === this.lastVideoTime) return;

    this.lastVideoTime = video.currentTime;
    this.lastProcessMs = now;

    const { frame, quality } = this.extractor.extract(video, now);
    if (quality !== this.lastQuality) {
      this.lastQuality = quality;
      for (const listener of this.qualityListeners) {
        listener(quality);
      }
    }

    const completed = this.segmenter.push(frame);
    if (completed && completed.length > 0) {
      void this.classifySegment(completed);
    }
  }

  private async classifySegment(segment: LandmarkFrame[]): Promise<void> {
    if (this.inferInFlight) return;
    this.inferInFlight = true;
    try {
      const tensor = buildFeatureTensor(segment);
      const result = await this.classifier.classify(tensor);
      this.emitCandidates(result.top3, result.decision);
    } finally {
      this.inferInFlight = false;
    }
  }

  private emitCandidates(
    top3: { sign: string; p: number }[],
    decision: 'single' | 'top2' | 'retry'
  ): void {
    for (const listener of this.candidateListeners) {
      listener(top3, decision);
    }
  }
}
