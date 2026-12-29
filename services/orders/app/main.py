import logging
import time

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field
from redis import RedisError
from sqlalchemy import text

from .db import Order, SessionLocal
from .queue import QUEUE, get_redis

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("orders")
app = FastAPI(title="Orders API")

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency", ["route"])
QUEUE_DEPTH = Gauge("orders_queue_depth", "Orders waiting for the worker")


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    start, status = time.perf_counter(), 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = getattr(request.scope.get("route"), "path", "unmatched")
        if route != "/metrics":
            REQUESTS.labels(request.method, route, str(status)).inc()
            LATENCY.labels(route).observe(time.perf_counter() - start)


@app.get("/metrics")
def metrics(queue=Depends(get_redis)):
    try:
        QUEUE_DEPTH.set(queue.llen(QUEUE))
    except RedisError:
        QUEUE_DEPTH.set(float("nan"))
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


class OrderIn(BaseModel):
    item: str = Field(min_length=1, max_length=100)
    amount: int = Field(gt=0)


def get_session():
    with SessionLocal() as session:
        yield session


def as_dict(order):
    return {"id": order.id, "item": order.item, "amount": order.amount, "status": order.status}


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/readyz")
def readyz(session=Depends(get_session), queue=Depends(get_redis)):
    try:
        session.execute(text("SELECT 1 FROM orders LIMIT 1"))
        queue.ping()
    except Exception:
        log.exception("readiness check failed")
        raise HTTPException(503, "not ready")
    return {"status": "ready"}


@app.post("/orders", status_code=201)
def create_order(body: OrderIn, session=Depends(get_session), queue=Depends(get_redis)):
    order = Order(item=body.item, amount=body.amount)
    session.add(order)
    session.commit()
    try:
        queue.rpush(QUEUE, order.id)
    except RedisError:
        log.exception("could not queue order_id=%s", order.id)
        order.status = "queue_failed"
        session.commit()
        raise HTTPException(503, "queue unavailable")
    return as_dict(order)


@app.get("/orders/{order_id}")
def read_order(order_id: int, session=Depends(get_session)):
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "order not found")
    return as_dict(order)
