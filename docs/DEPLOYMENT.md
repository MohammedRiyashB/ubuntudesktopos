# Deployment

## Kaggle CPU runtime
The startup script installs XFCE inside the notebook's Linux container. It does not boot a full Ubuntu virtual machine. Kaggle may restrict packages, networking, background processes and session duration.

Run from a notebook cell:
```bash
bash kaggle/start.sh
```

Ports:
- API: TCP 8000
- Authenticated VNC WebSocket bridge: TCP 6080
- Local VNC: TCP 5900 (x11vnc binds to localhost)

Create HTTPS tunnel endpoints for ports 8000 and 6080 with a tunnel provider you trust. Configure `frontend/config.js`:
- `apiBase`: HTTPS URL mapped to port 8000
- `websocketBase`: WSS URL mapped to port 6080
- Enter the token printed by Kaggle when the browser prompts you to connect (it is not stored in config.js)

The token is a bearer credential. Anyone who obtains it can control the desktop. Never commit it or share notebook output containing it. Do not expose port 5900 directly.

## Render
Create a Render Static Site from this repository:
- Root directory: `frontend`
- Build command: blank
- Publish directory: `.`

The frontend is plain HTML/CSS/JS and uses no build step. After updating config.js with the current tunnel URLs, redeploy. Enter the session token in the browser prompt. Kaggle tunnel addresses and tokens change between sessions, so this is a manual prototype workflow.

## Troubleshooting
- Desktop not ready: inspect `/tmp/ubuntu-xvfb.log`, `/tmp/ubuntu-xfce.log`, and `/tmp/ubuntu-x11vnc.log`.
- API says starting: verify Xvfb and x11vnc are running on display `:1`.
- WebSocket fails: ensure WSS tunnel targets port 6080 and preserves the query string.
- Slow/choppy: reduce Xvfb resolution in start.sh to 1024x576. CPU-only encoding and network latency are fundamental limits.

## Limitations
Kaggle sessions are ephemeral and quota-limited. CPU-only desktop streaming is not suitable for demanding 3D gaming. This prototype cannot promise 0 ms latency, console-grade performance, or 24/7 uptime. For a persistent desktop, use a dedicated VPS or physical Linux host.
