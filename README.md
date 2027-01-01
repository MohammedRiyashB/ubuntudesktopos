# UbuntuDesktopOS

Kaggle runs the Linux desktop. Render serves the TV page. Termux runs only the local phone keyboard server.

## Architecture

- **Kaggle:** Ubuntu-based XFCE at 1366×768 (Samsung TV native resolution), Chrome Stable, x11vnc, the six-digit PIN API, PulseAudio virtual output and the VNC/audio WebSocket bridge.
- **Render:** static TV frontend at https://ubuntudesktopos.onrender.com.
- **Termux on phone:** local keyboard UI/server on port 8765, reachable only on the phone hotspot LAN. It does not host the Linux desktop and does not use the Kaggle tunnel or desktop PIN.
- **TV:** connects to phone hotspot, opens the TV frontend, enters the six-digit desktop PIN, then displays the remote Linux desktop. The TV USB mouse is passed directly through noVNC.

## Start the Kaggle desktop

Set the PIN yourself in a Kaggle cell. Use six digits and keep it private. This single `%%bash` cell starts the desktop and both tunnels in the background, then prints their new URLs:

```bash
%%bash
cd /kaggle/working
if [ ! -d ubuntudesktopos ]; then
  git clone --depth 1 https://github.com/MohammedRiyashB/ubuntudesktopos.git
fi
cd ubuntudesktopos

DESKTOP_PIN="123456" nohup bash kaggle/start.sh >/tmp/ubuntu-start.log 2>&1 &
for i in $(seq 1 300); do
  grep -q "UBUNTUDESKTOPOS BACKEND READY" /tmp/ubuntu-start.log && break
  sleep 1
done
if ! grep -q "UBUNTUDESKTOPOS BACKEND READY" /tmp/ubuntu-start.log; then
  echo "Desktop startup failed:"
  tail -n 80 /tmp/ubuntu-start.log
  exit 1
fi
tail -n 14 /tmp/ubuntu-start.log

nohup cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8000 >/tmp/ubuntu-api-tunnel.log 2>&1 &
nohup cloudflared tunnel --no-autoupdate --url http://127.0.0.1:6080 >/tmp/ubuntu-ws-tunnel.log 2>&1 &
sleep 8
echo "API URL:"
grep -Eo 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' /tmp/ubuntu-api-tunnel.log | head -n 1
echo "WEBSOCKET URL:"
grep -Eo 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' /tmp/ubuntu-ws-tunnel.log | head -n 1
```

Replace `123456` with your own PIN. The script installs Python dependencies, XFCE, Chrome Stable, x11vnc, PulseAudio and cloudflared. Chrome runs under a dedicated unprivileged desktop account, keeps its normal sandbox enabled, opens in fullscreen mode (F11 toggles it), and selects hardware acceleration only when a GPU is actually exposed by the Kaggle runtime. On CPU-only sessions it uses stable software rendering.

The desktop API checks that the VNC port is actually listening before issuing a session. The PIN endpoint rejects invalid PIN lengths and rate-limits repeated incorrect attempts. The resulting signed session token expires after 12 hours.

After Kaggle prints the two URLs, update only these two values in the Render service's **Environment** page (do not edit `config.js`):

- `API_BASE_URL` = the API HTTPS URL
- `WEBSOCKET_BASE_URL` = the WebSocket URL with `https` changed to `wss`

The Render static site must have **Root Directory** `frontend` and **Build Command** `bash build.sh` (Publish Directory remains `.`). The build script generates `config.js` from those environment variables on every deploy. Quick Tunnel URLs change when Kaggle restarts, so update the two Render variables and redeploy each time. **These two tunnels are only for the desktop/API; neither is used for the phone keyboard.**

## Start the local phone keyboard

1. Turn on the phone hotspot and connect the TV to it.
2. In Termux, run:

```bash
curl -fsSL https://raw.githubusercontent.com/MohammedRiyashB/ubuntudesktopos/main/termux/start.sh | bash
```

The command installs the Termux Python packages, starts the local keyboard server on port **8765**, and opens the K120-style keyboard page in Chrome. Turn the phone sideways and press a key to enter keyboard fullscreen.

The phone keyboard server opens an authenticated Samsung Remote WebSocket directly to the TV on port 8002. Phone key presses travel from the phone to the TV over the hotspot LAN; the Render frontend and Kaggle desktop backend are not in this keyboard path. The TV frontend does not need a second keyboard WebSocket connection.

## Use the TV

1. Open https://ubuntudesktopos.onrender.com in the TV browser.
2. Use the phone keyboard to enter the six-digit PIN and press Enter, or use the TV USB mouse to select CONNECT.
3. The Linux desktop opens in the viewer.
4. The three-dot menu has only **Fullscreen** and **Enable Sound**.

The TV PIN field accepts direct Samsung remote key input and uses `inputmode=none` to suppress the on-screen keyboard where supported. After desktop connection, the frontend explicitly calls noVNC's remote-session focus API so TV keyboard events are directed to Linux; it also restores focus after pointer interaction or returning to the browser. The USB mouse remains native noVNC input: left-click, right-click and wheel scrolling are handled by noVNC rather than a simulated pointer. Remote input is explicitly enabled (`viewOnly=false`), and viewport dragging is disabled so mouse drags remain desktop actions.

## Runtime notes

- The Kaggle session and both desktop tunnels must remain active while using the remote desktop.
- The phone and TV must remain connected to the same phone hotspot for local keyboard input.
- The phone keyboard server connects directly to the paired TV using the TV's hotspot IP. If the TV receives a different hotspot IP later, update `SAMSUNG_TV_IP` or the `TV_IP` default in `termux/keyboard_server.py`.
- If `Enable Sound` cannot capture audio, check the PulseAudio startup log at `/tmp/ubuntu-pulseaudio.log` in Kaggle.
- A CPU-only Kaggle session can handle browsing and lightweight/2D games, but it cannot provide high-end 3D gaming performance without an actual GPU runtime. Remote desktop performance also depends on the Kaggle session and network path; instant/zero-latency streaming cannot be guaranteed.
