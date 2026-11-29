import os
import urllib.request
import json

API_BASE = os.getenv("API_BASE_URL", "http://api-gateway.dev.svc.cluster.local:8000")

def check_health():
    req = urllib.request.urlopen(f"{API_BASE}/healthz", timeout=5)
    assert req.status == 200, f"Unexpected status: {req.status}"
    body = json.loads(req.read().decode())
    assert body.get("status") == "ok", f"Unexpected payload: {body}"
    print("Smoke test passed:", body)

if __name__ == "__main__":
    check_health()
