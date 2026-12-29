import fakeredis
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.db import Base, SessionLocal
from app.main import app
from app.queue import QUEUE, get_redis
from app.worker import process


@pytest.fixture
def setup():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    SessionLocal.configure(bind=engine)
    queue = fakeredis.FakeRedis(decode_responses=True)
    app.dependency_overrides[get_redis] = lambda: queue
    yield TestClient(app), queue
    app.dependency_overrides.clear()


def create(client):
    return client.post("/orders", json={"item": "book", "amount": 500}).json()["id"]


def test_order_is_queued_and_paid(setup):
    client, queue = setup
    order_id = create(client)
    assert queue.llen(QUEUE) == 1
    process(order_id, queue, pay=lambda order: None)
    assert client.get(f"/orders/{order_id}").json()["status"] == "paid"


def test_order_retries_with_backoff_then_fails(setup):
    client, queue = setup
    order_id = create(client)

    def broken(order):
        raise httpx.ConnectError("payment down")

    waits = []
    for _ in range(5):
        process(order_id, queue, pay=broken, wait=waits.append)
    assert waits == [2, 4, 8, 16]
    assert client.get(f"/orders/{order_id}").json()["status"] == "failed"


def test_invalid_amount_and_missing_order(setup):
    client, _ = setup
    assert client.post("/orders", json={"item": "book", "amount": 0}).status_code == 422
    assert client.get("/orders/999").status_code == 404


def test_metrics_report_queue_depth(setup):
    client, _ = setup
    create(client)
    body = client.get("/metrics").text
    assert "orders_queue_depth 1.0" in body
    assert 'route="/orders"' in body
