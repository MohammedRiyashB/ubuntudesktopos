#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DEBIAN_FRONTEND=noninteractive

# The user chooses the desktop PIN; the Termux keyboard has no PIN.
if [[ ! "${DESKTOP_PIN:-}" =~ ^[0-9]{6}$ ]]; then
  echo "ERROR: DESKTOP_PIN must be exactly six digits."
  echo 'Run: DESKTOP_PIN="YOUR6DIGITPIN" bash kaggle/start.sh'
  exit 1
fi

if [[ -z "${DESKTOP_SESSION_SECRET:-}" ]]; then
  export DESKTOP_SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
fi
export AUDIO_DEVICE="${AUDIO_DEVICE:-RemoteDesktop.monitor}"
DESKTOP_WIDTH="${DESKTOP_WIDTH:-1366}"
DESKTOP_HEIGHT="${DESKTOP_HEIGHT:-768}"
if [[ ! "$DESKTOP_WIDTH" =~ ^[0-9]+$ || ! "$DESKTOP_HEIGHT" =~ ^[0-9]+$ ]]; then
  echo "ERROR: DESKTOP_WIDTH and DESKTOP_HEIGHT must be numeric."
  exit 1
fi

apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  xvfb xfce4 xfce4-goodies xfce4-terminal dbus-x11 x11vnc xdotool x11-xserver-utils \
  thunar thunar-archive-plugin file-roller mousepad \
  fonts-dejavu fonts-noto-core fonts-noto-extra fonts-noto-color-emoji fonts-liberation \
  ca-certificates curl wget unzip git papirus-icon-theme xdg-utils pulseaudio pulseaudio-utils

# Ensure the Python API and WebSocket bridge dependencies exist in a fresh Kaggle session.
python -m pip install --quiet --disable-pip-version-check -r "$ROOT/backend/requirements.txt"

# Install Cloudflare Tunnel client for the two Kaggle desktop endpoints.
if ! command -v cloudflared >/dev/null 2>&1; then
  case "$(uname -m)" in
    x86_64|amd64) CLOUDFLARED_ASSET="cloudflared-linux-amd64" ;;
    aarch64|arm64) CLOUDFLARED_ASSET="cloudflared-linux-arm64" ;;
    *) echo "Unsupported architecture for cloudflared: $(uname -m)"; exit 1 ;;
  esac
  curl -fsSL "https://github.com/cloudflare/cloudflared/releases/latest/download/$CLOUDFLARED_ASSET" -o /usr/local/bin/cloudflared
  chmod 755 /usr/local/bin/cloudflared
fi

# Google Chrome Stable (64-bit Kaggle CPU images are amd64).
ARCH="$(dpkg --print-architecture)"
if [[ "$ARCH" == "amd64" && ! -x /usr/bin/google-chrome-stable ]]; then
  wget -q -O /tmp/google-chrome-stable.deb \
    https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
  apt-get install -y -qq /tmp/google-chrome-stable.deb
  rm -f /tmp/google-chrome-stable.deb
elif [[ "$ARCH" != "amd64" ]]; then
  echo "NOTICE: Google Chrome Stable requires amd64; this runtime is $ARCH."
else
  echo "Google Chrome Stable is already installed; skipping package download."
fi

DESKTOP_HOME="${HOME:-/root}"
mkdir -p "$DESKTOP_HOME/Downloads" "$DESKTOP_HOME/Documents" "$DESKTOP_HOME/Pictures" "$DESKTOP_HOME/Desktop" "$DESKTOP_HOME/.local/share/applications"
export DISPLAY=:1
export XDG_RUNTIME_DIR=/tmp/runtime-ubuntu-desktop
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

# Virtual PulseAudio sink; its monitor is streamed only when Enable Sound is selected on TV.
install -d -m 755 -o pulse -g pulse /run/pulse
pulseaudio --system --disallow-exit --exit-idle-time=-1 --daemonize=yes \
  --log-target=file:/tmp/ubuntu-pulseaudio.log >/dev/null 2>&1 || true
export PULSE_SERVER=unix:/run/pulse/native
export PULSE_COOKIE=/var/run/pulse/.config-cookie
PULSE_READY=0
for _ in $(seq 1 15); do
  if pactl info >/dev/null 2>&1; then PULSE_READY=1; break; fi
  sleep 1
