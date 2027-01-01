#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DEBIAN_FRONTEND=noninteractive

# Set this yourself in the Kaggle cell before running this script.
if [[ ! "${DESKTOP_PIN:-}" =~ ^[0-9]{6}$ ]]; then
  echo "ERROR: Set DESKTOP_PIN to your own six digits first."
  echo 'Example: DESKTOP_PIN="123456" bash kaggle/start.sh'
  exit 1
fi

if [[ -z "${DESKTOP_SESSION_SECRET:-}" ]]; then
  export DESKTOP_SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
fi
export AUDIO_DEVICE="${AUDIO_DEVICE:-RemoteDesktop.monitor}"

apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  xvfb xfce4 xfce4-goodies xfce4-terminal dbus-x11 x11vnc xdotool \
  thunar thunar-archive-plugin file-roller mousepad \
  fonts-dejavu fonts-noto-core fonts-noto-extra fonts-liberation \
  ca-certificates curl wget unzip xdg-utils pulseaudio pulseaudio-utils

# Install official Google Chrome Stable on amd64 Kaggle runtimes.
ARCH="$(dpkg --print-architecture)"
if [[ "$ARCH" == "amd64" ]]; then
  wget -q -O /tmp/google-chrome-stable.deb \
    https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
  apt-get install -y -qq /tmp/google-chrome-stable.deb
  rm -f /tmp/google-chrome-stable.deb
else
  echo "Chrome Stable is not available for this runtime architecture ($ARCH); keeping Firefox/desktop tools."
fi

DESKTOP_HOME="${HOME:-/root}"
mkdir -p "$DESKTOP_HOME/Downloads" "$DESKTOP_HOME/Documents" "$DESKTOP_HOME/Pictures"
export DISPLAY=:1
export XDG_RUNTIME_DIR=/tmp/runtime-ubuntu-desktop
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

# Create a virtual audio output so Linux applications have a sound device.
mkdir -p /run/pulse
pulseaudio --system --disallow-exit --exit-idle-time=-1 --daemonize=yes >/tmp/ubuntu-pulseaudio.log 2>&1 || true
export PULSE_SERVER=unix:/run/pulse/native
for _ in $(seq 1 10); do
  if pactl info >/dev/null 2>&1; then break; fi
  sleep 1
done
pactl load-module module-null-sink sink_name=RemoteDesktop sink_properties=device.description=RemoteDesktop >/dev/null 2>&1 || true
pactl set-default-sink RemoteDesktop >/dev/null 2>&1 || true
export PULSE_SINK=RemoteDesktop

Xvfb :1 -screen 0 1920x1080x24 -ac +extension RANDR >/tmp/ubuntu-xvfb.log 2>&1 &
sleep 2
dbus-launch --exit-with-session startxfce4 >/tmp/ubuntu-xfce.log 2>&1 &
sleep 5

# Desktop appearance and familiar folders.
xfconf-query -c xsettings -p /Net/ThemeName -s Adwaita-dark 2>/dev/null || true
xfconf-query -c xsettings -p /Net/IconThemeName -s Adwaita 2>/dev/null || true
xfconf-query -c xfwm4 -p /general/theme -s Default 2>/dev/null || true
xdg-settings set default-web-browser google-chrome.desktop 2>/dev/null || true

x11vnc -display :1 -forever -shared -localhost -nopw -rfbport 5900 >/tmp/ubuntu-x11vnc.log 2>&1 &
echo "Desktop ready: XFCE 1920x1080 + Chrome Stable (amd64) + virtual audio output."
echo "Your six-digit PIN is configured. Do not publish it."
echo "Downloads folder: $DESKTOP_HOME/Downloads"
echo "API: 8000 | authenticated desktop/audio WebSocket: 6080"

cd "$ROOT"
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 &
API_PID=$!
python -m backend.app.ws_bridge &
WS_PID=$!
trap 'kill "$API_PID" "$WS_PID" 2>/dev/null || true' EXIT
wait
