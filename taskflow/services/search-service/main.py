import os, json, asyncio, nats
from contextlib import asynccontextmanager
from _shared.base_app import create_service_app

NATS_URL = os.getenv("NATS_URL", "nats://nats:4222")
INDEX = {}

async def listen_nats():
    while True:
        try:
            nc = await nats.connect(NATS_URL)
            async def handler(msg):
                data = json.loads(msg.data.decode())
                if "id" in data:
                    INDEX[data["id"]] = data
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

app = create_service_app("search-service", extra_lifespan=lifespan)

@app.get("/search")
def search(q: str = ""):
    matches = [v for v in INDEX.values() if q.lower() in json.dumps(v).lower()]
    return {"query": q, "count": len(matches), "results": matches}