done
if [[ "$PULSE_READY" == "1" ]]; then
  if ! pactl list short sinks 2>/dev/null | awk '{print $2}' | grep -qx "RemoteDesktop"; then
    if ! pactl load-module module-null-sink sink_name=RemoteDesktop sink_properties=device.description=RemoteDesktop >/dev/null 2>&1; then
      PULSE_READY=0
    fi
  fi
  if [[ "$PULSE_READY" == "1" ]] && pactl set-default-sink RemoteDesktop >/dev/null 2>&1; then
    export PULSE_SINK=RemoteDesktop
    echo "Virtual audio output ready: RemoteDesktop"
  else
    PULSE_READY=0
  fi
fi
if [[ "$PULSE_READY" != "1" ]]; then
  echo "WARNING: PulseAudio virtual output unavailable. Desktop video and mouse will work; Enable Sound will be unavailable."
fi

# Match the Samsung TV's native 1366x768 panel to avoid unnecessary scaling and reduce CPU/network load.
# The VNC port remains bound to localhost only.
Xvfb :1 -screen 0 "${DESKTOP_WIDTH}x${DESKTOP_HEIGHT}x24" -dpi 96 -ac -nolisten tcp +extension RANDR >/tmp/ubuntu-xvfb.log 2>&1 &
XVFB_PID=$!
sleep 2
xset s off >/dev/null 2>&1 || true
xset s noblank >/dev/null 2>&1 || true
xset -dpms >/dev/null 2>&1 || true

dbus-launch --exit-with-session startxfce4 >/tmp/ubuntu-xfce.log 2>&1 &
XFCE_PID=$!
sleep 7

# Windows 10-style XFCE theme (Linux remains the host OS).
if [[ ! -d /usr/share/themes/Windows-10-Dark ]]; then
  rm -rf /tmp/Windows-10-Dark
  if git clone --depth 1 https://github.com/B00merang-Project/Windows-10-Dark.git /tmp/Windows-10-Dark >/dev/null 2>&1; then
    install -d /usr/share/themes/Windows-10-Dark
    cp -a /tmp/Windows-10-Dark/. /usr/share/themes/Windows-10-Dark/
  else
    echo "WARNING: Windows 10 theme download failed; keeping default XFCE theme."
  fi
fi
if [[ -d /usr/share/themes/Windows-10-Dark ]]; then
  xfconf-query -c xsettings -p /Net/ThemeName -s Windows-10-Dark 2>/dev/null || true
  xfconf-query -c xfwm4 -p /general/theme -s Windows-10-Dark 2>/dev/null || true
fi
xfconf-query -c xsettings -p /Net/IconThemeName -s Papirus-Dark 2>/dev/null || true

# Run Chrome as an unprivileged desktop user: this keeps Chrome's sandbox enabled
# and removes the --no-sandbox warning shown in the TV screenshot.
if [[ -x /usr/bin/google-chrome-stable ]]; then
  CHROME_USER="desktop"
  CHROME_HOME="/home/$CHROME_USER"
  if ! id "$CHROME_USER" >/dev/null 2>&1; then
    useradd --create-home --shell /bin/bash "$CHROME_USER"
  fi
  install -d -o "$CHROME_USER" -g "$CHROME_USER" \
    "$CHROME_HOME/Downloads" "$CHROME_HOME/Documents" "$CHROME_HOME/Pictures" \
    "$CHROME_HOME/.config/google-chrome" "$CHROME_HOME/.local/share/applications"
  if getent group pulse >/dev/null 2>&1; then
    usermod -aG pulse "$CHROME_USER" || true
    if [[ -f /var/run/pulse/.config-cookie ]]; then
      chgrp pulse /var/run/pulse/.config-cookie || true
      chmod 640 /var/run/pulse/.config-cookie || true
    fi
  fi
  install -d -m 700 -o "$CHROME_USER" -g "$CHROME_USER" /tmp/runtime-desktop

  cat > /usr/local/bin/ubuntudesktop-chrome <<'CHROME'
#!/usr/bin/env bash
set -Eeuo pipefail
CHROME_USER="desktop"
CHROME_HOME="/home/$CHROME_USER"
# Prefer real GPU acceleration when Kaggle exposes a GPU; otherwise use the
# stable software path that avoids the colored Xvfb/VNC artifacts.
CHROME_GPU_ARGS=(--disable-gpu --disable-gpu-compositing)
if [[ -c /dev/dri/renderD128 || -c /dev/nvidia0 ]] || {
  command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L 2>/dev/null | grep -q 'GPU ';
}; then
  CHROME_GPU_ARGS=(--ignore-gpu-blocklist)
