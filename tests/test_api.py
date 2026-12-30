from concurrent.futures import ThreadPoolExecutor

from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.dependencies import get_current_user


# ---------------- TEST AUTHENTICATION ----------------

TEST_ROLE = "RECEPTIONIST"


def override_current_user():
    return SimpleNamespace(
        id=1,
        username="test_user",
        role=TEST_ROLE,
        patient_id=None,
        is_active=True
    )


def set_test_role(role):
    global TEST_ROLE
    TEST_ROLE = role


app.dependency_overrides[get_current_user] = override_current_user

client = TestClient(app)


# ---------------- TEST HELPERS ----------------

def create_patient_and_token():

    set_test_role("RECEPTIONIST")

    patient_response = client.post(
        "/patients/",
        json={
            "patient_name": "Queue Test Patient",
            "phone_number": "9876543211"
        }
    )

    assert patient_response.status_code == 201

    patient_id = patient_response.json()["id"]

    token_response = client.post(
        f"/tokens/{patient_id}"
    )

    assert token_response.status_code == 201

    return token_response.json()


# ---------------- BASIC API TESTS ----------------

def test_home():

    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == "Welcome to QueueLess"


def test_health():

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# ---------------- PATIENT API TESTS ----------------

def test_register_patient():

    set_test_role("RECEPTIONIST")

    response = client.post(
        "/patients/",
        json={
            "patient_name": "Test Patient",
            "phone_number": "9876543210"
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["patient_name"] == "Test Patient"
    assert data["phone_number"] == "9876543210"
    assert "id" in data


def test_register_patient_invalid_phone():

    set_test_role("RECEPTIONIST")

    response = client.post(
        "/patients/",
        json={
            "patient_name": "Test Patient",
            "phone_number": "12345"
        }
    )

    assert response.status_code == 422


def test_get_all_patients():

    set_test_role("RECEPTIONIST")

    response = client.get("/patients/")

    assert response.status_code == 200

    data = response.json()

    assert "total_patients" in data
    assert "patients" in data
    assert isinstance(data["patients"], list)


# ---------------- TOKEN GENERATION TESTS ----------------

def test_generate_token():

    set_test_role("RECEPTIONIST")

    patient_response = client.post(
        "/patients/",
        json={
            "patient_name": "Token Test Patient",
            "phone_number": "9876543212"
        }
    )

    assert patient_response.status_code == 201

    patient_id = patient_response.json()["id"]

    response = client.post(
        f"/tokens/{patient_id}"
    )

    assert response.status_code == 201

    data = response.json()

    assert data["message"] == "Token generated successfully"
    assert data["patient_name"] == "Token Test Patient"
    assert data["token_number"] > 0
    assert data["status"] == "WAITING"


def test_generate_token_invalid_patient():

    set_test_role("RECEPTIONIST")

    response = client.post("/tokens/99999999")

    assert response.status_code == 404


def test_get_today_tokens():

    set_test_role("RECEPTIONIST")

    response = client.get("/tokens/today")

    assert response.status_code == 200

    data = response.json()

    assert "date" in data
    assert "total_waiting" in data
    assert "queue" in data

    assert isinstance(data["queue"], list)
    assert data["total_waiting"] == len(data["queue"])


# ---------------- CALL NEXT TESTS ----------------

def test_call_next_patient():

    create_patient_and_token()

    set_test_role("DOCTOR")

    response = client.post("/tokens/call-next")

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Patient called successfully"
    assert data["token_id"] > 0
    assert data["token_number"] > 0
    assert data["status"] == "IN_PROGRESS"


# ---------------- COMPLETE CONSULTATION TESTS ----------------

def test_complete_consultation():

    create_patient_and_token()

    set_test_role("DOCTOR")

    call_response = client.post("/tokens/call-next")

    assert call_response.status_code == 200

    token_id = call_response.json()["token_id"]

    response = client.post(
        f"/tokens/{token_id}/complete"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Consultation completed successfully"
    assert data["status"] == "COMPLETED"
    assert data["consultation_duration_minutes"] >= 0


def test_complete_waiting_token():

    token = create_patient_and_token()

    set_test_role("DOCTOR")

    token_id = token["token_id"]

    response = client.post(
        f"/tokens/{token_id}/complete"
    )

    assert response.status_code == 400


def test_complete_invalid_token():

    set_test_role("DOCTOR")

    response = client.post("/tokens/99999999/complete")

    assert response.status_code == 404


# ---------------- CANCEL TOKEN TESTS ----------------

def test_cancel_token():

    token = create_patient_and_token()

    set_test_role("RECEPTIONIST")

    token_id = token["token_id"]

    response = client.post(
        f"/tokens/{token_id}/cancel"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Token cancelled successfully"
    assert data["status"] == "CANCELLED"


def test_cancel_in_progress_token():

    create_patient_and_token()

    set_test_role("DOCTOR")

    call_response = client.post("/tokens/call-next")

    assert call_response.status_code == 200

    token_id = call_response.json()["token_id"]

    set_test_role("RECEPTIONIST")

    response = client.post(
        f"/tokens/{token_id}/cancel"
    )

    assert response.status_code == 400


def test_cancel_invalid_token():

    set_test_role("RECEPTIONIST")

    response = client.post("/tokens/99999999/cancel")

    assert response.status_code == 404


# ---------------- HISTORY AND DURATION TESTS ----------------

def test_consultation_history():

    set_test_role("RECEPTIONIST")

    response = client.get("/tokens/history")

    assert response.status_code == 200

    data = response.json()

    assert "total_completed" in data
    assert "history" in data
    assert isinstance(data["history"], list)


def test_average_consultation_duration():

    set_test_role("RECEPTIONIST")

    response = client.get("/tokens/average-duration")

    assert response.status_code == 200

    data = response.json()

    assert "average_duration_minutes" in data
    assert data["average_duration_minutes"] >= 0


# ---------------- WAIT TIME TESTS ----------------

def test_estimate_wait_time():

    token = create_patient_and_token()

    set_test_role("RECEPTIONIST")

    token_id = token["token_id"]

    response = client.get(
        f"/tokens/{token_id}/wait-time"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["token_id"] == token_id
    assert "patients_ahead" in data
    assert "average_consultation_minutes" in data
    assert "estimated_wait_minutes" in data


def test_wait_time_invalid_token():

    set_test_role("RECEPTIONIST")

    response = client.get(
        "/tokens/99999999/wait-time"
    )

    assert response.status_code == 404


# ---------------- PATIENT STATUS TESTS ----------------

def test_patient_queue_status():

    token = create_patient_and_token()

    set_test_role("RECEPTIONIST")

    token_id = token["token_id"]

    response = client.get(
        f"/tokens/{token_id}/status"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["token_id"] == token_id
    assert data["token_status"] == "WAITING"
    assert data["queue_status"] in ["RUNNING", "PAUSED"]
    assert "patients_ahead" in data
    assert "estimated_wait_minutes" in data


def test_patient_status_invalid_token():

    set_test_role("RECEPTIONIST")

    response = client.get(
        "/tokens/99999999/status"
    )

    assert response.status_code == 404


# ---------------- QUEUE CONTROL TESTS ----------------

def test_get_queue_status():

    response = client.get("/queue/status")

    assert response.status_code == 200

    assert response.json()["status"] in [
        "RUNNING",
        "PAUSED"
    ]


def test_pause_queue():

    set_test_role("DOCTOR")

    response = client.post("/queue/pause")

    assert response.status_code == 200

    assert response.json()["status"] == "PAUSED"

    status_response = client.get("/queue/status")

    assert status_response.status_code == 200
    assert status_response.json()["status"] == "PAUSED"

    set_test_role("RECEPTIONIST")
def test_only_doctor_can_control_queue():

    # Receptionist should not control queue
    set_test_role("RECEPTIONIST")

    response = client.post("/queue/pause")
    assert response.status_code == 403

    response = client.post("/queue/resume")
    assert response.status_code == 403

    # Patient should not control queue
    set_test_role("PATIENT")

    response = client.post("/queue/pause")
    assert response.status_code == 403

    response = client.post("/queue/resume")
    assert response.status_code == 403

    # Doctor should be allowed
    set_test_role("DOCTOR")

    response = client.post("/queue/pause")
    assert response.status_code == 200

    response = client.post("/queue/resume")
    assert response.status_code == 200

    set_test_role("RECEPTIONIST")

def test_call_next_while_paused():

    set_test_role("DOCTOR")

    pause_response = client.post("/queue/pause")

    assert pause_response.status_code == 200

    response = client.post("/tokens/call-next")

    assert response.status_code == 403


def test_resume_queue():

    response = client.post("/queue/resume")

    assert response.status_code == 200

    assert response.json()["status"] == "RUNNING"

    status_response = client.get("/queue/status")

    assert status_response.json()["status"] == "RUNNING"

# ---------------- CONCURRENT TOKEN GENERATION TEST ----------------

def test_concurrent_token_generation():

    set_test_role("RECEPTIONIST")

    # Create one patient
    patient_response = client.post(
        "/patients/",
        json={
            "patient_name": "Concurrent Test Patient",
            "phone_number": "9876543299"
        }
    )

    assert patient_response.status_code == 201

    patient_id = patient_response.json()["id"]

    # Send 5 requests simultaneously
    def generate_token():
        return client.post(f"/tokens/{patient_id}")

    with ThreadPoolExecutor(max_workers=5) as executor:
        responses = list(
            executor.map(
                lambda _: generate_token(),
                range(5)
            )
        )

    # All requests must succeed
    assert all(response.status_code == 201 for response in responses)

    # Extract generated token numbers
    token_numbers = [
        response.json()["token_number"]
        for response in responses
    ]

    # No duplicate token numbers
    assert len(set(token_numbers)) == 5

    # Numbers must be sequential
    assert sorted(token_numbers) == [1, 2, 3, 4, 5]
