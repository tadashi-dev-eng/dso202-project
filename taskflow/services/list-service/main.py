from uuid import uuid4
from pydantic import BaseModel
from _shared.base_app import create_service_app

app = create_service_app("list-service")
LISTS = [{"id": "l-1", "title": "DSO202 Kubernetes Project", "owner_id": "u-1001"}]


class ListCreate(BaseModel):
    title: str
    owner_id: str = "u-1001"


@app.get("/lists")
def get_lists():
    return {"items": LISTS}


@app.post("/lists", status_code=201)
def create_list(item: ListCreate):
    record = {"id": f"l-{uuid4().hex[:6]}", "title": item.title, "owner_id": item.owner_id}
    LISTS.append(record)
    return record
