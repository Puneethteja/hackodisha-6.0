import { useEffect, useState } from "react";
import { openSessionSocket, type SocketStatus } from "../lib/sessionSocket";
import type { CareEvent } from "../types";

export function useSessionSocket(sessionId: string | null, onEvent?: (event: CareEvent) => void) {
  const [status, setStatus] = useState<SocketStatus>("offline");
  const [lastEvent, setLastEvent] = useState<CareEvent | null>(null);

  useEffect(() => {
    if (!sessionId) {
      setStatus("offline");
      return;
    }
    return openSessionSocket(
      sessionId,
      (event) => {
        setLastEvent(event);
        onEvent?.(event);
      },
      setStatus,
    );
  }, [sessionId, onEvent]);

  return { status, lastEvent };
}
