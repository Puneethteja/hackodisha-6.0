import { OnnxSignClassifier } from './classifier.js';
import { FEATURE_DIM, SEQUENCE_LENGTH } from './vocab.js';

const outputEl = document.getElementById('output') as HTMLPreElement;
const btnRun = document.getElementById('btnRun') as HTMLButtonElement;
const urlsInput = document.getElementById('modelUrls') as HTMLTextAreaElement;

function percentile(sorted: number[], p: number): number {
  if (sorted.length === 0) return 0;
  const idx = Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length));
  return sorted[idx]!;
}

async function benchmarkModel(url: string, iterations = 100): Promise<Record<string, unknown>> {
  const classifier = new OnnxSignClassifier({ modelUrl: url });
  await classifier.init();

  const dummy = new Float32Array(SEQUENCE_LENGTH * FEATURE_DIM);
  for (let i = 0; i < dummy.length; i++) {
    dummy[i] = Math.sin(i * 0.01) * 0.1;
  }

  // Warmup
  for (let i = 0; i < 5; i++) {
    await classifier.classify(dummy);
  }

  const latencies: number[] = [];
  for (let i = 0; i < iterations; i++) {
    const res = await classifier.classify(dummy);
    latencies.push(res.inferenceMs);
  }
  await classifier.close();

  const sorted = [...latencies].sort((a, b) => a - b);
  const mean = sorted.reduce((a, b) => a + b, 0) / sorted.length;

  return {
    modelUrl: url,
    loadTimeMs: Number(classifier.loadTimeMs.toFixed(2)),
    iterations,
    meanInferenceMs: Number(mean.toFixed(3)),
    p50InferenceMs: Number(percentile(sorted, 50).toFixed(3)),
    p95InferenceMs: Number(percentile(sorted, 95).toFixed(3)),
    maxInferenceMs: Number((sorted[sorted.length - 1] ?? 0).toFixed(3)),
  };
}

btnRun.addEventListener('click', async () => {
  const urls = urlsInput.value
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean);

  outputEl.textContent = 'Running onnxruntime-web Spike 2 benchmark...';
  const results: Record<string, unknown>[] = [];
  for (const url of urls) {
    try {
      results.push(await benchmarkModel(url, 100));
    } catch (err) {
      results.push({ modelUrl: url, error: String(err) });
    }
  }
  outputEl.textContent = JSON.stringify(
    {
      spike: 'PRD 13.4 Spike 2 — onnxruntime-web Model Load & Inference Latency',
      userAgent: navigator.userAgent,
      results,
    },
    null,
    2
  );
});
