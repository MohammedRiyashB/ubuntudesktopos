from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import socket
import ssl
import subprocess
from pathlib import Path

import websockets

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import uvicorn

PHONE_CLIENTS: set[WebSocket] = set()
TV_IP = os.environ.get("SAMSUNG_TV_IP", "10.97.167.198").strip()
TV_TOKEN_FILE = Path(__file__).with_name("samsung_tv_token")
TV_SOCKET = None
TV_CONNECTED = False
TV_IME_ACTIVE = False
TV_SEND_LOCK = asyncio.Lock()
TV_TASK = None
app = FastAPI(title="UbuntuDesktopOS K120 Phone Keyboard")

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="theme-color" content="#07090b">
<title>UbuntuDesktopOS Keyboard</title>
<style>
:root{color-scheme:dark;--body:#07090b;--case1:#646970;--case2:#111418;--keytop:#41454a;--keybottom:#171a1f;--edge:#08090b;--white:#f4f5f6;--muted:#a7adb4;--green:#b6ed59}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;user-select:none}
html,body{margin:0;width:100%;height:100%;overflow:hidden;background:var(--body);color:var(--white);font-family:Arial,system-ui,sans-serif;touch-action:manipulation}
body{display:flex;flex-direction:column}
.topbar{height:30px;flex:none;padding:0 12px;display:flex;align-items:center;justify-content:space-between;background:#07090b;color:#aeb5bc;font-size:10px;letter-spacing:.13em;font-weight:800}
.brand{color:#dce1e5}.brand span{color:var(--green)}
.status{display:flex;align-items:center;gap:6px;font-size:9px;letter-spacing:.08em;color:#abb4ba}
.dot{width:7px;height:7px;border-radius:50%;background:#6d757d}.dot.ok{background:#8ddd48;box-shadow:0 0 9px #8ddd48a0}
.workspace{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;padding:7px}
.keyboard-case{width:100%;max-width:1500px;height:100%;max-height:calc(100vw * .43);min-height:245px;padding:clamp(7px,1.15vw,17px);border-radius:clamp(13px,2vw,25px);background:linear-gradient(180deg,#8d9298 0%,#3d4248 2%,#15191e 9%,#292d33 94%,#070809 100%);border:1px solid #8c92985c;box-shadow:0 10px 26px #000b,inset 0 2px 2px #d7dce04f,inset 0 -4px 8px #000b;display:flex;flex-direction:column;gap:clamp(4px,.8vw,10px)}
.keyboard-top{height:17px;flex:none;display:flex;align-items:center;justify-content:flex-end;padding:0 6px;color:#d9dde0;font-weight:700;font-size:clamp(10px,1.4vw,17px);letter-spacing:-.04em;text-shadow:0 1px 3px #000}
.keyboard-top small{font-size:.55em;color:#a9afb5;margin-right:auto;letter-spacing:.12em}
.function-row{height:13%;min-height:28px;max-height:48px;display:flex;gap:clamp(3px,.55vw,8px);align-items:stretch}
.group-gap{width:clamp(5px,1.2vw,18px);flex:none}
.keyrow{display:flex;gap:clamp(2px,.34vw,5px);min-height:0;flex:1;align-items:stretch}
.keyboard-main{flex:1;min-height:0;display:flex;gap:clamp(5px,.85vw,12px)}
.alpha{flex:1;min-width:0;display:flex;flex-direction:column;gap:clamp(3px,.55vw,8px)}
.alpha .keyrow{flex:1}
.right-zone{width:26%;min-width:190px;display:grid;grid-template-columns:1fr 1.12fr;gap:clamp(4px,.7vw,10px);min-height:0}
.nav-zone{display:flex;flex-direction:column;gap:clamp(4px,.7vw,9px);min-width:0}
.nav-grid{display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:repeat(2,1fr);gap:clamp(2px,.35vw,5px);flex:1}
.arrows{display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:repeat(2,1fr);gap:clamp(2px,.35vw,5px);height:37%}
.numpad{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-template-rows:repeat(5,minmax(0,1fr));gap:clamp(2px,.35vw,5px);min-width:0}
.numpad .plus{grid-column:4;grid-row:2/span 2}.numpad .enter{grid-column:4;grid-row:4/span 2}.numpad .zero{grid-column:1/span 2}
.k{position:relative;min-width:0;min-height:0;flex:1;padding:3px 3px 2px;border:1px solid #090b0e;border-radius:clamp(3px,.48vw,7px);background:linear-gradient(180deg,var(--keytop) 0%,#292d32 30%,var(--keybottom) 100%);box-shadow:0 2px 0 #050608,0 3px 3px #0009,inset 0 1px 1px #ffffff29;color:#f2f4f6;display:flex;flex-direction:column;justify-content:space-between;align-items:flex-start;text-align:left;overflow:hidden;font-size:clamp(7px,.88vw,12px);font-weight:700;line-height:1.05}
.k .upper{font-size:.72em;color:#cbd0d5;font-weight:500;align-self:flex-start}
.k .lower{align-self:flex-start;margin-top:auto}
.k.center{align-items:center;justify-content:center;text-align:center}
.k.center .upper,.k.center .lower{align-self:center}
.k.wide15{flex:1.5}.k.wide18{flex:1.8}.k.wide22{flex:2.2}.k.wide28{flex:2.8}.k.wide32{flex:3.2}.k.space{flex:6}
.k.active{background:linear-gradient(180deg,#a4d75d,#527d2b);color:#0c1209;border-color:#c7f58b;box-shadow:0 1px 0 #263719,0 0 10px #b6ed5950,inset 0 1px 1px #fff8}
.k.active .upper{color:#14200d}
.k:active{transform:translateY(1px);filter:brightness(1.25);box-shadow:0 1px 0 #050608,inset 0 1px 2px #0008}
.k:focus{outline:none}
.function-row .k{flex:1}
.function-row .k.esc{flex:1.15}
.function-row .k.special{flex:1.1}
.rotate-cover{display:none;position:fixed;inset:30px 0 0;z-index:10;background:#07090bf5;align-items:center;justify-content:center;text-align:center;padding:25px}
.rotate-box{max-width:300px;color:#e9edf0}.rotate-icon{font-size:48px;margin-bottom:16px}.rotate-box b{display:block;font-size:17px}.rotate-box p{color:#a8b0b7;font-size:12px;line-height:1.5}
@media(orientation:portrait){.rotate-cover{display:flex}.keyboard-case{opacity:.08;pointer-events:none}}
@media(max-height:300px){.topbar{height:22px}.keyboard-case{min-height:0;padding:6px}.keyboard-top{height:10px}.k{font-size:7px}.alpha,.keyboard-main{gap:3px}}
</style>
</head>
<body>
<header class="topbar"><div class="brand">UBUNTU<span>DESKTOP</span> / K120 INPUT</div><div class="status"><span class="dot" id="phoneDot"></span><span id="statusText">STARTING</span><span style="padding-left:8px" id="tvStatus">TV WAITING</span></div></header>
<main class="workspace">
<section class="keyboard-case" aria-label="Full-size 104-key keyboard">
 <div class="keyboard-top"><small>WIRELESS DESKTOP KEYBOARD</small>DESKTOP</div>
 <div class="function-row">
  <button class="k center esc" data-key="ESC"><span class="lower">Esc</span></button><div class="group-gap"></div>
  <button class="k center" data-key="F1"><span class="lower">F1</span></button><button class="k center" data-key="F2"><span class="lower">F2</span></button><button class="k center" data-key="F3"><span class="lower">F3</span></button><button class="k center" data-key="F4"><span class="lower">F4</span></button><div class="group-gap"></div>
  <button class="k center" data-key="F5"><span class="lower">F5</span></button><button class="k center" data-key="F6"><span class="lower">F6</span></button><button class="k center" data-key="F7"><span class="lower">F7</span></button><button class="k center" data-key="F8"><span class="lower">F8</span></button><div class="group-gap"></div>
  <button class="k center" data-key="F9"><span class="lower">F9</span></button><button class="k center" data-key="F10"><span class="lower">F10</span></button><button class="k center" data-key="F11"><span class="lower">F11</span></button><button class="k center" data-key="F12"><span class="lower">F12</span></button><div class="group-gap"></div>
  <button class="k center special" data-key="PRINTSCREEN"><span class="lower">PrtSc</span></button><button class="k center special" data-key="SCROLLLOCK"><span class="lower">Scroll</span></button><button class="k center special" data-key="PAUSE"><span class="lower">Pause</span></button>
 </div>
 <div class="keyboard-main">
  <section class="alpha">
   <div class="keyrow">
    <button class="k" data-key="BACKQUOTE"><span class="upper">~</span><span class="lower">`</span></button>
    <button class="k" data-key="DIGIT1"><span class="upper">!</span><span class="lower">1</span></button><button class="k" data-key="DIGIT2"><span class="upper">@</span><span class="lower">2</span></button><button class="k" data-key="DIGIT3"><span class="upper">#</span><span class="lower">3</span></button><button class="k" data-key="DIGIT4"><span class="upper">$</span><span class="lower">4</span></button><button class="k" data-key="DIGIT5"><span class="upper">%</span><span class="lower">5</span></button><button class="k" data-key="DIGIT6"><span class="upper">^</span><span class="lower">6</span></button><button class="k" data-key="DIGIT7"><span class="upper">&amp;</span><span class="lower">7</span></button><button class="k" data-key="DIGIT8"><span class="upper">*</span><span class="lower">8</span></button><button class="k" data-key="DIGIT9"><span class="upper">(</span><span class="lower">9</span></button><button class="k" data-key="DIGIT0"><span class="upper">)</span><span class="lower">0</span></button><button class="k" data-key="MINUS"><span class="upper">_</span><span class="lower">-</span></button><button class="k" data-key="EQUAL"><span class="upper">+</span><span class="lower">=</span></button><button class="k wide28" data-key="BACKSPACE"><span class="upper">⌫</span><span class="lower">Backspace</span></button>
   </div>
   <div class="keyrow">
    <button class="k wide15" data-key="TAB"><span class="upper">↹</span><span class="lower">Tab</span></button>
    <button class="k" data-key="Q"><span class="lower">Q</span></button><button class="k" data-key="W"><span class="lower">W</span></button><button class="k" data-key="E"><span class="lower">E</span></button><button class="k" data-key="R"><span class="lower">R</span></button><button class="k" data-key="T"><span class="lower">T</span></button><button class="k" data-key="Y"><span class="lower">Y</span></button><button class="k" data-key="U"><span class="lower">U</span></button><button class="k" data-key="I"><span class="lower">I</span></button><button class="k" data-key="O"><span class="lower">O</span></button><button class="k" data-key="P"><span class="lower">P</span></button><button class="k" data-key="BRACKET_LEFT"><span class="upper">{</span><span class="lower">[</span></button><button class="k" data-key="BRACKET_RIGHT"><span class="upper">}</span><span class="lower">]</span></button><button class="k" data-key="BACKSLASH"><span class="upper">|</span><span class="lower">\</span></button>
   </div>
   <div class="keyrow">
    <button class="k wide18" data-key="CAPSLOCK"><span class="upper">⇪</span><span class="lower">Caps Lock</span></button>
    <button class="k" data-key="A"><span class="lower">A</span></button><button class="k" data-key="S"><span class="lower">S</span></button><button class="k" data-key="D"><span class="lower">D</span></button><button class="k" data-key="F"><span class="lower">F</span></button><button class="k" data-key="G"><span class="lower">G</span></button><button class="k" data-key="H"><span class="lower">H</span></button><button class="k" data-key="J"><span class="lower">J</span></button><button class="k" data-key="K"><span class="lower">K</span></button><button class="k" data-key="L"><span class="lower">L</span></button><button class="k" data-key="SEMICOLON"><span class="upper">:</span><span class="lower">;</span></button><button class="k" data-key="QUOTE"><span class="upper">"</span><span class="lower">'</span></button><button class="k wide28" data-key="ENTER"><span class="upper">↵</span><span class="lower">Enter</span></button>
   </div>
   <div class="keyrow">
    <button class="k wide22" data-mod="SHIFT"><span class="lower">Shift</span></button>
    <button class="k" data-key="Z"><span class="lower">Z</span></button><button class="k" data-key="X"><span class="lower">X</span></button><button class="k" data-key="C"><span class="lower">C</span></button><button class="k" data-key="V"><span class="lower">V</span></button><button class="k" data-key="B"><span class="lower">B</span></button><button class="k" data-key="N"><span class="lower">N</span></button><button class="k" data-key="M"><span class="lower">M</span></button><button class="k" data-key="COMMA"><span class="upper">&lt;</span><span class="lower">,</span></button><button class="k" data-key="PERIOD"><span class="upper">&gt;</span><span class="lower">.</span></button><button class="k" data-key="SLASH"><span class="upper">?</span><span class="lower">/</span></button><button class="k wide22" data-mod="SHIFT"><span class="lower">Shift</span></button>
   </div>
   <div class="keyrow">
    <button class="k wide15" data-mod="CTRL"><span class="lower">Ctrl</span></button><button class="k" data-key="META"><span class="lower">▦</span></button><button class="k wide15" data-mod="ALT"><span class="lower">Alt</span></button><button class="k space center" data-key="SPACE"><span class="lower">Space</span></button><button class="k wide15" data-mod="ALTGR"><span class="lower">AltGr</span></button><button class="k" data-key="MENU"><span class="lower">☰</span></button><button class="k wide15" data-mod="CTRL"><span class="lower">Ctrl</span></button>
   </div>
  </section>
  <section class="right-zone">
   <div class="nav-zone">
    <div class="nav-grid">
     <button class="k center" data-key="INSERT"><span class="lower">Insert</span></button><button class="k center" data-key="HOME"><span class="lower">Home</span></button><button class="k center" data-key="PAGEUP"><span class="lower">PgUp</span></button>
     <button class="k center" data-key="DELETE"><span class="lower">Delete</span></button><button class="k center" data-key="END"><span class="lower">End</span></button><button class="k center" data-key="PAGEDOWN"><span class="lower">PgDn</span></button>
    </div>
    <div class="arrows">
     <span></span><button class="k center" data-key="UP"><span class="lower">▲</span></button><span></span>
     <button class="k center" data-key="LEFT"><span class="lower">◀</span></button><button class="k center" data-key="DOWN"><span class="lower">▼</span></button><button class="k center" data-key="RIGHT"><span class="lower">▶</span></button>
    </div>
   </div>
   <section class="numpad">
    <button class="k center" data-key="NUMLOCK"><span class="lower">Num</span></button><button class="k center" data-key="KP_DIVIDE"><span class="lower">/</span></button><button class="k center" data-key="KP_MULTIPLY"><span class="lower">*</span></button><button class="k center" data-key="KP_SUBTRACT"><span class="lower">−</span></button>
    <button class="k center" data-key="KP7"><span class="lower">7</span></button><button class="k center" data-key="KP8"><span class="lower">8</span></button><button class="k center" data-key="KP9"><span class="lower">9</span></button><button class="k center plus" data-key="KP_ADD"><span class="lower">+</span></button>
    <button class="k center" data-key="KP4"><span class="lower">4</span></button><button class="k center" data-key="KP5"><span class="lower">5</span></button><button class="k center" data-key="KP6"><span class="lower">6</span></button>
    <button class="k center" data-key="KP1"><span class="lower">1</span></button><button class="k center" data-key="KP2"><span class="lower">2</span></button><button class="k center" data-key="KP3"><span class="lower">3</span></button><button class="k center enter" data-key="KP_ENTER"><span class="lower">Enter</span></button>
    <button class="k center zero" data-key="KP0"><span class="lower">0</span></button><button class="k center" data-key="KP_DECIMAL"><span class="lower">.</span></button>
   </section>
  </section>
 </div>
</section>
</main>
<div class="rotate-cover"><div class="rotate-box"><div class="rotate-icon">↻</div><b>Rotate your phone</b><p>Turn your phone sideways to use the full-size keyboard layout.</p></div></div>
<script>
const $=id=>document.getElementById(id);
let ws=null,mods=new Set(),audioContext=null,fullscreenStarted=false;
const keyButtons=[...document.querySelectorAll('[data-key],[data-mod]')];

function send(payload){if(ws&&ws.readyState===WebSocket.OPEN)ws.send(JSON.stringify(payload))}
function connect(){
 ws=new WebSocket('ws://'+location.host+'/ws?role=phone');
 ws.onopen=()=>{$('statusText').textContent='PHONE READY';$('phoneDot').classList.add('ok')};
 ws.onmessage=e=>{try{const m=JSON.parse(e.data);if(m.type==='status')$('tvStatus').textContent=m.tv_connected?(m.ime_active?'TV TEXT READY':'TV CONNECTED'):'TV WAITING'}catch(_){}};
 ws.onclose=()=>{$('statusText').textContent='RECONNECTING';$('phoneDot').classList.remove('ok');setTimeout(connect,1300)};
 ws.onerror=()=>{$('statusText').textContent='LOCAL SERVER ERROR'};
}
function clickSound(){
 try{
  if(!audioContext)audioContext=new (window.AudioContext||window.webkitAudioContext)();
  if(audioContext.state==='suspended')audioContext.resume();
  const length=Math.floor(audioContext.sampleRate*.018),buffer=audioContext.createBuffer(1,length,audioContext.sampleRate),data=buffer.getChannelData(0);
  for(let i=0;i<length;i++)data[i]=(Math.random()*2-1)*(1-i/length);
  const source=audioContext.createBufferSource(),filter=audioContext.createBiquadFilter(),gain=audioContext.createGain();
  source.buffer=buffer;filter.type='highpass';filter.frequency.value=1700;gain.gain.setValueAtTime(.11,audioContext.currentTime);gain.gain.exponentialRampToValueAtTime(.001,audioContext.currentTime+.017);
  source.connect(filter);filter.connect(gain);gain.connect(audioContext.destination);source.start();
 }catch(_){}
 if(navigator.vibrate)navigator.vibrate(7);
}
async function enterFullscreen(){
 if(fullscreenStarted)return;
 fullscreenStarted=true;
 try{
  await document.documentElement.requestFullscreen();
  if(screen.orientation&&screen.orientation.lock)await screen.orientation.lock('landscape');
 }catch(_){}
}
function tapKey(name){
 enterFullscreen();
 send({type:'tap',key:name,modifiers:[...mods]});
 clickSound();
 if(name==='CAPSLOCK'||name==='NUMLOCK'||name==='SCROLLLOCK'){const lockButton=document.querySelector('[data-key="'+name+'"]');if(lockButton)lockButton.classList.toggle('active')}
 if(name!=='CAPSLOCK'&&name!=='NUMLOCK'&&name!=='SCROLLLOCK'){
  mods.clear();document.querySelectorAll('[data-mod]').forEach(b=>b.classList.remove('active'));
 }
}
document.querySelectorAll('[data-mod]').forEach(button=>{
 button.addEventListener('click',()=>{
  enterFullscreen();
  const name=button.dataset.mod;
  if(mods.has(name)){mods.delete(name);button.classList.remove('active')}
  else{mods.add(name);button.classList.add('active')}
  clickSound();
 });
});
document.querySelectorAll('[data-key]').forEach(button=>{
 button.addEventListener('pointerdown',event=>event.preventDefault());
 button.addEventListener('click',()=>tapKey(button.dataset.key));
});
document.addEventListener('contextmenu',e=>e.preventDefault());
document.addEventListener('gesturestart',e=>e.preventDefault());
fetch('/info').then(r=>r.json()).then(data=>{if(data.tv_connected)$('tvStatus').textContent=data.ime_active?'TV TEXT READY':'TV CONNECTED'}).catch(()=>{});
connect();
</script>
</body></html>"""


def local_ip() -> str:
    try:
        result = subprocess.run(
            ["ip", "-4", "-o", "addr", "show"],
            capture_output=True, text=True, timeout=2, check=False,
        )
        choices = []
        for line in result.stdout.splitlines():
            columns = line.split()
            if "inet" not in columns:
                continue
            interface = columns[1].split("@")[0].lower()
            address = columns[columns.index("inet") + 1].split("/")[0]
            if address.startswith(("127.", "169.254.")):
                continue
            private = address.startswith(("192.168.", "10.")) or bool(
                re.match(r"^172[.](1[6-9]|2[0-9]|3[01])[.]", address)
            )
            hotspot_interface = any(x in interface for x in ("wlan", "ap", "softap", "tether", "wifi"))
            choices.append((hotspot_interface and private, private, address))
        if choices:
            choices.sort(reverse=True)
            return choices[0][2]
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



async def notify_phone_status():
    message = json.dumps({"type": "status", "tv_connected": TV_CONNECTED, "ime_active": TV_IME_ACTIVE})
    for phone in tuple(PHONE_CLIENTS):
        try:
            await phone.send_text(message)
        except Exception:
            PHONE_CLIENTS.discard(phone)


async def samsung_tv_worker():
    global TV_SOCKET, TV_CONNECTED, TV_IME_ACTIVE
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    name = "UGhvbmUgS2V5Ym9hcmQ="  # base64("Phone Keyboard")
    while True:
        try:
            token = TV_TOKEN_FILE.read_text().strip()
            if not token:
                TV_CONNECTED = False
                await notify_phone_status()
                await asyncio.sleep(3)
                continue
            url = (
                f"wss://{TV_IP}:8002/api/v2/channels/samsung.remote.control"
                f"?name={name}&token={token}"
            )
            async with websockets.connect(
                url, ssl=context, open_timeout=10, ping_interval=20,
                ping_timeout=20, close_timeout=3,
            ) as tv:
                TV_SOCKET = tv
                TV_CONNECTED = True
                TV_IME_ACTIVE = False
                print("[Samsung TV] Remote-control connection established.", flush=True)
                await notify_phone_status()
                async for raw in tv:
                    try:
                        event = json.loads(raw).get("event")
                    except Exception:
                        event = None
                    if event == "ms.remote.imeStart":
                        TV_IME_ACTIVE = True
                        print("[Samsung TV] Text input is ready.", flush=True)
                        await notify_phone_status()
                    elif event == "ms.remote.imeEnd":
                        TV_IME_ACTIVE = False
                        await notify_phone_status()
                    elif event == "ms.channel.unauthorized":
                        TV_CONNECTED = False
                        TV_IME_ACTIVE = False
                        TV_SOCKET = None
                        print("[Samsung TV] TV rejected the remote-control session.", flush=True)
                        await notify_phone_status()
                        break
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            message = str(exc)
            if "token" in locals():
                message = message.replace(token, "[redacted]")
            print(f"[Samsung TV] Reconnecting after {type(exc).__name__}: {message[:160]}", flush=True)
        finally:
            TV_SOCKET = None
            TV_CONNECTED = False
            TV_IME_ACTIVE = False
            await notify_phone_status()
        await asyncio.sleep(3)


@app.on_event("startup")
async def start_samsung_tv_connection():
    global TV_TASK
    TV_TASK = asyncio.create_task(samsung_tv_worker())


@app.on_event("shutdown")
async def stop_samsung_tv_connection():
    if TV_TASK:
        TV_TASK.cancel()


KEY_MAP = {
    "ESC":"KEY_ESC", "F1":"KEY_F1", "F2":"KEY_F2", "F3":"KEY_F3",
    "F4":"KEY_F4", "F5":"KEY_F5", "F6":"KEY_F6", "F7":"KEY_F7",
    "F8":"KEY_F8", "F9":"KEY_F9", "F10":"KEY_F10", "F11":"KEY_F11",
    "F12":"KEY_F12", "PRINTSCREEN":"KEY_PRINT", "SCROLLLOCK":"KEY_SCROLL",
    "PAUSE":"KEY_PAUSE", "BACKQUOTE":"KEY_GRAVE",
    "DIGIT1":"KEY_1", "DIGIT2":"KEY_2", "DIGIT3":"KEY_3",
    "DIGIT4":"KEY_4", "DIGIT5":"KEY_5", "DIGIT6":"KEY_6",
    "DIGIT7":"KEY_7", "DIGIT8":"KEY_8", "DIGIT9":"KEY_9",
    "DIGIT0":"KEY_0", "MINUS":"KEY_MINUS", "EQUAL":"KEY_EQUAL",
    "BACKSPACE":"KEY_BACK", "TAB":"KEY_TAB", "Q":"KEY_Q", "W":"KEY_W",
    "E":"KEY_E", "R":"KEY_R", "T":"KEY_T", "Y":"KEY_Y", "U":"KEY_U",
    "I":"KEY_I", "O":"KEY_O", "P":"KEY_P",
    "BRACKET_LEFT":"KEY_LEFTBRACE", "BRACKET_RIGHT":"KEY_RIGHTBRACE",
    "BACKSLASH":"KEY_BACKSLASH", "CAPSLOCK":"KEY_CAPSLOCK",
    "A":"KEY_A", "S":"KEY_S", "D":"KEY_D", "F":"KEY_F", "G":"KEY_G",
    "H":"KEY_H", "J":"KEY_J", "K":"KEY_K", "L":"KEY_L",
    "SEMICOLON":"KEY_SEMICOLON", "QUOTE":"KEY_APOSTROPHE",
    "ENTER":"KEY_ENTER", "Z":"KEY_Z", "X":"KEY_X", "C":"KEY_C",
    "V":"KEY_V", "B":"KEY_B", "N":"KEY_N", "M":"KEY_M",
    "COMMA":"KEY_COMMA", "PERIOD":"KEY_DOT", "SLASH":"KEY_SLASH",
    "SPACE":"KEY_SPACE", "META":"KEY_MENU", "MENU":"KEY_MENU",
    "INSERT":"KEY_INSERT", "HOME":"KEY_HOME", "PAGEUP":"KEY_PAGEUP",
    "DELETE":"KEY_DELETE", "END":"KEY_END", "PAGEDOWN":"KEY_PAGEDOWN",
    "UP":"KEY_UP", "LEFT":"KEY_LEFT", "DOWN":"KEY_DOWN", "RIGHT":"KEY_RIGHT",
    "NUMLOCK":"KEY_NUMLOCK", "KP_DIVIDE":"KEY_SLASH",
    "KP_MULTIPLY":"KEY_STAR", "KP_SUBTRACT":"KEY_MINUS",
    "KP7":"KEY_7", "KP8":"KEY_8", "KP9":"KEY_9", "KP_ADD":"KEY_PLUS",
    "KP4":"KEY_4", "KP5":"KEY_5", "KP6":"KEY_6",
    "KP1":"KEY_1", "KP2":"KEY_2", "KP3":"KEY_3",
    "KP_ENTER":"KEY_ENTER", "KP0":"KEY_0", "KP_DECIMAL":"KEY_DOT",
}
MOD_MAP = {"SHIFT":"KEY_SHIFT", "CTRL":"KEY_CTRL", "ALT":"KEY_ALT", "ALTGR":"KEY_ALT"}

def key_to_text(key_name: str, modifiers) -> str | None:
    shifted = "SHIFT" in (modifiers or [])
    if len(key_name) == 1 and key_name in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        return key_name if shifted else key_name.lower()
    digits = {
        "DIGIT0":"0", "DIGIT1":"1", "DIGIT2":"2", "DIGIT3":"3", "DIGIT4":"4",
        "DIGIT5":"5", "DIGIT6":"6", "DIGIT7":"7", "DIGIT8":"8", "DIGIT9":"9",
    }
    if key_name in digits:
        value = digits[key_name]
        return dict(zip("0123456789", ")!@#$%^&*("))[value] if shifted else value
    symbols = {
        "SPACE":(" ", " "), "BACKQUOTE":("`", "~"), "MINUS":("-", "_"),
        "EQUAL":("=", "+"), "BRACKET_LEFT":("[", "{"),
        "BRACKET_RIGHT":("]", "}"), "BACKSLASH":("\\", "|"),
        "SEMICOLON":(";", ":"), "QUOTE":("'", '"'),
        "COMMA":(",", "<"), "PERIOD":(".", ">"), "SLASH":("/", "?"),
    }
    pair = symbols.get(key_name)
    return pair[1 if shifted else 0] if pair else None


async def send_samsung_text(value: str) -> bool:
    if not TV_SOCKET or not TV_CONNECTED or not value:
        return False
    encoded = base64.b64encode(value.encode("utf-8")).decode("ascii")
    async with TV_SEND_LOCK:
        if not TV_SOCKET or not TV_CONNECTED:
            return False
        await TV_SOCKET.send(json.dumps({
            "method": "ms.remote.control",
            "params": {
                "Cmd": encoded,
                "DataOfCmd": "base64",
                "TypeOfRemote": "SendInputString",
            },
        }))
        await TV_SOCKET.send(json.dumps({
            "method": "ms.remote.control",
            "params": {"TypeOfRemote": "SendInputEnd"},
        }))
    return True


async def send_samsung_key(key_name: str, modifiers):
    if not TV_SOCKET or not TV_CONNECTED:
        return False
    key_code = KEY_MAP.get(key_name)
    if not key_code:
        return False
    if TV_IME_ACTIVE:
        text_value = key_to_text(key_name, modifiers)
        if text_value is not None:
            return await send_samsung_text(text_value)

    async def command(cmd, code):
        await TV_SOCKET.send(json.dumps({
            "method": "ms.remote.control",
            "params": {
                "Cmd": cmd,
                "DataOfCmd": code,
                "Option": "false",
                "TypeOfRemote": "SendRemoteKey",
            },
        }))

    async with TV_SEND_LOCK:
        if not TV_SOCKET or not TV_CONNECTED:
            return False
        pressed = []
        try:
            for modifier in modifiers or []:
                mod_code = MOD_MAP.get(modifier)
                if mod_code and mod_code not in pressed:
                    await command("Press", mod_code)
                    pressed.append(mod_code)
            await command("Click", key_code)
        finally:
            for mod_code in reversed(pressed):
                try:
                    await command("Release", mod_code)
                except Exception:
                    pass
    return True


@app.get("/health")
async def health():
    return {"status": "ok", "tv_connected": TV_CONNECTED, "ime_active": TV_IME_ACTIVE, "tv_ip": TV_IP}


@app.get("/info")
async def info():
    return {
        "ip": local_ip(), "port": 8765, "tv_connected": TV_CONNECTED,
        "ime_active": TV_IME_ACTIVE, "tv_ip": TV_IP, "tv_name": "Samsung UA32T4310BKXXL",
    }


@app.websocket("/ws")
async def keyboard(ws: WebSocket):
    role = ws.query_params.get("role", "phone")
    origin = ws.headers.get("origin", "")
    allowed = {
        "https://ubuntudesktopos.onrender.com",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    }
    if origin and origin not in allowed:
        await ws.close(code=1008, reason="Origin not allowed")
        return
    if role != "phone":
        await ws.close(code=1008, reason="Only phone keyboard clients are supported")
        return

    await ws.accept()
    PHONE_CLIENTS.add(ws)
    await ws.send_text(json.dumps({"type": "status", "tv_connected": TV_CONNECTED}))
    try:
        while True:
            raw = await ws.receive_text()
            try:
                payload = json.loads(raw)
                if payload.get("type") == "tap":
                    await send_samsung_key(
                        str(payload.get("key", "")),
                        payload.get("modifiers", []),
                    )
            except (ValueError, TypeError, AttributeError):
                continue
    except WebSocketDisconnect:
        pass
    finally:
        PHONE_CLIENTS.discard(ws)


if __name__ == "__main__":
    print("Phone keyboard: http://127.0.0.1:8765")
    print(f"Phone keyboard: http://{local_ip()}:8765")
    print(f"Samsung TV target: {TV_IP}:8002 (authenticated)")
    print(f"Pairing token file: {TV_TOKEN_FILE}")
    uvicorn.run(app, host="0.0.0.0", port=8765, log_level="warning")
