import { getApiBase } from "./api";
import type { CareEvent } from "../types";

export type SocketStatus = "connecting" | "connected" | "reconnecting" | "offline";

export function openSessionSocket(
  sessionId: string,
  onEvent: (event: CareEvent) => void,
  onStatus: (status: SocketStatus) => void,
): () => void {
  let socket: WebSocket | null = null;
  let stopped = false;
  let attempts = 0;
  let timer: number | undefined;
  const base = getApiBase().replace(/^http/, "ws");

  const connect = () => {
    if (stopped) return;
    if (!navigator.onLine) {
      onStatus("offline");
      timer = window.setTimeout(connect, 2000);
      return;
    }
    onStatus(attempts === 0 ? "connecting" : "reconnecting");
    socket = new WebSocket(`${base}/ws/sessions/${encodeURIComponent(sessionId)}`);
    socket.onopen = () => {
      attempts = 0;
      onStatus("connected");
    };
    socket.onmessage = (message) => {
      try {
        const event = JSON.parse(String(message.data)) as CareEvent;
        if (event.sessionId === sessionId && Number.isInteger(event.seq) && event.type) onEvent(event);
      } catch {
        onStatus("reconnecting");
      }
    };
    socket.onerror = () => socket?.close();
    socket.onclose = () => {
      if (stopped) return;
      attempts += 1;
      const delay = Math.min(1000 * 2 ** Math.min(attempts, 5), 30000);
      timer = window.setTimeout(connect, delay);
      onStatus("reconnecting");
    };
  };

  connect();
  return () => {
    stopped = true;
    if (timer !== undefined) window.clearTimeout(timer);
    socket?.close();
  };
}