fi
exec runuser -u "$CHROME_USER" -- env \
  -u DBUS_SESSION_BUS_ADDRESS \
  HOME="$CHROME_HOME" USER="$CHROME_USER" LOGNAME="$CHROME_USER" \
  DISPLAY="${DISPLAY:-:1}" XDG_RUNTIME_DIR=/tmp/runtime-desktop \
  PULSE_SERVER=unix:/run/pulse/native PULSE_SINK=RemoteDesktop \
  PULSE_COOKIE=/var/run/pulse/.config-cookie \
  /usr/bin/google-chrome-stable \
  --user-data-dir="$CHROME_HOME/.config/google-chrome" \
  --start-maximized --start-fullscreen --disable-dev-shm-usage \
  "${CHROME_GPU_ARGS[@]}" \
  --no-first-run --no-default-browser-check "$@"
CHROME
  chmod 755 /usr/local/bin/ubuntudesktop-chrome

  cat > "$DESKTOP_HOME/.local/share/applications/google-chrome.desktop" <<'DESKTOP'
[Desktop Entry]
Version=1.0
Type=Application
Name=Google Chrome
Comment=Fullscreen, CPU-optimized Chrome browser
Exec=/usr/local/bin/ubuntudesktop-chrome %U
Icon=google-chrome
Terminal=false
Categories=Network;WebBrowser;
StartupNotify=true
DESKTOP
  cp "$DESKTOP_HOME/.local/share/applications/google-chrome.desktop" "$DESKTOP_HOME/Desktop/Google Chrome.desktop"
  chmod +x "$DESKTOP_HOME/Desktop/Google Chrome.desktop"
  xdg-settings set default-web-browser google-chrome.desktop 2>/dev/null || true
fi

# x11vnc forwards the actual USB mouse buttons and wheel events through VNC.
# Keep the XDamage update path enabled for cleaner, lower-overhead screen updates.
x11vnc -display :1 -forever -shared -localhost -nopw -rfbport 5900 \
  -wait 8 -defer 8 -threads -repeat >/tmp/ubuntu-x11vnc.log 2>&1 &
VNC_PID=$!

cd "$ROOT"
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --no-access-log &
API_PID=$!
python -m backend.app.ws_bridge &
WS_PID=$!

cleanup() {
  kill "$WS_PID" "$API_PID" "$VNC_PID" "$XFCE_PID" "$XVFB_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

READY=0
for _ in $(seq 1 45); do
  if curl -fsS http://127.0.0.1:8000/health >/tmp/ubuntu-health.json 2>/dev/null && \
     grep -q '"desktop":"ready"' /tmp/ubuntu-health.json && \
     python -c 'import socket; s=socket.create_connection(("127.0.0.1", 6080), 1); s.close()' 2>/dev/null; then
    READY=1
    break
  fi
  sleep 1
done

if [[ "$READY" != "1" ]]; then
  echo "ERROR: Desktop/API/WebSocket did not become ready."
  echo "--- health ---"
  cat /tmp/ubuntu-health.json 2>/dev/null || true
  echo "--- Xvfb ---"
  tail -n 30 /tmp/ubuntu-xvfb.log 2>/dev/null || true
  echo "--- XFCE ---"
  tail -n 40 /tmp/ubuntu-xfce.log 2>/dev/null || true
  echo "--- x11vnc ---"
  tail -n 30 /tmp/ubuntu-x11vnc.log 2>/dev/null || true
  echo "--- API ---"
  kill "$WS_PID" "$API_PID" "$VNC_PID" "$XFCE_PID" "$XVFB_PID" 2>/dev/null || true
  exit 1
fi

echo
echo "UBUNTUDESKTOPOS BACKEND READY"
cat /tmp/ubuntu-health.json
echo "PIN: configured (not printed)"
echo "Desktop: XFCE ${DESKTOP_WIDTH}x${DESKTOP_HEIGHT} | VNC localhost:5900"
echo "Chrome: maximized, sandbox enabled, GPU artifacts mitigated"
echo "API: http://127.0.0.1:8000 | WebSocket bridge: port 6080"
echo "Downloads: $DESKTOP_HOME/Downloads"
echo "Keep this Kaggle session running."
wait
