"""Authenticated noVNC TCP bridge and desktop-audio WebSocket stream."""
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

SESSION_SECRET = os.environ.get("DESKTOP_SESSION_SECRET", "")
VNC_HOST = os.environ.get("VNC_HOST", "127.0.0.1")
VNC_PORT = int(os.environ.get("VNC_PORT", "5900"))
HOST = os.environ.get("WS_HOST", "0.0.0.0")
PORT = int(os.environ.get("WS_PORT", "6080"))
AUDIO_DEVICE = os.environ.get("AUDIO_DEVICE", "RemoteDesktop.monitor")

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
        return False

async def audio_bridge(ws):
    """Send 48 kHz, stereo, signed 16-bit PCM from the PulseAudio monitor."""
    try:
        process = await asyncio.create_subprocess_exec(
            "parec",
            "--device", AUDIO_DEVICE,
            "--format=s16le",
            "--rate=48000",
            "--channels=2",
            "--raw",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except (FileNotFoundError, OSError):
        await ws.close(code=1011, reason="PulseAudio capture is unavailable")
        return

    try:
        assert process.stdout is not None
        pending = bytearray()
        while True:
            chunk = await process.stdout.read(3840)
            if not chunk:
                break
            pending.extend(chunk)
            # Stereo s16le samples are four-byte frames; preserve frame alignment.
            usable = len(pending) - (len(pending) % 4)
            if usable:
                await ws.send(bytes(pending[:usable]))
                del pending[:usable]
        if pending:
            await ws.send(bytes(pending))
    except websockets.ConnectionClosed:
        pass
    finally:
        if process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=2)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()

async def vnc_bridge(ws):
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
            try:
                await writer.wait_closed()
            except Exception:
                pass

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

async def bridge(ws):
    path = getattr(ws, "path", None) or ws.request.path
    query = urllib.parse.parse_qs(urllib.parse.urlparse(path).query)
    token = query.get("token", [""])[0]
    if not SESSION_SECRET or not valid_session(token):
        await ws.close(code=1008, reason="Invalid or expired desktop session")
        return

    if query.get("channel", ["vnc"])[0] == "audio":
        await audio_bridge(ws)
    else:
        await vnc_bridge(ws)

async def main():
    if not SESSION_SECRET:
        raise RuntimeError("Set DESKTOP_SESSION_SECRET before starting the WebSocket bridge.")
    async with websockets.serve(bridge, HOST, PORT, max_size=None, ping_interval=20):
        print(f"Authenticated desktop WebSocket bridge listening on {HOST}:{PORT}")
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
