import os, uuid, psycopg
from pydantic import BaseModel
from _shared.base_app import create_service_app

app = create_service_app("comment-service")
DB_URL = os.getenv("DATABASE_URL", "postgresql://taskflow:taskflow123@postgres:5432/taskflow")

def init_db():
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS comments (id TEXT PRIMARY KEY, task_id TEXT NOT NULL, text TEXT NOT NULL)")

class CommentIn(BaseModel):
    task_id: str
    text: str

@app.get("/comments")
def list_comments(task_id: str | None = None):
    init_db()
    with psycopg.connect(DB_URL) as conn:
        if task_id:
            rows = conn.execute("SELECT id, task_id, text FROM comments WHERE task_id = %s", (task_id,)).fetchall()
        else:
            rows = conn.execute("SELECT id, task_id, text FROM comments").fetchall()
    return {"items": [{"id": r[0], "task_id": r[1], "text": r[2]} for r in rows]}

@app.post("/comments", status_code=201)
def create_comment(body: CommentIn):
    init_db()
    cid = str(uuid.uuid4())
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("INSERT INTO comments (id, task_id, text) VALUES (%s, %s, %s)", (cid, body.task_id, body.text))
    return {"id": cid, "task_id": body.task_id, "text": body.text}
