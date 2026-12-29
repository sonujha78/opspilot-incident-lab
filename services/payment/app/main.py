import os
import random
import time

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Payment mock")


class Charge(BaseModel):
    order_id: int
    amount: int


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.post("/charge")
def charge(body: Charge):
    # Both settings are used later to create incidents.
    time.sleep(float(os.getenv("DELAY_SECONDS", "0")))
    if random.random() < float(os.getenv("FAILURE_RATE", "0")):
        raise HTTPException(502, "payment provider error")
    return {"order_id": body.order_id, "result": "approved"}
