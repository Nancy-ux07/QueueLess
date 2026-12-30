
import asyncio

from fastapi import WebSocket
from starlette.websockets import WebSocketState


class ConnectionManager:

    def __init__(self):
        self.active_connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    # Connect a new client
    async def connect(
        self,
        websocket: WebSocket,
        *,
        accept: bool = True
    ):

        if accept:
            await websocket.accept()

        async with self._lock:
            self.active_connections.add(websocket)

    # Disconnect a client
    async def disconnect(self, websocket: WebSocket):

        async with self._lock:
            self.active_connections.discard(websocket)

    # Send message to one client
    async def send_message(
        self,
        websocket: WebSocket,
        message: dict
    ):

        try:
            if websocket.client_state != WebSocketState.CONNECTED:
                return False

            await websocket.send_json(message)
            return True

        except Exception:
            return False

    # Broadcast message to all connected clients
    async def broadcast(self, message: dict):

        async with self._lock:
            connections = list(self.active_connections)

        results = await asyncio.gather(
            *[
                self.send_message(connection, message)
                for connection in connections
            ],
            return_exceptions=True
        )

        disconnected = [
            connection
            for connection, result in zip(connections, results)
            if result is not True
        ]

        async with self._lock:
            for connection in disconnected:
                self.active_connections.discard(connection)


manager = ConnectionManager()
