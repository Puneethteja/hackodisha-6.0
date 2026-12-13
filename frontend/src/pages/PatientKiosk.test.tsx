import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Candidate, Decision } from "@signalcare/recognition";
import { PatientKiosk } from "./PatientKiosk";

const recognition = vi.hoisted(() => ({
  start: vi.fn(),
  stop: vi.fn(),
  onCandidates: vi.fn(),
}));

vi.mock("@signalcare/recognition", () => ({
  SignalCareRecognizer: class {
    start = recognition.start;
    stop = recognition.stop;
    onCandidates = recognition.onCandidates;
    onQuality() {}
  },
}));
vi.mock("../hooks/useConnectivity", () => ({
  useConnectivity: () => ({ online: true, pending: 0, syncError: "" }),
}));
vi.mock("../hooks/useSessionSocket", () => ({
  useSessionSocket: () => ({ status: "offline" }),
}));
vi.mock("../lib/api", () => ({
  api: {
    getSession: async () => ({ id: "test-session" }),
    listSlots: async () => ({ slots: [] }),
    listInstructions: async () => ({ cards: [] }),
  },
}));
vi.mock("../lib/offlineQueue", () => ({ queuedEvents: async () => [] }));

function renderIntake() {
  return render(
    <MemoryRouter initialEntries={["/patient/intake"]}>
      <Routes><Route path="/patient/:step" element={<PatientKiosk />} /></Routes>
    </MemoryRouter>,
  );
}

function startCamera() {
  fireEvent.click(screen.getByRole("button", { name: "Try experimental sign recognition" }));
}

describe("patient sign recognition", () => {
  const stopTrack = vi.fn();
  const stream = { getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream;
  const getUserMedia = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.setItem("signalcare.patient-session", "test-session");
    vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
    recognition.start.mockResolvedValue(undefined);
    getUserMedia.mockResolvedValue(stream);
    vi.stubGlobal("navigator", Object.assign(Object.create(navigator), {
      mediaDevices: { getUserMedia },
    }));
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it("starts on the first click, hides reserved classes, and releases the camera", async () => {
    renderIntake();
    expect(getUserMedia).not.toHaveBeenCalled();
    startCamera();
    const stop = await screen.findByRole("button", { name: "Stop camera" });
    const video = document.querySelector("video");
    expect(recognition.start).toHaveBeenCalledWith(video);
    expect(video?.srcObject).toBe(stream);

    const emit = recognition.onCandidates.mock.calls[0]?.[0] as (candidates: Candidate[], decision: Decision) => void;
    act(() => emit([{ sign: "PAIN", p: 0.65 }, { sign: "UNKNOWN", p: 0.30 }], "top2"));
    expect(screen.getByRole("button", { name: /65% model confidence/ })).toBeVisible();
    expect(screen.queryByRole("button", { name: /UNKNOWN/ })).not.toBeInTheDocument();

    fireEvent.click(stop);
    expect(stopTrack).toHaveBeenCalledOnce();
    expect(video?.srcObject).toBeNull();
    startCamera();
    await screen.findByRole("button", { name: "Stop camera" });
    expect(getUserMedia).toHaveBeenCalledTimes(2);
  });

  it("allows another attempt after permission is denied", async () => {
    getUserMedia.mockRejectedValueOnce(new Error("Camera permission denied"));
    renderIntake();
    startCamera();
    expect(await screen.findByText("Camera permission denied")).toBeVisible();
    expect(recognition.start).not.toHaveBeenCalled();
    startCamera();
    await screen.findByRole("button", { name: "Stop camera" });
  });

  it("stops a stream granted after leaving intake", async () => {
    let grant!: (media: MediaStream) => void;
    getUserMedia.mockReturnValueOnce(new Promise<MediaStream>((resolve) => { grant = resolve; }));
    const kiosk = renderIntake();
    startCamera();
    await waitFor(() => expect(getUserMedia).toHaveBeenCalledOnce());
    kiosk.unmount();
    await act(() => grant(stream));
    expect(stopTrack).toHaveBeenCalledOnce();
    expect(recognition.start).not.toHaveBeenCalled();
  });
});
