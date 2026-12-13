import { api, ApiError, getApiBase, getAuthToken } from "./api";
import type { CareEvent } from "../types";

export type SocketStatus = "connecting" | "connected" | "reconnecting" | "offline";
const MAX_RETRIES = 8;

export function openSessionSocket(
  sessionId: string,
  onEvent: (event: CareEvent) => void,
  onStatus: (status: SocketStatus) => void,
): () => void {
  let socket: WebSocket | null = null;
  let stopped = false;
  let connecting = false;
  let attempts = 0;
  let timer: number | undefined;
  let stableTimer: number | undefined;

  const scheduleReconnect = () => {
    if (stopped || attempts >= MAX_RETRIES) {
      onStatus("offline");
      return;
    }
    attempts += 1;
    const delay = Math.min(1000 * 2 ** Math.min(attempts - 1, 5), 30000);
    onStatus("reconnecting");
    timer = window.setTimeout(() => void connect(), delay);
  };

  const connect = async () => {
    if (stopped) return;
    if (connecting || (socket && socket.readyState <= WebSocket.OPEN)) return;
    if (!navigator.onLine) {
      onStatus("offline");
      return;
    }
    connecting = true;
    onStatus(attempts === 0 ? "connecting" : "reconnecting");
    try {
      const base = getApiBase().replace(/^http/, "ws");
      const socketUrl = new URL(`${base}/ws/sessions/${encodeURIComponent(sessionId)}`);
      const token = getAuthToken();
      if (token) {
        const { ticket } = await api.createWebSocketTicket(sessionId);
        if (stopped) return;
        socketUrl.searchParams.set("ticket", ticket);
      } else if (import.meta.env.DEV) {
        socketUrl.searchParams.set("role", "staff");
      } else {
        onStatus("offline");
        return;
      }

      socket = new WebSocket(socketUrl.toString());
      const activeSocket = socket;
      activeSocket.onopen = () => {
        if (stableTimer !== undefined) window.clearTimeout(stableTimer);
        stableTimer = window.setTimeout(() => {
          if (socket === activeSocket) attempts = 0;
        }, 30000);
        onStatus("connected");
      };
      activeSocket.onmessage = (message) => {
        try {
          const event = JSON.parse(String(message.data)) as CareEvent;
          if (event.sessionId === sessionId && Number.isInteger(event.seq) && event.type) onEvent(event);
        } catch {
          onStatus("reconnecting");
        }
      };
      activeSocket.onerror = () => activeSocket.close();
      activeSocket.onclose = () => {
        if (stableTimer !== undefined) window.clearTimeout(stableTimer);
        if (socket === activeSocket) socket = null;
        scheduleReconnect();
      };
    } catch (error) {
      if (stopped) return;
      if (error instanceof ApiError && (error.status > 0 || error.code === "API_CONFIGURATION_MISSING")) {
        onStatus("offline");
      } else {
        scheduleReconnect();
      }
    } finally {
      connecting = false;
    }
  };

  const onOnline = () => {
    if (stopped) return;
    attempts = 0;
    if (timer !== undefined) window.clearTimeout(timer);
    void connect();
  };
  window.addEventListener("online", onOnline);
  void connect();
  return () => {
    stopped = true;
    window.removeEventListener("online", onOnline);
    if (timer !== undefined) window.clearTimeout(timer);
    if (stableTimer !== undefined) window.clearTimeout(stableTimer);
    socket?.close();
  };
}
