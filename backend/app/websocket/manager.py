from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, room_code: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.rooms[room_code].add(websocket)

    def disconnect(self, room_code: str, websocket: WebSocket) -> None:
        self.rooms[room_code].discard(websocket)
        if not self.rooms[room_code]:
            self.rooms.pop(room_code, None)

    async def broadcast(self, room_code: str, event: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        for connection in self.rooms.get(room_code, set()):
            try:
                await connection.send_json(event)
            except Exception:
                stale.append(connection)
        for connection in stale:
            self.disconnect(room_code, connection)


manager = ConnectionManager()
