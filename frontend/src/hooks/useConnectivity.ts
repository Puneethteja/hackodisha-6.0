import { useEffect, useState } from "react";
import { flushQueue, queuedCount } from "../lib/offlineQueue";
import type { UserRole } from "../types";

export function useConnectivity(role: UserRole) {
  const [online, setOnline] = useState(navigator.onLine);
  const [pending, setPending] = useState(0);
  const [syncError, setSyncError] = useState("");

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const count = await queuedCount();
        if (active) setPending(count);
      } catch (error) {
        if (active) setSyncError(error instanceof Error ? error.message : "Offline storage is unavailable.");
      }
    };
    const sync = async () => {
      setOnline(navigator.onLine);
      if (!navigator.onLine) {
        await refresh();
        return;
      }
      const result = await flushQueue(role);
      if (active) {
        setPending(result.pending);
        setSyncError(result.error ?? "");
      }
    };
    const onQueue = () => void refresh();
    window.addEventListener("online", sync);
    window.addEventListener("offline", sync);
    window.addEventListener("signalcare:queue-updated", onQueue);
    void sync();
    return () => {
      active = false;
      window.removeEventListener("online", sync);
      window.removeEventListener("offline", sync);
      window.removeEventListener("signalcare:queue-updated", onQueue);
    };
  }, [role]);

  return { online, pending, syncError };
}
