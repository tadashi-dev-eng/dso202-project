import os, json, uuid, asyncio, psycopg, nats
from contextlib import asynccontextmanager
from _shared.base_app import create_service_app

DB_URL = os.getenv("DATABASE_URL", "postgresql://taskflow:taskflow123@postgres:5432/taskflow")
NATS_URL = os.getenv("NATS_URL", "nats://nats:4222")

def init_db():
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS audit_logs (id TEXT PRIMARY KEY, subject TEXT NOT NULL, payload TEXT NOT NULL)")

async def listen_nats():
    init_db()
    while True:
        try:
            nc = await nats.connect(NATS_URL)
            async def handler(msg):
                with psycopg.connect(DB_URL, autocommit=True) as conn:
                    conn.execute(
                        "INSERT INTO audit_logs (id, subject, payload) VALUES (%s, %s, %s)",
                        (str(uuid.uuid4()), msg.subject, msg.data.decode())
                    )
            await nc.subscribe(">", cb=handler)
            while nc.is_connected:
                await asyncio.sleep(2)
        except Exception:
            await asyncio.sleep(3)

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(listen_nats())
    yield
    task.cancel()

app = create_service_app("audit-service", extra_lifespan=lifespan)

@app.get("/audit")
def get_audit_logs():
    init_db()
    with psycopg.connect(DB_URL) as conn:
        rows = conn.execute("SELECT id, subject, payload FROM audit_logs LIMIT 50").fetchall()
    return {"items": [{"id": r[0], "subject": r[1], "payload": json.loads(r[2])} for r in rows]}
