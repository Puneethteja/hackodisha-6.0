from __future__ import annotations

from collections import defaultdict
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        self.rooms[session_id].add(websocket)

    def disconnect(self, websocket: WebSocket, session_id: str):
        self.rooms[session_id].discard(websocket)
        if not self.rooms[session_id]:
            self.rooms.pop(session_id, None)

    async def broadcast(self, session_id: str, event: dict):
        stale: list[WebSocket] = []
        for websocket in list(self.rooms.get(session_id, set())):
            try:
                await websocket.send_json(event)
            except Exception:
                stale.append(websocket)
        for websocket in stale:
            self.disconnect(websocket, session_id)


manager = ConnectionManager()
