"""Six-digit PIN API for the Kaggle-hosted desktop."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import socket
import time
from typing import Dict, Tuple

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

VNC_HOST = os.getenv("VNC_HOST", "127.0.0.1")
VNC_PORT = int(os.getenv("VNC_PORT", "5900"))
PIN = os.getenv("DESKTOP_PIN", "")
SESSION_SECRET = os.getenv("DESKTOP_SESSION_SECRET", "")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")
SESSION_TTL_SECONDS = 12 * 60 * 60

app = FastAPI(title="UbuntuDesktopOS API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN] if FRONTEND_ORIGIN != "*" else ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

class PinRequest(BaseModel):
    pin: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")

# Per-client failed PIN throttling. A client is temporarily blocked after five failures.
_FAILED: Dict[str, Tuple[int, float, float]] = {}
MAX_FAILURES = 5
WINDOW_SECONDS = 60
BLOCK_SECONDS = 90

def desktop_reachable() -> bool:
    try:
        with socket.create_connection((VNC_HOST, VNC_PORT), timeout=1.5):
            return True
    except OSError:
        return False

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def issue_session() -> str:
    payload = _b64(json.dumps({
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
        "nonce": secrets.token_hex(16),
    }, separators=(",", ":")).encode())
    signature = _b64(hmac.new(SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
    return payload + "." + signature

@app.get("/")
def root():
    return {"name": "UbuntuDesktopOS", "status": "online"}

@app.get("/health")
def health():
    return {"status": "ok", "desktop": "ready" if desktop_reachable() else "starting"}

@app.post("/session")
def create_session(body: PinRequest, request: Request):
    if not PIN or not SESSION_SECRET:
        raise HTTPException(status_code=503, detail="Desktop PIN is not configured in the Kaggle backend.")
    if not __import__("re").fullmatch(r"\d{6}", PIN):
        raise HTTPException(status_code=503, detail="Backend DESKTOP_PIN must contain exactly six digits.")

    client = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts, window_start, blocked_until = _FAILED.get(client, (0, now, 0.0))
    if blocked_until > now:
        retry = max(1, int(blocked_until - now))
        raise HTTPException(status_code=429, detail=f"Too many incorrect PIN attempts. Try again in {retry} seconds.")
    if now - window_start > WINDOW_SECONDS:
        attempts, window_start = 0, now

    if not hmac.compare_digest(body.pin, PIN):
        attempts += 1
        block = now + BLOCK_SECONDS if attempts >= MAX_FAILURES else 0.0
        _FAILED[client] = (attempts, window_start, block)
        raise HTTPException(status_code=401, detail="Incorrect desktop PIN.")
    _FAILED.pop(client, None)

    if not desktop_reachable():
        raise HTTPException(status_code=503, detail="Linux desktop is still starting. Try again shortly.")
    return {
        "status": "ready",
        "session_token": issue_session(),
        "expires_in": SESSION_TTL_SECONDS,
    }
