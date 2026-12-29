from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
BODY = {"order_id": 1, "amount": 500}


def test_charge_approved():
    assert client.post("/charge", json=BODY).json()["result"] == "approved"


def test_charge_failure(monkeypatch):
    monkeypatch.setenv("FAILURE_RATE", "1")
    assert client.post("/charge", json=BODY).status_code == 502
