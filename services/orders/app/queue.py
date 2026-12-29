import os

import redis

QUEUE = "orders:pending"


def get_redis():
    return redis.Redis.from_url(
        os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        socket_connect_timeout=2,
        socket_timeout=5,
        decode_responses=True,
    )
