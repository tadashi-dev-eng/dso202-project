import os, io, uuid
from minio import Minio
from pydantic import BaseModel
from _shared.base_app import create_service_app

app = create_service_app("attachment-service")
S3_ENDPOINT = os.getenv("MINIO_ENDPOINT", "minio:9000")
S3_KEY = os.getenv("MINIO_ROOT_USER", "taskflow-minio")
S3_SECRET = os.getenv("MINIO_ROOT_PASSWORD", "taskflow-minio-password")
BUCKET = "taskflow-attachments"

def get_s3():
    client = Minio(S3_ENDPOINT, access_key=S3_KEY, secret_key=S3_SECRET, secure=False)
    if not client.bucket_exists(BUCKET):
        client.make_bucket(BUCKET)
    return client

class AttachmentIn(BaseModel):
    task_id: str
    filename: str
    content: str = "sample-attachment-data"

@app.get("/attachments")
def list_attachments():
    client = get_s3()
    objs = [o.object_name for o in client.list_objects(BUCKET, recursive=True)]
    return {"bucket": BUCKET, "items": objs}

@app.post("/attachments", status_code=201)
def upload_attachment(body: AttachmentIn):
    client = get_s3()
    obj_name = f"{body.task_id}/{uuid.uuid4()}-{body.filename}"
    raw = body.content.encode()
    client.put_object(BUCKET, obj_name, io.BytesIO(raw), len(raw))
    return {"bucket": BUCKET, "object": obj_name, "size": len(raw)}
