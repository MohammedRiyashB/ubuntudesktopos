# UbuntuDesktopOS

A fullscreen Linux desktop streamed to a TV, with a local phone keyboard.

## Architecture

- **Kaggle CPU session:** runs Ubuntu-based XFCE, Google Chrome Stable, x11vnc, the PIN API, and the authenticated WebSocket/audio bridge.
- **Render Static Site:** serves the TV frontend at https://ubuntudesktopos.onrender.com.
- **Phone + Termux:** runs a local keyboard server on the phone hotspot and opens a full-size K120-style touchscreen keyboard in Chrome.
- **TV:** opens the Render frontend, enters the six-digit PIN, displays only the remote Linux desktop, and uses a USB mouse for left-click, right-click, and scroll through noVNC.

The phone keyboard connects locally over the hotspot. It is not a Linux desktop and does not host the desktop runtime.

## Start the desktop in Kaggle

Set your own six-digit PIN in the Kaggle cell. Do not commit the PIN to GitHub.

```bash
DESKTOP_PIN="123456" bash kaggle/start.sh
```

Replace 123456 with your own six digits. The script rejects missing or invalid PINs. It starts the 1920×1080 XFCE desktop, Chrome Stable on amd64, and a virtual PulseAudio output for desktop audio.

Start one Cloudflare Quick Tunnel for each Kaggle port (in separate notebook cells):

```bash
cloudflared tunnel --url http://127.0.0.1:8000
```

```bash
cloudflared tunnel --url http://127.0.0.1:6080
```

Use the first tunnel's HTTPS URL as `apiBase` and the second tunnel's WSS URL as `websocketBase` in `frontend/config.js`.

When Quick Tunnel URLs change, update `frontend/config.js` with the new API HTTPS URL and WebSocket WSS URL. The phone hotspot address is normally `192.168.43.1`; update `phoneKeyboardHost` in the same config file only when the IP printed by Termux is different. Render automatically deploys frontend commits from `main`.

## Start the phone keyboard

1. Enable the phone hotspot and connect the TV to it.
2. Open Termux and run:

```bash
curl -fsSL https://raw.githubusercontent.com/MohammedRiyashB/ubuntudesktopos/main/termux/start.sh | bash
```

The script installs the Termux dependencies, starts the local server on port **8765**, and opens the keyboard page in Chrome. Rotate the phone to landscape. Tap a key once to enter fullscreen. The keyboard has QWERTY, function keys, navigation, modifiers, arrow keys, and a numeric keypad; it includes key-click sound and haptic feedback.

Keep Termux running while using the keyboard. The TV frontend connects to the phone keyboard as soon as the TV page opens. Use the K120-style digit keys to enter the six-digit PIN before the desktop connects; after connection, the same keys control Linux.

## TV controls

1. Open https://ubuntudesktopos.onrender.com on the TV.
2. Enter the same six-digit PIN configured in Kaggle.
3. The remote desktop opens fullscreen.
4. The three-dot menu contains only **Fullscreen** and **Enable Sound**.

The USB mouse is handled directly by noVNC. Its pointer events carry left-click, right-click, and wheel scrolling to the Linux desktop; the frontend does not replace the mouse with a simulated pointer.

## Security and limitations

- Use a private six-digit PIN. Failed PIN attempts are rate-limited.
- Session tokens are signed by a per-session secret and expire after 12 hours.
- Keep the Kaggle notebook and its tunnels running. Kaggle sessions and Quick Tunnel URLs are temporary.
- The TV and phone must share the phone hotspot for the local keyboard relay.
- Browsers may ask permission before a secure webpage can open a local WebSocket. Allow local-network access when prompted.
- CPU-only remote desktop performance depends on the Kaggle session and network path; this is not a native TV operating system or a console-grade gaming VM.
