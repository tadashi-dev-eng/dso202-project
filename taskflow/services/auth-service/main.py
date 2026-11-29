import os
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import HTTPException
from pydantic import BaseModel
from _shared.base_app import create_service_app

app = create_service_app("auth-service")
JWT_SECRET = os.getenv("JWT_SECRET", "taskflow-dev-secret-key")
USERS = {"demo@taskflow.local": {"password": "password123", "user_id": "u-1001", "name": "Demo User"}}


class LoginRequest(BaseModel):
    email: str
    password: str


@app.post("/login")
def login(req: LoginRequest):
    user = USERS.get(req.email)
    if not user or user["password"] != req.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    payload = {
        "sub": user["user_id"],
        "email": req.email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=8),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer", "user_id": user["user_id"]}
