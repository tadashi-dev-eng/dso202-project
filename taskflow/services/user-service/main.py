from _shared.base_app import create_service_app

app = create_service_app("user-service")
PROFILES = {"u-1001": {"user_id": "u-1001", "name": "Demo User", "email": "demo@taskflow.local", "theme": "dark"}}


@app.get("/users/{user_id}")
def get_user(user_id: str):
    return PROFILES.get(user_id, {"user_id": user_id, "name": "TaskFlow Member", "theme": "light"})
