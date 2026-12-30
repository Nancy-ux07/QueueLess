
import pytest

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.app.main import app
from backend.app.database import SessionLocal
from backend.app.models.user import User
from backend.app.services.security import (
    create_access_token,
    hash_password
)


client = TestClient(app)


def create_test_user(is_active=True):

    db = SessionLocal()

    try:
        user = User(
            username="websocket_test_user",
            password_hash=hash_password("TestPassword123!"),
            role="PATIENT",
            is_active=is_active
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return user.id

    finally:
        db.close()


# Test 1: Valid authentication
def test_websocket_valid_token():

    user_id = create_test_user()

    token = create_access_token({
        "sub": str(user_id)
    })

    with client.websocket_connect("/ws/queue") as websocket:

        websocket.send_json({
            "token": token
        })

        response = websocket.receive_json()

        assert response["status"] == "CONNECTED"


# Test 2: Invalid JWT
def test_websocket_invalid_token():

    with client.websocket_connect("/ws/queue") as websocket:

        websocket.send_json({
            "token": "invalid_token"
        })

        with pytest.raises(WebSocketDisconnect) as error:
            websocket.receive_json()

        assert error.value.code == 1008


# Test 3: Non-existent user
def test_websocket_nonexistent_user():

    token = create_access_token({
        "sub": "999999"
    })

    with client.websocket_connect("/ws/queue") as websocket:

        websocket.send_json({
            "token": token
        })

        with pytest.raises(WebSocketDisconnect) as error:
            websocket.receive_json()

        assert error.value.code == 1008


# Test 4: Inactive user
def test_websocket_inactive_user():

    user_id = create_test_user(is_active=False)

    token = create_access_token({
        "sub": str(user_id)
    })

    with client.websocket_connect("/ws/queue") as websocket:

        websocket.send_json({
            "token": token
        })

        with pytest.raises(WebSocketDisconnect) as error:
            websocket.receive_json()

        assert error.value.code == 1008
