
import jwt

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
from backend.app.models.user import User
from backend.app.services.security import decode_access_token
from backend.app.services.connection_manager import manager


router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/queue")
async def queue_websocket(websocket: WebSocket):

    await websocket.accept()

    db: Session = SessionLocal()

    try:
        # Step 1: Receive authentication message
        auth_message = await websocket.receive_json()

        if not isinstance(auth_message, dict):
            await websocket.close(code=1008)
            return

        token = auth_message.get("token")

        if not isinstance(token, str) or not token:
            await websocket.close(code=1008)
            return

        # Step 2: Verify JWT
        try:
            payload = decode_access_token(token)

            if not isinstance(payload, dict):
                await websocket.close(code=1008)
                return

            user_id = payload.get("sub")

            if not user_id:
                await websocket.close(code=1008)
                return

            user_id = int(user_id)

        except (jwt.InvalidTokenError, ValueError, TypeError):
            await websocket.close(code=1008)
            return

        # Step 3: Verify user in database
        current_user = db.query(User).filter(
            User.id == user_id
        ).first()

        if not current_user or not current_user.is_active:
            await websocket.close(code=1008)
            return

        # Step 4: Register authenticated connection
        await manager.connect(websocket, accept=False)

        await websocket.send_json({
            "message": "Connected to QueueLess live queue",
            "status": "CONNECTED"
        })

        # Step 5: Keep connection alive
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    except Exception as error:
        print(f"WebSocket connection error: {error}")

        try:
            await websocket.close(code=1011)
        except Exception:
            pass

    finally:
        await manager.disconnect(websocket)
        db.close()
