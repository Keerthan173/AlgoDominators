from collections import defaultdict

from fastapi import WebSocket  # type: ignore


class WebSocketManager:
    def __init__(self):
        self.connections: dict[int, set[WebSocket]] = defaultdict(set)  # type: ignore

    async def connect(self, interview_id: int, websocket: WebSocket):
        await websocket.accept()
        self.connections[interview_id].add(websocket)

    def disconnect(self, interview_id: int, websocket: WebSocket):
        self.connections[interview_id].discard(websocket)
        if not self.connections[interview_id]:
            self.connections.pop(interview_id, None)

    async def broadcast(self, interview_id: int, payload: dict):
        dead = []
        for websocket in self.connections.get(interview_id, set()):
            try:
                await websocket.send_json(payload)
            except Exception:
                dead.append(websocket)

        for websocket in dead:
            self.disconnect(interview_id, websocket)


ws_manager = WebSocketManager()
