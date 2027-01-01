#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DEBIAN_FRONTEND=noninteractive
if [[ -z "${DESKTOP_TOKEN:-}" ]]; then
  export DESKTOP_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
  echo "DESKTOP_TOKEN (keep private): $DESKTOP_TOKEN"
fi
apt-get update -qq
apt-get install -y -qq --no-install-recommends xvfb xfce4 xfce4-terminal dbus-x11 x11vnc xdotool firefox-esr fonts-dejavu fonts-noto-core
python -m pip install -q -r "$ROOT/backend/requirements.txt"
export DISPLAY=:1
export XDG_RUNTIME_DIR=/tmp/runtime-ubuntu-desktop
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
Xvfb :1 -screen 0 1280x720x24 -ac +extension RANDR >/tmp/ubuntu-xvfb.log 2>&1 &
sleep 2
dbus-launch --exit-with-session startxfce4 >/tmp/ubuntu-xfce.log 2>&1 &
sleep 4
x11vnc -display :1 -forever -shared -localhost -nopw -rfbport 5900 >/tmp/ubuntu-x11vnc.log 2>&1 &
echo "Desktop started. API port 8000; authenticated WebSocket bridge port 6080."
cd "$ROOT"
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 &
API_PID=$!
python -m backend.app.ws_bridge &
WS_PID=$!
trap 'kill "$API_PID" "$WS_PID" 2>/dev/null || true' EXIT
wait
