import logging
import os
import time

import httpx
from redis import RedisError

from .db import Order, SessionLocal
from .queue import QUEUE, get_redis

log = logging.getLogger("worker")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://localhost:8001")
MAX_ATTEMPTS = 5


def charge(order):
    response = httpx.post(
        f"{PAYMENT_URL}/charge", json={"order_id": order.id, "amount": order.amount}, timeout=3
    )
    response.raise_for_status()


def process(order_id, queue, pay=charge, wait=time.sleep):
    with SessionLocal() as session:
        order = session.get(Order, order_id)
        if order is None or order.status != "pending":
            return
        try:
            pay(order)
            order.status = "paid"
        except httpx.HTTPError as error:
            attempts = queue.incr(f"orders:attempts:{order_id}")
            log.warning("payment failed order_id=%s attempt=%s error=%s", order_id, attempts, error)
            if attempts < MAX_ATTEMPTS:
                wait(2**attempts)  # 2, 4, 8, 16 seconds
                queue.rpush(QUEUE, order_id)
                return
            order.status = "failed"
        session.commit()
        log.info("order_id=%s status=%s", order_id, order.status)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    queue = get_redis()
    while True:
        try:
            item = queue.blpop(QUEUE, timeout=2)
            if item:
                process(int(item[1]), queue)
        except RedisError:
            log.exception("redis unavailable, retrying")
            time.sleep(2)


if __name__ == "__main__":
    main()
