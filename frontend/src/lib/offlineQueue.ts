import { ApiError, api } from "./api";
import type { CareEvent, UserRole } from "../types";

interface QueueItem extends CareEvent {
  clientEventId: string;
}

const DB_NAME = "signalcare-offline";
const DB_VERSION = 1;
const STORE_NAME = "events";

function openQueue(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "clientEventId" });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(new Error("Offline event storage is unavailable on this device."));
  });
}

async function readAll(): Promise<QueueItem[]> {
  const db = await openQueue();
  return new Promise((resolve, reject) => {
    const request = db.transaction(STORE_NAME, "readonly").objectStore(STORE_NAME).getAll();
    request.onsuccess = () => {
      db.close();
      resolve(request.result as QueueItem[]);
    };
    request.onerror = () => {
      db.close();
      reject(new Error("Could not read the offline event queue."));
    };
  });
}

async function put(item: QueueItem): Promise<void> {
  const db = await openQueue();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, "readwrite");
    transaction.objectStore(STORE_NAME).put(item);
    transaction.oncomplete = () => {
      db.close();
      resolve();
    };
    transaction.onerror = () => {
      db.close();
      reject(new Error("Could not save this update for synchronization."));
    };
  });
}

async function remove(clientEventId: string): Promise<void> {
  const db = await openQueue();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, "readwrite");
    transaction.objectStore(STORE_NAME).delete(clientEventId);
    transaction.oncomplete = () => {
      db.close();
      resolve();
    };
    transaction.onerror = () => {
      db.close();
      reject(new Error("Could not clear a synchronized update."));
    };
  });
}

export async function queuedCount(): Promise<number> {
  return (await readAll()).length;
}

export async function queuedEvents(sessionId: string): Promise<CareEvent[]> {
  return (await readAll())
    .filter((event) => event.sessionId === sessionId)
    .sort((a, b) => a.seq - b.seq)
    .map(({ sessionId: eventSessionId, seq, ts, type, payload }) => ({
      sessionId: eventSessionId,
      seq,
      ts,
      type,
      payload,
    }));
}

function newEventId(): string {
  return typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export async function enqueueEvent(
  sessionId: string,
  type: string,
  payload: Record<string, unknown>,
  role: UserRole,
): Promise<{ event: CareEvent; pending: number; syncError?: string }> {
  const queued = await readAll();
  let serverEvents: CareEvent[] = [];
  if (navigator.onLine) {
    try {
      serverEvents = (await api.listEvents(sessionId, role)).events;
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 0) throw error;
    }
  }
  const lastServerSeq = serverEvents.reduce((max, event) => Math.max(max, event.seq), 0);
  const lastQueuedSeq = queued
    .filter((event) => event.sessionId === sessionId)
    .reduce((max, event) => Math.max(max, event.seq), 0);
  const clientEventId = newEventId();
  const event: CareEvent = {
    sessionId,
    seq: Math.max(lastServerSeq, lastQueuedSeq) + 1,
    ts: new Date().toISOString(),
    type,
    payload: { ...payload, clientEventId },
  };
  await put({ ...event, clientEventId });

  const result = await flushQueue(role);
  window.dispatchEvent(new CustomEvent("signalcare:queue-updated"));
  return {
    event,
    pending: result.pending,
    ...(result.error ? { syncError: result.error } : {}),
  };
}

export async function flushQueue(
  role: UserRole,
): Promise<{ pending: number; error?: string }> {
  if (!navigator.onLine) return { pending: await queuedCount() };
  const items = (await readAll()).sort((a, b) =>
    a.sessionId === b.sessionId ? a.seq - b.seq : a.sessionId.localeCompare(b.sessionId),
  );
  for (const item of items) {
    const event: CareEvent = {
      sessionId: item.sessionId,
      seq: item.seq,
      ts: item.ts,
      type: item.type,
      payload: item.payload,
    };
    try {
      await api.postEvent(event, role);
      await remove(item.clientEventId);
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        try {
          const known = (await api.listEvents(item.sessionId, role)).events.find(
            (stored) => stored.seq === item.seq,
          );
          if (known?.payload.clientEventId === item.clientEventId) {
            await remove(item.clientEventId);
            continue;
          }
          return {
            pending: await queuedCount(),
            error: "Sync paused: this session has a different event at the same sequence. Ask clinic staff to review.",
          };
        } catch (lookupError) {
          return {
            pending: await queuedCount(),
            error: lookupError instanceof Error ? lookupError.message : "Could not verify a queued event.",
          };
        }
      }
      if (error instanceof ApiError && error.status === 0) break;
      return {
        pending: await queuedCount(),
        error: error instanceof Error ? error.message : "Could not synchronize queued updates.",
      };
    }
  }
  window.dispatchEvent(new CustomEvent("signalcare:queue-updated"));
  return { pending: await queuedCount() };
}
