"""Small status API for the Kaggle-hosted desktop runtime."""
from __future__ import annotations

import os
import socket
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware

VNC_HOST = os.getenv("VNC_HOST", "127.0.0.1")
VNC_PORT = int(os.getenv("VNC_PORT", "5900"))
TOKEN = os.getenv("DESKTOP_TOKEN", "")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")

app = FastAPI(title="UbuntuDesktopOS API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN] if FRONTEND_ORIGIN != "*" else ["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Authorization", "Content-Type"],
)

def desktop_reachable() -> bool:
    try:
        with socket.create_connection((VNC_HOST, VNC_PORT), timeout=1.5):
            return True
    except OSError:
        return False

@app.get("/")
def root():
    return {"name": "UbuntuDesktopOS", "status": "online", "docs": "/docs"}

@app.get("/health")
def health():
    return {
        "status": "ok",
        "desktop": "ready" if desktop_reachable() else "starting",
        "vnc_host": VNC_HOST,
        "vnc_port": VNC_PORT,
    }

@app.get("/session")
def session(authorization: str | None = Header(default=None)):
    if not TOKEN:
        raise HTTPException(status_code=503, detail="DESKTOP_TOKEN is not configured")
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    if not desktop_reachable():
        raise HTTPException(status_code=503, detail="Desktop is not ready")
    return {"status": "ready", "websocket_path": "/websockify"}
