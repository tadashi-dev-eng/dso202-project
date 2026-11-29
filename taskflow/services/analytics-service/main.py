import os, json, asyncio, redis, nats
from contextlib import asynccontextmanager
from prometheus_client import Counter
from _shared.base_app import create_service_app

NATS_URL = os.getenv("NATS_URL", "nats://nats:4222")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
rdb = redis.from_url(REDIS_URL, decode_responses=True)
TASKS_COMPLETED = Counter("tasks_completed_total", "Total tasks completed across TaskFlow")

async def listen_nats():
    while True:
        try:
            nc = await nats.connect(NATS_URL)
            async def handler(msg):
                rdb.incr(f"stats:{msg.subject}")
                if msg.subject == "task.completed":
                    TASKS_COMPLETED.inc()
            await nc.subscribe("task.*", cb=handler)
            while nc.is_connected:
                await asyncio.sleep(2)
        except Exception:
            await asyncio.sleep(3)

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(listen_nats())
    yield
    task.cancel()

app = create_service_app("analytics-service", extra_lifespan=lifespan)

@app.get("/analytics/summary")
def analytics_summary():
    return {
        "tasks_created": int(rdb.get("stats:task.created") or 0),
        "tasks_completed": int(rdb.get("stats:task.completed") or 0),
    }
