#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DEBIAN_FRONTEND=noninteractive

if [[ -z "${DESKTOP_TOKEN:-}" ]]; then
  export DESKTOP_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
  echo "DESKTOP_TOKEN (keep private): $DESKTOP_TOKEN"
fi
if [[ -z "${DESKTOP_PIN:-}" ]]; then
  export DESKTOP_PIN="$(python -c 'import secrets; print(str(secrets.randbelow(900000)+100000).zfill(6))')"
  echo "DESKTOP_PIN (enter this on your TV; keep private): $DESKTOP_PIN"
fi
if [[ -z "${DESKTOP_SESSION_SECRET:-}" ]]; then
  export DESKTOP_SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
fi

apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  xvfb xfce4 xfce4-goodies xfce4-terminal dbus-x11 x11vnc xdotool \
  thunar thunar-archive-plugin file-roller mousepad \
  fonts-dejavu fonts-noto-core fonts-noto-extra fonts-liberation \
  ca-certificates curl wget unzip xdg-utils

# Install the official 64-bit Google Chrome package.
ARCH="$(dpkg --print-architecture)"
if [[ "$ARCH" == "amd64" ]]; then
  wget -q --show-progress -O /tmp/google-chrome-stable.deb \
    https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
  apt-get install -y -qq /tmp/google-chrome-stable.deb
  rm -f /tmp/google-chrome-stable.deb
else
  echo "Google Chrome stable package requires amd64; found $ARCH."
fi

DESKTOP_HOME="${HOME:-/root}"
mkdir -p "$DESKTOP_HOME/Downloads" "$DESKTOP_HOME/Documents" "$DESKTOP_HOME/Pictures"
export DISPLAY=:1
export XDG_RUNTIME_DIR=/tmp/runtime-ubuntu-desktop
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

Xvfb :1 -screen 0 1920x1080x24 -ac +extension RANDR >/tmp/ubuntu-xvfb.log 2>&1 &
sleep 2
dbus-launch --exit-with-session startxfce4 >/tmp/ubuntu-xfce.log 2>&1 &
sleep 5
xdg-settings set default-web-browser google-chrome.desktop 2>/dev/null || true

# Use a clean dark XFCE appearance and make the file manager easy to find.
xfconf-query -c xsettings -p /Net/ThemeName -s Adwaita-dark 2>/dev/null || true
xfconf-query -c xsettings -p /Net/IconThemeName -s Adwaita 2>/dev/null || true
xfconf-query -c xfwm4 -p /general/theme -s Default 2>/dev/null || true

x11vnc -display :1 -forever -shared -localhost -nopw -rfbport 5900 >/tmp/ubuntu-x11vnc.log 2>&1 &
echo "Modern XFCE desktop ready (1920x1080). Google Chrome is installed and set as default."
echo "Downloads folder: $DESKTOP_HOME/Downloads"
echo "API port 8000; authenticated WebSocket bridge port 6080."

cd "$ROOT"
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 &
API_PID=$!
python -m backend.app.ws_bridge &
WS_PID=$!
trap 'kill "$API_PID" "$WS_PID" 2>/dev/null || true' EXIT
wait
