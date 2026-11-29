import os, json, uuid, psycopg, nats
from pydantic import BaseModel
from _shared.base_app import create_service_app

app = create_service_app("reminder-service")
DB_URL = os.getenv("DATABASE_URL", "postgresql://taskflow:taskflow123@postgres:5432/taskflow")
NATS_URL = os.getenv("NATS_URL", "nats://nats:4222")

def init_db():
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS reminders (id TEXT PRIMARY KEY, task_id TEXT NOT NULL, remind_at TEXT NOT NULL)")

class ReminderIn(BaseModel):
    task_id: str
    remind_at: str

@app.get("/reminders")
def list_reminders():
    init_db()
    with psycopg.connect(DB_URL) as conn:
        rows = conn.execute("SELECT id, task_id, remind_at FROM reminders").fetchall()
    return {"items": [{"id": r[0], "task_id": r[1], "remind_at": r[2]} for r in rows]}

@app.post("/reminders", status_code=201)
async def create_reminder(body: ReminderIn):
    init_db()
    rid = str(uuid.uuid4())
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("INSERT INTO reminders (id, task_id, remind_at) VALUES (%s, %s, %s)", (rid, body.task_id, body.remind_at))
    item = {"id": rid, "task_id": body.task_id, "remind_at": body.remind_at}
    try:
        nc = await nats.connect(NATS_URL, connect_timeout=2)
        await nc.publish("reminder.due", json.dumps(item).encode())
        await nc.close()
    except Exception:
        pass
    return item
