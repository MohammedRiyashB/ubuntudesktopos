"""PIN-authenticated session API for the Kaggle desktop runtime."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import socket
import time

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

VNC_HOST = os.getenv("VNC_HOST", "127.0.0.1")
VNC_PORT = int(os.getenv("VNC_PORT", "5900"))
TOKEN = os.getenv("DESKTOP_TOKEN", "")
PIN = os.getenv("DESKTOP_PIN", "")
SESSION_SECRET = os.getenv("DESKTOP_SESSION_SECRET", TOKEN)
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")

app = FastAPI(title="UbuntuDesktopOS API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN] if FRONTEND_ORIGIN != "*" else ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

class PinRequest(BaseModel):
    pin: str = Field(min_length=4, max_length=8, pattern=r"^\d{4,8}$")

def desktop_reachable() -> bool:
    try:
        with socket.create_connection((VNC_HOST, VNC_PORT), timeout=1.5):
            return True
    except OSError:
        return False

def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def issue_session() -> str:
    payload = b64(json.dumps({"exp": int(time.time()) + 12 * 3600, "nonce": secrets.token_hex(8)}, separators=(",", ":")).encode())
    signature = b64(hmac.new(SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
    return payload + "." + signature

def verify_session(value: str) -> bool:
    try:
        payload, signature = value.split(".", 1)
        expected = b64(hmac.new(SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            return False
        decoded = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return int(decoded["exp"]) > int(time.time())
    except Exception:
        return False

@app.get("/")
def root():
    return {"name": "UbuntuDesktopOS", "status": "online"}

@app.get("/health")
def health():
    return {"status": "ok", "desktop": "ready" if desktop_reachable() else "starting"}

@app.post("/session")
def create_session(body: PinRequest):
    if not PIN or not SESSION_SECRET:
        raise HTTPException(status_code=503, detail="PIN login is not configured")
    if not hmac.compare_digest(body.pin, PIN):
        raise HTTPException(status_code=401, detail="Incorrect PIN")
    if not desktop_reachable():
        raise HTTPException(status_code=503, detail="Desktop is not ready")
    return {"status": "ready", "session_token": issue_session(), "expires_in": 43200}

@app.get("/session")
def legacy_session(authorization: str | None = Header(default=None)):
    if not TOKEN or authorization != f"Bearer {TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    if not desktop_reachable():
        raise HTTPException(status_code=503, detail="Desktop is not ready")
    return {"status": "ready", "websocket_path": "/websockify"}
