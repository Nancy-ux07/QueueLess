
from types import SimpleNamespace
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.dependencies import get_current_user
from backend.app.services.security import create_access_token
from backend.app.routes.auth import clear_failed_attempts

client = TestClient(app)


# Temporarily remove existing test override
@pytest.fixture
def real_authentication():

    previous = app.dependency_overrides.pop(
        get_current_user,
        None
    )

    try:
        yield

    finally:
        if previous is not None:
            app.dependency_overrides[
                get_current_user
            ] = previous


# Authentication: Missing token
def test_missing_token(real_authentication):

    response = client.get("/patients/")

    assert response.status_code == 401


# Authentication: Invalid token
def test_invalid_token(real_authentication):

    response = client.get(
        "/patients/",
        headers={
            "Authorization": "Bearer invalid_token"
        }
    )

    assert response.status_code == 401


# Authentication: Expired token
def test_expired_token(real_authentication):

    token = create_access_token(
        {"sub": "1"},
        expires_delta=timedelta(seconds=-10)
    )

    response = client.get(
        "/patients/",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


# Login: Invalid credentials
def test_login_invalid_credentials():

    response = client.post(
        "/auth/login",
        json={
            "username": "wrong_user",
            "password": "WrongPassword123!"
        }
    )

    assert response.status_code == 401


# Authorization: Wrong role
def test_wrong_role_for_receptionist():

    def override_patient():
        return SimpleNamespace(
            id=2,
            username="test_patient",
            role="PATIENT",
            is_active=True
        )

    previous = app.dependency_overrides.get(
        get_current_user
    )

    app.dependency_overrides[
        get_current_user
    ] = override_patient

    try:
        response = client.get("/patients/")

        assert response.status_code == 403

    finally:
        if previous is None:
            app.dependency_overrides.pop(
                get_current_user,
                None
            )
        else:
            app.dependency_overrides[
                get_current_user
            ] = previous


# Authorization: Correct role
def test_correct_role_for_receptionist():

    def override_receptionist():
        return SimpleNamespace(
            id=1,
            username="test_receptionist",
            role="RECEPTIONIST",
            is_active=True
        )

    previous = app.dependency_overrides.get(
        get_current_user
    )

    app.dependency_overrides[
        get_current_user
    ] = override_receptionist

    try:
        response = client.get("/patients/")

        assert response.status_code == 200

    finally:
        if previous is None:
            app.dependency_overrides.pop(
                get_current_user,
                None
            )
        else:
            app.dependency_overrides[
                get_current_user
            ] = previous
def test_login_rate_limit():

    client_ip = "testclient"

    # Ensure clean rate-limit state
    clear_failed_attempts(client_ip)

    try:
        # First 5 attempts should fail normally
        for _ in range(5):
            response = client.post(
                "/auth/login",
                json={
                    "username": "wrong_user",
                    "password": "WrongPassword123!"
                }
            )

            assert response.status_code == 401

        # Next attempt should be blocked
        response = client.post(
            "/auth/login",
            json={
                "username": "wrong_user",
                "password": "WrongPassword123!"
            }
        )

        assert response.status_code == 429

    finally:
        clear_failed_attempts(client_ip)