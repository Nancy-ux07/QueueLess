
import time
import threading
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.schemas.auth import LoginRequest, TokenResponse
from backend.app.services.security import (
    verify_password,
    create_access_token
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# Rate limiting configuration
MAX_FAILED_ATTEMPTS = 5
ATTEMPT_WINDOW = 60
LOCKOUT_DURATION = 60

# Store failed attempts per client IP
failed_attempts = defaultdict(deque)
locked_clients = {}

rate_limit_lock = threading.Lock()


def check_rate_limit(client_ip: str):

    current_time = time.monotonic()

    with rate_limit_lock:

        # Check existing lockout
        lock_until = locked_clients.get(client_ip)

        if lock_until and current_time < lock_until:
            retry_after = int(lock_until - current_time) + 1

            raise HTTPException(
                status_code=429,
                detail=f"Too many login attempts. Try again in {retry_after} seconds."
            )

        # Remove expired lockout
        if lock_until:
            locked_clients.pop(client_ip, None)
            failed_attempts.pop(client_ip, None)

        attempts = failed_attempts[client_ip]

        # Remove attempts older than the time window
        while attempts and current_time - attempts[0] > ATTEMPT_WINDOW:
            attempts.popleft()

        if len(attempts) >= MAX_FAILED_ATTEMPTS:
            locked_clients[client_ip] = (
                current_time + LOCKOUT_DURATION
            )

            raise HTTPException(
                status_code=429,
                detail="Too many login attempts. Try again later."
            )


def record_failed_attempt(client_ip: str):

    current_time = time.monotonic()

    with rate_limit_lock:

        attempts = failed_attempts[client_ip]

        while attempts and current_time - attempts[0] > ATTEMPT_WINDOW:
            attempts.popleft()

        attempts.append(current_time)

        if len(attempts) >= MAX_FAILED_ATTEMPTS:
            locked_clients[client_ip] = (
                current_time + LOCKOUT_DURATION
            )


def clear_failed_attempts(client_ip: str):

    with rate_limit_lock:
        failed_attempts.pop(client_ip, None)
        locked_clients.pop(client_ip, None)


@router.post(
    "/login",
    response_model=TokenResponse
)
def login(
    credentials: LoginRequest,
    request: Request,
    db: Session = Depends(get_db)
):

    client_ip = (
        request.client.host
        if request.client
        else "unknown"
    )

    check_rate_limit(client_ip)

    try:

        user = db.query(User).filter(
            User.username == credentials.username
        ).first()

        if not user or not verify_password(
            credentials.password,
            user.password_hash
        ):

            record_failed_attempt(client_ip)

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password"
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is inactive"
            )

        clear_failed_attempts(client_ip)

        access_token = create_access_token({
            "sub": str(user.id),
            "role": user.role
        })

        return {
            "access_token": access_token,
            "token_type": "bearer"
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login service temporarily unavailable"
        )
