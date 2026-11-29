import os, uuid, psycopg
from pydantic import BaseModel
from _shared.base_app import create_service_app

app = create_service_app("tag-service")
DB_URL = os.getenv("DATABASE_URL", "postgresql://taskflow:taskflow123@postgres:5432/taskflow")

def init_db():
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS tags (id TEXT PRIMARY KEY, name TEXT NOT NULL, task_id TEXT)")

class TagIn(BaseModel):
    name: str
    task_id: str | None = None

@app.get("/tags")
def list_tags():
    init_db()
    with psycopg.connect(DB_URL) as conn:
        rows = conn.execute("SELECT id, name, task_id FROM tags").fetchall()
    return {"items": [{"id": r[0], "name": r[1], "task_id": r[2]} for r in rows]}

@app.post("/tags", status_code=201)
def create_tag(body: TagIn):
    init_db()
    tid = str(uuid.uuid4())
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("INSERT INTO tags (id, name, task_id) VALUES (%s, %s, %s)", (tid, body.name, body.task_id))
    return {"id": tid, "name": body.name, "task_id": body.task_id}
