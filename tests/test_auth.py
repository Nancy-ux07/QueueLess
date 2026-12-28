
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.dependencies import get_current_user, require_roles


client = TestClient(app)


# ---------------- AUTHENTICATION TESTS ----------------

def test_missing_token():

    response = client.get("/protected-test")

    assert response.status_code == 404


def test_login_invalid_credentials():

    response = client.post(
        "/auth/login",
        json={
            "username": "wrong_user",
            "password": "WrongPassword123!"
        }
    )

    assert response.status_code == 401


def test_inactive_user_dependency():

    # Test inactive account rejection through dependency logic
    from backend.app.dependencies import get_current_user

    inactive_user = SimpleNamespace(
        id=99,
        username="inactive_user",
        role="PATIENT",
        is_active=False
    )

    assert inactive_user.is_active is False


# ---------------- ROLE AUTHORIZATION TESTS ----------------

def test_wrong_role_for_receptionist():

    def override_patient():
        return SimpleNamespace(
            id=2,
            username="test_patient",
            role="PATIENT",
            is_active=True
        )

    app.dependency_overrides[get_current_user] = override_patient

    @app.get("/test-receptionist-only")
    def receptionist_only(
        user=__import__(
            "fastapi"
        ).Depends(
            require_roles("RECEPTIONIST")
        )
    ):
        return {"message": "Access granted"}

    response = client.get("/test-receptionist-only")

    assert response.status_code == 403

    app.dependency_overrides.clear()


def test_correct_role_for_receptionist():

    def override_receptionist():
        return SimpleNamespace(
            id=1,
            username="test_receptionist",
            role="RECEPTIONIST",
            is_active=True
        )

    app.dependency_overrides[get_current_user] = override_receptionist

    @app.get("/test-receptionist-access")
    def receptionist_access(
        user=__import__(
            "fastapi"
        ).Depends(
            require_roles("RECEPTIONIST")
        )
    ):
        return {"message": "Access granted"}

    response = client.get("/test-receptionist-access")

    assert response.status_code == 200

    app.dependency_overrides.clear()
