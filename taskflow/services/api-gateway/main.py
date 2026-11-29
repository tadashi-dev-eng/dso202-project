import os
import httpx
import jwt
import redis
from fastapi import HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from _shared.base_app import create_service_app

app = create_service_app("api-gateway")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://app.taskflow.local"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

JWT_SECRET = os.getenv("JWT_SECRET", "taskflow-dev-secret-key")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
rdb = redis.from_url(REDIS_URL, decode_responses=True)

ROUTES = {
    "auth": ("http://auth-service:8000", ""),
    "users": ("http://user-service:8000", "/users"),
    "lists": ("http://list-service:8000", "/lists"),
    "tasks": ("http://task-service:8000", "/tasks"),
    "tags": ("http://tag-service:8000", "/tags"),
    "comments": ("http://comment-service:8000", "/comments"),
    "attachments": ("http://attachment-service:8000", "/attachments"),
    "reminders": ("http://reminder-service:8000", "/reminders"),
    "recurrence": ("http://recurrence-service:8000", "/recurrence"),
    "notifications": ("http://notification-service:8000", "/notifications"),
    "search": ("http://search-service:8000", "/search"),
    "analytics": ("http://analytics-service:8000", "/analytics"),
    "audit": ("http://audit-service:8000", "/audit"),
}


def check_rate_limit(client_ip: str):
    try:
        key = f"rl:{client_ip}"
        count = rdb.incr(key)
        if count == 1:
            rdb.expire(key, 60)
        if count > 300:
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
    except redis.RedisError:
        pass


@app.api_route("/{prefix}/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
@app.api_route("/{prefix}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(prefix: str, request: Request, path: str = ""):
    if prefix not in ROUTES:
        raise HTTPException(status_code=404, detail=f"Unknown route prefix: {prefix}")

    check_rate_limit(request.client.host if request.client else "unknown")

    if prefix != "auth":
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing Bearer token")
        try:
            jwt.decode(auth_header.split(" ", 1)[1], JWT_SECRET, algorithms=["HS256"])
        except jwt.PyJWTError:
            raise HTTPException(status_code=401, detail="Invalid or expired token")

    base_url, upstream_prefix = ROUTES[prefix]
    target_url = f"{base_url}{upstream_prefix}" + (f"/{path}" if path else "")
    body = await request.body()
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.request(
            method=request.method,
            url=target_url,
            params=request.query_params,
            content=body,
            headers={"Content-Type": request.headers.get("Content-Type", "application/json")},
        )
    return Response(content=resp.content, status_code=resp.status_code, media_type=resp.headers.get("content-type"))
