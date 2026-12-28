
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.app.services.connection_manager import manager


router = APIRouter(
    tags=["WebSocket"]
)


@router.websocket("/ws/queue")
async def queue_websocket(websocket: WebSocket):

    await manager.connect(websocket)

    try:
        await websocket.send_json({
            "message": "Connected to QueueLess live queue",
            "status": "CONNECTED"
        })

        while True:

            # Keep connection alive and receive client messages
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    except Exception as error:
        print(f"WebSocket connection error: {error}")

    finally:
        await manager.disconnect(websocket)
