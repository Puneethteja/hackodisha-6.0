from __future__ import annotations

from collections import defaultdict
from fastapi import WebSocket
from fastapi.encoders import jsonable_encoder


class ConnectionManager:
    def __init__(self):
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, session_id: str, *, accept: bool = True):
        if accept:
            await websocket.accept()
        self.rooms[session_id].add(websocket)

    def disconnect(self, websocket: WebSocket, session_id: str):
        if session_id in self.rooms:
            self.rooms[session_id].discard(websocket)
            if not self.rooms[session_id]:
                self.rooms.pop(session_id, None)

    def connection_count(self, session_id: str) -> int:
        return len(self.rooms.get(session_id, set()))

    async def broadcast(self, session_id: str, event: dict):
        if event.get("sessionId") != session_id:
            raise ValueError("WebSocket broadcast sessionId mismatch")
        payload = jsonable_encoder(event)
        stale: list[WebSocket] = []
        for websocket in list(self.rooms.get(session_id, set())):
            try:
                await websocket.send_json(payload)
            except Exception:
                stale.append(websocket)
        for websocket in stale:
            self.disconnect(websocket, session_id)


manager = ConnectionManager()
