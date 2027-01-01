"""Authenticated WebSocket-to-TCP bridge for the VNC server."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
import time
import urllib.parse

import websockets

TOKEN = os.environ.get("DESKTOP_TOKEN", "")
SESSION_SECRET = os.environ.get("DESKTOP_SESSION_SECRET", TOKEN)
VNC_HOST = os.environ.get("VNC_HOST", "127.0.0.1")
VNC_PORT = int(os.environ.get("VNC_PORT", "5900"))
HOST = os.environ.get("WS_HOST", "0.0.0.0")
PORT = int(os.environ.get("WS_PORT", "6080"))

def valid_session(value: str) -> bool:
    try:
        payload, signature = value.split(".", 1)
        expected = base64.urlsafe_b64encode(
            hmac.new(SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).digest()
        ).rstrip(b"=").decode("ascii")
        if not hmac.compare_digest(signature, expected):
            return False
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        return int(json.loads(raw)["exp"]) > int(time.time())
    except Exception:
        return bool(TOKEN) and hmac.compare_digest(value, TOKEN)

async def bridge(ws):
    path = getattr(ws, "path", None) or ws.request.path
    query = urllib.parse.parse_qs(urllib.parse.urlparse(path).query)
    supplied = query.get("token", [""])[0]
    if not SESSION_SECRET or not valid_session(supplied):
        await ws.close(code=1008, reason="Unauthorized or expired session")
        return

    try:
        reader, writer = await asyncio.open_connection(VNC_HOST, VNC_PORT)
    except OSError:
        await ws.close(code=1011, reason="Desktop unavailable")
        return

    async def browser_to_vnc():
        try:
            async for message in ws:
                writer.write(message.encode("utf-8") if isinstance(message, str) else message)
                await writer.drain()
        finally:
            writer.close()

    async def vnc_to_browser():
        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    break
                await ws.send(data)
        finally:
            await ws.close()

    tasks = [asyncio.create_task(browser_to_vnc()), asyncio.create_task(vnc_to_browser())]
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    for task in done:
        try:
            await task
        except Exception:
            pass

async def main():
    if not SESSION_SECRET:
        raise RuntimeError("Set DESKTOP_SESSION_SECRET before starting the WebSocket bridge")
    async with websockets.serve(bridge, HOST, PORT, max_size=None, ping_interval=20):
        print(f"Authenticated VNC WebSocket bridge listening on {HOST}:{PORT}")
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
