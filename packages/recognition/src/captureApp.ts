import { LandmarkCaptureTool } from './capture.js';
import type { LandmarkFrame, Point3D, SignerFluency, SignerSource } from './contract.js';
import { CLASSES } from './vocab.js';

const videoEl = document.getElementById('camera') as HTMLVideoElement;
const overlayCanvas = document.getElementById('overlay') as HTMLCanvasElement;
const ctx = overlayCanvas.getContext('2d')!;
const signSelect = document.getElementById('signLabel') as HTMLSelectElement;
const signerInput = document.getElementById('signerId') as HTMLInputElement;
const dominantHandSelect = document.getElementById('dominantHand') as HTMLSelectElement;
const sourceSelect = document.getElementById('source') as HTMLSelectElement;
const fluencySelect = document.getElementById('fluency') as HTMLSelectElement;
const lightingSelect = document.getElementById('lighting') as HTMLSelectElement;
const consentCheckbox = document.getElementById('consent') as HTMLInputElement;
const statusEl = document.getElementById('status') as HTMLElement;
const takeListEl = document.getElementById('takeList') as HTMLElement;

for (const cls of CLASSES) {
  const opt = document.createElement('option');
  opt.value = cls;
  opt.textContent = cls;
  signSelect.appendChild(opt);
}

const tool = new LandmarkCaptureTool();
let stream: MediaStream | null = null;

function drawPoints(points: (Point3D | null)[] | null, color: string): void {
  if (!points) return;
  ctx.fillStyle = color;
  for (const pt of points) {
    if (!pt) continue;
    ctx.beginPath();
    ctx.arc(pt.x * overlayCanvas.width, pt.y * overlayCanvas.height, 4, 0, Math.PI * 2);
    ctx.fill();
  }
}

function renderSkeletonOnly(frame: LandmarkFrame): void {
  ctx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
  drawPoints(frame.pose, '#38bdf8');
  drawPoints(frame.leftHand, '#22c55e');
  drawPoints(frame.rightHand, '#f59e0b');
}

function renderTakes(): void {
  const takes = tool.getTakes();
  takeListEl.innerHTML = '';
  for (const take of takes) {
    const row = document.createElement('div');
    row.className = 'take-row';
    row.textContent = `${take.metadata.signerId} | ${take.metadata.signLabel} | ${take.frames.length} frames (${take.metadata.fpsEstimate} fps) `;
    const delBtn = document.createElement('button');
    delBtn.textContent = 'Discard';
    delBtn.onclick = () => {
      tool.discardTake(take.metadata.takeId);
      renderTakes();
    };
    row.appendChild(delBtn);
    takeListEl.appendChild(row);
  }
}

tool.onFrameCallback = (frame, quality, recording) => {
  renderSkeletonOnly(frame);
  statusEl.textContent = `Quality: ${quality} | Recording: ${recording ? 'YES' : 'NO'} | Recorded takes: ${tool.getTakes().length}`;
};

document.getElementById('btnCamera')!.addEventListener('click', async () => {
  stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
  videoEl.srcObject = stream;
  await videoEl.play();
  overlayCanvas.width = videoEl.videoWidth || 640;
  overlayCanvas.height = videoEl.videoHeight || 480;
  await tool.startPreview(videoEl);
});

document.getElementById('btnRecordStart')!.addEventListener('click', () => {
  tool.startTake({
    signerId: signerInput.value,
    signLabel: signSelect.value,
    dominantHand: dominantHandSelect.value as 'left' | 'right' | 'ambidextrous',
    source: sourceSelect.value as SignerSource,
    fluency: fluencySelect.value as SignerFluency,
    lighting: lightingSelect.value as 'bright' | 'normal' | 'low',
    consentConfirmed: consentCheckbox.checked,
  });
});

document.getElementById('btnRecordStop')!.addEventListener('click', () => {
  tool.stopTake();
  renderTakes();
});

function downloadJson(filename: string, content: string): void {
  const blob = new Blob([content], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

document.getElementById('btnExport')!.addEventListener('click', () => {
  downloadJson(`signalcare-landmarks-${Date.now()}.json`, tool.exportJSON(true));
});

document.getElementById('btnExportVardhan')!.addEventListener('click', () => {
  for (const item of tool.exportVardhanTakes()) {
    downloadJson(item.filename, JSON.stringify(item.payload));
  }
});

window.addEventListener('beforeunload', () => {
  tool.stopPreview();
  stream?.getTracks().forEach((t) => t.stop());
});
