from __future__ import annotations

import socket
import subprocess
import re
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import uvicorn

TV_CLIENTS: set[WebSocket] = set()
PHONE_CLIENTS: set[WebSocket] = set()
app = FastAPI(title="UbuntuDesktopOS Phone Keyboard")

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="theme-color" content="#080c09">
<title>Desktop Keyboard</title>
<style>
:root{color-scheme:dark;--bg:#080c09;--panel:#111a13;--line:#29372c;--muted:#94a394;--accent:#b6f34a;--white:#f4f8f0}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;background:radial-gradient(ellipse at 50% -20%,#253a20 0%,var(--bg) 55%);color:var(--white);font:15px system-ui,-apple-system,Segoe UI,sans-serif;min-height:100svh}
main{width:min(100%,620px);margin:auto;padding:env(safe-area-inset-top) 16px calc(18px + env(safe-area-inset-bottom))}
header{height:64px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #263228}
.brand{font-size:11px;font-weight:900;letter-spacing:.17em;color:var(--accent)}
.status{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:12px}
.dot{width:8px;height:8px;border-radius:50%;background:#68736a}.dot.ok{background:var(--accent);box-shadow:0 0 12px #b6f34a77}
h1{font-size:29px;letter-spacing:-.04em;margin:24px 0 4px}
.sub{margin:0;color:var(--muted);font-size:13px;line-height:1.5}
.connection{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:13px 14px;margin:18px 0 14px;background:#121c14;border:1px solid var(--line);border-radius:15px}
.connection b{display:block;font-size:13px}.connection small{display:block;color:var(--muted);font-size:11px;margin-top:3px}
#ip{color:var(--accent);font:600 13px ui-monospace,monospace}
.action{border:1px solid #43533f;background:#1d2b1b;color:var(--white);border-radius:10px;padding:10px 12px;font-weight:750;font-size:12px}
#fullscreen{background:var(--accent);color:#10160b;border:0;padding:11px 14px}
#typing{display:block;width:100%;height:60px;padding:0 16px;border:1px solid #536448;border-radius:15px;background:#0d140f;color:white;font-size:18px;outline:none;margin:0 0 12px}
#typing:focus{border-color:var(--accent);box-shadow:0 0 0 3px #b6f34a16}
.row{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:8px 0}
.key{min-height:49px;border:1px solid var(--line);border-radius:12px;background:linear-gradient(180deg,#1a261c,#131c15);color:var(--white);font-size:14px;font-weight:750}
.key:active,.key.active{background:var(--accent);color:#10170c;border-color:var(--accent)}
.key.small{font-size:12px}.key.wide{grid-column:span 2}.key.space{grid-column:span 4;min-height:54px}
.section{margin:18px 0 7px;color:#8fa08e;font-size:10px;font-weight:900;letter-spacing:.16em}
.foot{font-size:11px;color:#718073;line-height:1.5;margin:17px 2px 0}
@media(min-height:800px){.key{min-height:54px}.row{gap:10px;margin:10px 0}}
</style>
</head>
<body><main>
<header><div class="brand">UBUNTU DESKTOP / REMOTE INPUT</div><div class="status"><span class="dot" id="phoneDot"></span><span id="statusText">Starting</span></div></header>
<h1>Phone Keyboard</h1>
<p class="sub">Your phone is now a wireless keyboard for the Linux desktop on your TV.</p>
<section class="connection">
 <div><b id="tvStatus">Waiting for TV connection</b><small>Connect the TV to this phone's hotspot</small><small>TV pairing address: <span id="ip">Detecting…</span>:8765</small></div>
 <button class="action" id="copyIp">COPY IP</button>
</section>
<button class="action" id="fullscreen" style="width:100%;margin-bottom:12px">⛶ &nbsp; ENTER FULLSCREEN</button>
<input id="typing" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Tap here and type…">
<div class="section">MODIFIERS</div>
<div class="row">
 <button class="key" data-mod="CTRL">CTRL</button><button class="key" data-mod="ALT">ALT</button><button class="key" data-mod="SHIFT">SHIFT</button><button class="key" data-key="CTRL_ALT_T">CTRL + ALT + T</button>
</div>
<div class="section">NAVIGATION</div>
<div class="row">
 <button class="key" data-key="ESC">ESC</button><button class="key" data-key="TAB">TAB</button><button class="key" data-key="BACKSPACE">⌫</button><button class="key" data-key="ENTER">ENTER</button>
</div>
<div class="row">
 <button class="key" data-key="HOME">HOME</button><button class="key" data-key="UP">↑</button><button class="key" data-key="END">END</button><button class="key" data-key="DELETE">DEL</button>
</div>
<div class="row">
 <button class="key" data-key="LEFT">←</button><button class="key" data-key="DOWN">↓</button><button class="key" data-key="RIGHT">→</button><button class="key" data-key="PAGEDOWN">PG DN</button>
</div>
<div class="section">FUNCTION KEYS</div>
<div class="row">
 <button class="key small" data-key="F1">F1</button><button class="key small" data-key="F2">F2</button><button class="key small" data-key="F3">F3</button><button class="key small" data-key="F4">F4</button>
</div>
<div class="row">
 <button class="key small" data-key="F5">F5</button><button class="key small" data-key="F6">F6</button><button class="key small" data-key="F7">F7</button><button class="key small" data-key="F8">F8</button>
</div>
<div class="row">
 <button class="key small" data-key="F9">F9</button><button class="key small" data-key="F10">F10</button><button class="key small" data-key="F11">F11</button><button class="key small" data-key="F12">F12</button>
</div>
<div class="row"><button class="key space" data-key="SPACE">SPACE</button></div>
<p class="foot">Keep this page open. The TV and phone must stay on the same hotspot. Chrome may ask permission to access your local network; choose Allow.</p>
</main>
<script>
const $=id=>document.getElementById(id);
let ws=null,mods=new Set(),lastValue="",composing=false;
const keysyms={ESC:0xff1b,TAB:0xff09,ENTER:0xff0d,SPACE:0x20,BACKSPACE:0xff08,DELETE:0xffff,UP:0xff52,DOWN:0xff54,LEFT:0xff51,RIGHT:0xff53,HOME:0xff50,END:0xff57,PAGEUP:0xff55,PAGEDOWN:0xff56,F1:0xffbe,F2:0xffbf,F3:0xffc0,F4:0xffc1,F5:0xffc2,F6:0xffc3,F7:0xffc4,F8:0xffc5,F9:0xffc6,F10:0xffc7,F11:0xffc8,F12:0xffc9};
const modifierSyms={CTRL:0xffe3,ALT:0xffe9,SHIFT:0xffe1};
function send(data){if(ws&&ws.readyState===WebSocket.OPEN)ws.send(JSON.stringify(data))}
function connect(){
 ws=new WebSocket('ws://'+location.host+'/ws?role=phone');
 ws.onopen=()=>{$('statusText').textContent='PHONE READY';$('phoneDot').classList.add('ok')};\n ws.onmessage=e=>{try{const m=JSON.parse(e.data);if(m.type==='status'){$('tvStatus').textContent=m.tv_connected?'TV CONNECTED':'Waiting for TV connection';}}catch(_){}};
 ws.onclose=()=>{$('statusText').textContent='RECONNECTING';$('phoneDot').classList.remove('ok');setTimeout(connect,1200)};
 ws.onerror=()=>{$('statusText').textContent='SERVER ERROR'};
}
function keyTap(name){
 const sym=keysyms[name];if(!sym)return;
 for(const mod of mods)send({type:'key',key:mod,down:true});
 send({type:'key',key:name,down:true});send({type:'key',key:name,down:false});
 for(const mod of [...mods].reverse())send({type:'key',key:mod,down:false});
}
function sendText(text){if(text)send({type:'text',text,modifiers:[...mods]})}
function diffInput(next){
 let prefix=0;while(prefix<lastValue.length&&prefix<next.length&&lastValue[prefix]===next[prefix])prefix++;
 let suffix=0;while(suffix<lastValue.length-prefix&&suffix<next.length-prefix&&lastValue[lastValue.length-1-suffix]===next[next.length-1-suffix])suffix++;
 const removed=lastValue.length-prefix-suffix,inserted=next.slice(prefix,next.length-suffix);
 if(removed>0){for(let i=0;i<removed;i++)keyTap('BACKSPACE')}
 if(inserted)sendText(inserted);
 lastValue=next;
}
$('typing').addEventListener('input',e=>{if(!composing)diffInput(e.target.value)});
$('typing').addEventListener('compositionstart',()=>{composing=true});
$('typing').addEventListener('compositionend',e=>{composing=false;diffInput(e.target.value)});
$('typing').addEventListener('keydown',e=>{
 if(e.key==='Enter'){e.preventDefault();keyTap('ENTER');e.target.value='';lastValue=''}
 else if(e.key==='Backspace'||e.key==='Delete'){e.preventDefault();diffInput(e.target.value)}
});
document.querySelectorAll('[data-key]').forEach(b=>b.addEventListener('click',()=>{
 const name=b.dataset.key;
 if(name==='CTRL_ALT_T'){send({type:'chord',keys:['CTRL','ALT','T']});return}
 if(name==='SPACE'){sendText(' ');return}
 keyTap(name);$('typing').focus();
}));
document.querySelectorAll('[data-mod]').forEach(b=>b.addEventListener('click',()=>{
 const name=b.dataset.mod;
 if(mods.has(name)){mods.delete(name);b.classList.remove('active')}
 else{mods.add(name);b.classList.add('active')}
}));
$('copyIp').addEventListener('click',async()=>{try{await navigator.clipboard.writeText($('ip').textContent);$('copyIp').textContent='COPIED';setTimeout(()=>$('copyIp').textContent='COPY IP',1200)}catch(_){$('copyIp').textContent='SELECT IP'}});
$('fullscreen').addEventListener('click',async()=>{try{await document.documentElement.requestFullscreen();$('fullscreen').textContent='FULLSCREEN ACTIVE'}catch(_){$('fullscreen').textContent='Use Chrome menu → Full screen'}});
fetch('/info').then(r=>r.json()).then(d=>{$('ip').textContent=d.ip||'Check Termux output'}).catch(()=>{$('ip').textContent='Unavailable'});
connect();
</script>
</body></html>"""


def local_ip() -> str:
    # Prefer the Android hotspot/AP interface address (commonly 192.168.43.1).
    try:
        result = subprocess.run(
            ["ip", "-4", "-o", "addr", "show"],
            capture_output=True, text=True, timeout=2, check=False,
        )
        candidates = []
        for line in result.stdout.splitlines():
            parts = line.split()
            if "inet" not in parts or len(parts) < 4:
                continue
            iface = parts[1].split("@")[0].lower()
            address = parts[parts.index("inet") + 1].split("/")[0]
            if address.startswith(("127.", "169.254.")):
                continue
            preferred = any(tag in iface for tag in ("wlan", "ap", "softap", "tether", "wifi"))
            private = address.startswith(("192.168.", "10.")) or bool(
                re.match(r"^172[.](1[6-9]|2[0-9]|3[01])[.]", address)
            )
            candidates.append((preferred and private, preferred, private, address))
        if candidates:
            candidates.sort(reverse=True)
            return candidates[0][3]
    except (OSError, subprocess.SubprocessError, ValueError):
        pass

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("1.1.1.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


@app.get("/")
async def page():
    return HTMLResponse(PAGE)


@app.get("/info")
async def info():
    return {"ip": local_ip(), "port": 8765, "tv_connected": bool(TV_CLIENTS)}


@app.websocket("/ws")
async def keyboard(ws: WebSocket):
    role = ws.query_params.get("role", "phone")
    origin = ws.headers.get("origin", "")
    allowed_origins = {
        "https://ubuntudesktopos.onrender.com",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    }
    if origin and origin not in allowed_origins:
        await ws.close(code=1008, reason="Origin not allowed")
        return
    if role not in {"phone", "tv"}:
        await ws.close(code=1008, reason="Unknown client role")
        return

    await ws.accept()
    if role == "tv":
        TV_CLIENTS.add(ws)
        for phone in tuple(PHONE_CLIENTS):
            try:
                await phone.send_text('{"type":"status","tv_connected":true}')
            except Exception:
                pass
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            TV_CLIENTS.discard(ws)
            for phone in tuple(PHONE_CLIENTS):
                try:
                    await phone.send_text('{"type":"status","tv_connected":false}')
                except Exception:
                    pass
        return

    PHONE_CLIENTS.add(ws)
    try:
        while True:
            raw = await ws.receive_text()
            stale = []
            for client in tuple(TV_CLIENTS):
                try:
                    await client.send_text(raw)
                except Exception:
                    stale.append(client)
            for client in stale:
                TV_CLIENTS.discard(client)
    except WebSocketDisconnect:
        pass
    finally:
        PHONE_CLIENTS.discard(ws)


if __name__ == "__main__":
    print("Phone keyboard local page: http://127.0.0.1:8765")
    print(f"TV pairing address: http://{local_ip()}:8765")
    uvicorn.run(app, host="0.0.0.0", port=8765, log_level="warning")
