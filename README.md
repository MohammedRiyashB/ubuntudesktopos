# UbuntuDesktopOS

A browser-accessible Ubuntu XFCE desktop prototype.

**Architecture**
- **Frontend:** static web app on Render.
- **Desktop runtime:** temporary Kaggle CPU notebook session.
- **Desktop:** XFCE on Xvfb, exposed through a WebSocket-to-VNC bridge.
- **Viewer:** noVNC in the browser.

> This is a remote Linux desktop prototype, not a bootable Ubuntu VM or a replacement for Android/TV firmware. Kaggle sessions are temporary and may stop at any time. CPU-only rendering and encoding will limit responsiveness; this cannot promise 0 ms latency, console-grade gaming, or 24/7 uptime.

## Repository layout

- `frontend/` — responsive browser desktop viewer.
- `backend/` — FastAPI health/control API and authenticated WebSocket bridge.
- `kaggle/` — notebook setup and startup script for Kaggle CPU.
- `docs/` — deployment and security notes.

## 1. Deploy the frontend to Render

Create a **Static Site** from this public repository:
- Root directory: `frontend`
- Build command: leave empty
- Publish directory: `.`

Add the environment setting in `frontend/config.js` (or edit the file before deploy) to point to your currently running Kaggle backend's public HTTPS tunnel URL. The URL is temporary and changes when the Kaggle session restarts.

## 2. Start the desktop in Kaggle

1. Create a Kaggle Notebook with **CPU** accelerator.
2. Add this repository as notebook input, or clone it in a cell.
3. Run `kaggle/start.sh` from a notebook cell:
   ```bash
   bash kaggle/start.sh
   ```
4. Copy the API and WebSocket tunnel URLs into the frontend configuration. The browser will prompt for the private session token; do not commit it.
5. Keep the notebook session running while using the desktop.

Kaggle does not provide a permanent public server. You must create a secure tunnel using a provider/account you trust. Do not expose the desktop bridge to the public internet without access control.

## 3. Local development

Python 3.10+:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
export DESKTOP_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

The API reports whether the VNC desktop is reachable. The WebSocket bridge listens on port 6080 and requires the same bearer token in the `?token=` query parameter. The frontend asks for this token at connection time and does not save it in the repository.

## Security

- Use a long random token; never commit it.
- Use HTTPS/WSS tunnels only.
- Restrict tunnel access where possible.
- Stop the Kaggle session when finished.
- This prototype is intended for one trusted user, not multi-user hosting.
- Never paste API keys or tunnel credentials into public notebook output.

## Current limitations

- Kaggle sessions are ephemeral and subject to quotas and idle/session limits.
- CPU-only desktop rendering is not suitable for demanding 3D games.
- Remote desktop latency depends on network path, frame rate, encoding, and device/browser.
- The frontend needs a reachable API URL and WebSocket URL; it cannot discover a Kaggle tunnel automatically.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
