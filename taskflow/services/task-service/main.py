import os
import json
import uuid
import psycopg
import nats
from pydantic import BaseModel
from fastapi import HTTPException
from _shared.base_app import create_service_app

app = create_service_app("task-service")
DB_URL = os.getenv("DATABASE_URL", "postgresql://taskflow:taskflow123@postgres:5432/taskflow")
NATS_URL = os.getenv("NATS_URL", "nats://nats:4222")


def init_db():
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                priority TEXT DEFAULT 'medium',
                status TEXT DEFAULT 'todo'
            )
        """)


async def publish_event(subject: str, payload: dict):
    try:
        nc = await nats.connect(NATS_URL, connect_timeout=2)
        await nc.publish(subject, json.dumps(payload).encode())
        await nc.flush()
        await nc.close()
    except Exception:
        pass


class TaskCreate(BaseModel):
    title: str
    priority: str = "medium"


@app.get("/tasks")
def list_tasks():
    init_db()
    with psycopg.connect(DB_URL) as conn:
        rows = conn.execute("SELECT id, title, priority, status FROM tasks").fetchall()
    return {"items": [{"id": r[0], "title": r[1], "priority": r[2], "status": r[3]} for r in rows]}


@app.post("/tasks", status_code=201)
async def create_task(body: TaskCreate):
    init_db()
    tid = str(uuid.uuid4())
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("INSERT INTO tasks (id, title, priority, status) VALUES (%s, %s, %s, 'todo')", (tid, body.title, body.priority))
    item = {"id": tid, "title": body.title, "priority": body.priority, "status": "todo"}
    await publish_event("task.created", item)
    return item


@app.patch("/tasks/{task_id}/complete")
async def complete_task(task_id: str):
    init_db()
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        cur = conn.execute("UPDATE tasks SET status = 'done' WHERE id = %s RETURNING id, title", (task_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Task not found")
    payload = {"id": row[0], "title": row[1], "status": "done"}
    await publish_event("task.completed", payload)
    return payload
