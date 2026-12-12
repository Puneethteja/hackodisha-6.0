import { LandmarkExtractor } from './landmarks.js';

const videoEl = document.getElementById('video') as HTMLVideoElement;
const outputEl = document.getElementById('output') as HTMLPreElement;
const btnStart = document.getElementById('btnStart') as HTMLButtonElement;
const delegateSelect = document.getElementById('delegate') as HTMLSelectElement;

function percentile(sorted: number[], p: number): number {
  if (sorted.length === 0) return 0;
  const idx = Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length));
  return sorted[idx]!;
}

btnStart.addEventListener('click', async () => {
  const delegate = delegateSelect.value as 'GPU' | 'CPU';
  outputEl.textContent = `Initializing MediaPipe Hand + Pose (${delegate})...`;

  const stream = await navigator.mediaDevices.getUserMedia({
    video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 } },
    audio: false,
  });
  videoEl.srcObject = stream;
  await videoEl.play();

  const extractor = new LandmarkExtractor({ delegate });
  const initT0 = performance.now();
  await extractor.init();
  const initMs = performance.now() - initT0;

  const durationMs = 5000;
  const startMs = performance.now();
  const extractLatencies: number[] = [];
  let frameCount = 0;
  let lastTime = -1;

  await new Promise<void>((resolve) => {
    const step = () => {
      const now = performance.now();
      if (now - startMs >= durationMs) {
        resolve();
        return;
      }
      if (videoEl.readyState >= 2 && videoEl.currentTime !== lastTime) {
        lastTime = videoEl.currentTime;
        const { extractMs } = extractor.extract(videoEl, now);
        extractLatencies.push(extractMs);
        frameCount += 1;
      }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });

  extractor.close();
  stream.getTracks().forEach((t) => t.stop());

  const elapsedSec = durationMs / 1000;
  const effectiveFps = frameCount / elapsedSec;
  const sorted = [...extractLatencies].sort((a, b) => a - b);
  const meanMs = sorted.reduce((a, b) => a + b, 0) / Math.max(sorted.length, 1);

  const report = {
    spike: 'PRD 13.4 Spike 1 — Browser MediaPipe Hand + Pose FPS',
    delegate,
    initTimeMs: Number(initMs.toFixed(2)),
    windowSeconds: elapsedSec,
    processedFrames: frameCount,
    effectiveFps: Number(effectiveFps.toFixed(2)),
    targetFps: 15,
    passedTarget: effectiveFps >= 15,
    extractLatencyMs: {
      mean: Number(meanMs.toFixed(2)),
      p50: Number(percentile(sorted, 50).toFixed(2)),
      p95: Number(percentile(sorted, 95).toFixed(2)),
      max: Number((sorted[sorted.length - 1] ?? 0).toFixed(2)),
    },
  };

  outputEl.textContent = JSON.stringify(report, null, 2);
});
