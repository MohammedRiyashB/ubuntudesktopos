#!/usr/bin/env bash
set -euo pipefail

: "${API_BASE_URL:?Missing Render environment variable API_BASE_URL}"
: "${WEBSOCKET_BASE_URL:?Missing Render environment variable WEBSOCKET_BASE_URL}"

python3 - <<'PY'
import json
import os
from pathlib import Path

api = os.environ["API_BASE_URL"].strip().rstrip("/")
ws = os.environ["WEBSOCKET_BASE_URL"].strip().rstrip("/")

if not api.startswith("https://"):
    raise SystemExit("API_BASE_URL must start with https://")
if not ws.startswith("wss://"):
    raise SystemExit("WEBSOCKET_BASE_URL must start with wss://")

config = {
    "apiBase": api,
    "websocketBase": ws,
    "phoneKeyboardHosts": [
        "10.97.167.58",
        "192.168.43.1",
        "192.168.232.1",
        "192.168.137.1",
        "192.168.1.1",
    ],
}

Path("config.js").write_text(
    "window.UBUNTU_DESKTOP_CONFIG = "
    + json.dumps(config, indent=2)
    + ";\n",
    encoding="utf-8",
)
print("Generated config.js from Render environment variables.")
PY
