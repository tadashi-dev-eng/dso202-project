import os, json, uuid, asyncio, psycopg, nats
from contextlib import asynccontextmanager
from pydantic import BaseModel
from _shared.base_app import create_service_app

DB_URL = os.getenv("DATABASE_URL", "postgresql://taskflow:taskflow123@postgres:5432/taskflow")
NATS_URL = os.getenv("NATS_URL", "nats://nats:4222")
GENERATED = []

async def listen_nats():
    while True:
        try:
            nc = await nats.connect(NATS_URL)
            async def handler(msg):
                data = json.loads(msg.data.decode())
                GENERATED.append({"source_task_id": data.get("id"), "next_title": f"[Recurring] {data.get('title', 'Task')}"})
            await nc.subscribe("task.completed", cb=handler)
            while nc.is_connected:
                await asyncio.sleep(2)
        except Exception:
            await asyncio.sleep(3)

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(listen_nats())
    yield
    task.cancel()

app = create_service_app("recurrence-service", extra_lifespan=lifespan)

def init_db():
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS recurrences (id TEXT PRIMARY KEY, task_id TEXT NOT NULL, cron TEXT NOT NULL)")

class RecurrenceIn(BaseModel):
    task_id: str
    cron: str = "0 9 * * *"

@app.get("/recurrence")
def list_recurrences():
    init_db()
    with psycopg.connect(DB_URL) as conn:
        rows = conn.execute("SELECT id, task_id, cron FROM recurrences").fetchall()
    return {"rules": [{"id": r[0], "task_id": r[1], "cron": r[2]} for r in rows], "auto_generated": GENERATED}

@app.post("/recurrence", status_code=201)
def create_recurrence(body: RecurrenceIn):
    init_db()
    rid = str(uuid.uuid4())
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("INSERT INTO recurrences (id, task_id, cron) VALUES (%s, %s, %s)", (rid, body.task_id, body.cron))
    return {"id": rid, "task_id": body.task_id, "cron": body.cron}
