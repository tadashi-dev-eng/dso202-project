import os, json, asyncio, nats
from contextlib import asynccontextmanager
from prometheus_client import Gauge
from _shared.base_app import create_service_app

NATS_URL = os.getenv("NATS_URL", "nats://nats:4222")
QUEUE_BACKLOG = Gauge("notification_queue_backlog", "Simulated pending notification backlog for custom HPA")
NOTIFICATIONS = []

async def listen_nats():
    while True:
        try:
            nc = await nats.connect(NATS_URL)
            async def handler(msg):
                NOTIFICATIONS.append({"subject": msg.subject, "payload": json.loads(msg.data.decode())})
                QUEUE_BACKLOG.set(len(NOTIFICATIONS))
            await nc.subscribe("reminder.due", cb=handler)
            await nc.subscribe("task.created", cb=handler)
            while nc.is_connected:
                await asyncio.sleep(2)
        except Exception:
            await asyncio.sleep(3)

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(listen_nats())
    yield
    task.cancel()

app = create_service_app("notification-service", extra_lifespan=lifespan)

@app.get("/notifications")
def list_notifications():
    return {"backlog": len(NOTIFICATIONS), "items": NOTIFICATIONS[-25:]}

@app.post("/notifications/drain")
def drain_notifications():
    NOTIFICATIONS.clear()
    QUEUE_BACKLOG.set(0)
    return {"status": "drained"}
