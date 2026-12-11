"""Automated tests for the Travel Notes API (run with: pytest)."""
import pytest

from app.main import app, notes


@pytest.fixture
def client():
    """A test client that calls the app directly, without starting a real server."""
    notes.clear()  # every test starts with empty storage
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_create_and_get_note(client):
    response = client.post("/notes", json={"city": "Istanbul", "note": "Visit Galata Tower"})
    assert response.status_code == 201
    note_id = response.get_json()["id"]

    response = client.get(f"/notes/{note_id}")
    assert response.status_code == 200
    assert response.get_json()["city"] == "Istanbul"


def test_create_note_with_missing_field_returns_400(client):
    response = client.post("/notes", json={"city": "Ankara"})
    assert response.status_code == 400
    assert "note" in response.get_json()["error"]


def test_unknown_note_returns_404(client):
    response = client.get("/notes/999")
    assert response.status_code == 404


def test_simulate_error_returns_500(client):
    response = client.get("/simulate-error")
    assert response.status_code == 500


def test_metrics_endpoint_exposes_request_counter(client):
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"http_requests_total" in response.data
