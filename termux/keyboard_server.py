from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import uvicorn

TV_CLIENTS = set()

app = FastAPI()
PAGE = r"""<!doctype html>
<html><head><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Desktop Keyboard</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0b100d;color:#f3f7ef;font:16px system-ui;padding:18px}
main{max-width:560px;margin:auto}.top{display:flex;justify-content:space-between;align-items:center}
h1{font-size:24px;margin:8px 0}small{color:#a8e63e;letter-spacing:.12em;font-weight:800}
#state{font-size:12px;color:#a9b5aa}input{width:100%;height:54px;border-radius:13px;border:1px solid #38453a;background:#151d17;color:white;padding:0 14px;font-size:17px;margin:14px 0}
.keys{display:grid;grid-template-columns:repeat(4,1fr);gap:9px;margin-top:10px}
button{min-height:52px;border:1px solid #344236;border-radius:12px;background:#19231b;color:#f4f7f1;font-weight:700;font-size:14px}
button:active{background:#a8e63e;color:#10170b}.wide{grid-column:span 2}.space{grid-column:span 4}
.note{font-size:12px;color:#89988b;line-height:1.5;margin-top:18px}
</style></head><body><main>
<div class="top"><small>UBUNTU DESKTOP / INPUT</small><span id="state">Connecting…</span></div>
<h1>Phone Keyboard</h1>
<p class="note">Keep this page open while your TV is connected to the same phone hotspot.</p>
<input id="typing" autocomplete="off" autocapitalize="off" placeholder="Tap here and type into Linux…">
<div class="keys">
<button data-key="ESC">Esc</button><button data-key="TAB">Tab</button><button data-key="CTRL">Ctrl</button><button data-key="ALT">Alt</button>
<button data-key="UP">↑</button><button data-key="LEFT">←</button><button data-key="DOWN">↓</button><button data-key="RIGHT">→</button>
<button data-key="HOME">Home</button><button data-key="END">End</button><button data-key="PGUP">PgUp</button><button data-key="PGDN">PgDn</button>
<button data-key="F1">F1</button><button data-key="F2">F2</button><button data-key="F5">F5</button><button data-key="DEL">Delete</button>
<button class="wide" data-key="CTRL_ALT_T">Ctrl + Alt + T</button><button class="wide" data-key="ENTER">Enter</button>
<button class="space" data-key="SPACE">Space</button>
</div><p class="note">Use the text field for normal typing. Special keys are sent to the remote desktop.</p>
</main><script>
const state=document.getElementById('state'),input=document.getElementById('typing');
let ws;function connect(){ws=new WebSocket('ws://'+location.host+'/ws?role=phone');ws.onopen=()=>state.textContent='Connected';ws.onclose=()=>{state.textContent='Reconnecting…';setTimeout(connect,1200)};ws.onerror=()=>state.textContent='Connection error'}
function send(o){if(ws&&ws.readyState===1)ws.send(JSON.stringify(o))}
input.addEventListener('input',()=>{if(input.value){send({type:'text',text:input.value});input.value=''}});
document.querySelectorAll('[data-key]').forEach(b=>b.addEventListener('click',()=>send({type:'key',key:b.dataset.key})));
connect();
</script></body></html>"""

@app.get("/")
async def page():
    return HTMLResponse(PAGE)

@app.websocket("/ws")
async def keyboard(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            message = await ws.receive_text()
            # The phone keyboard page is a local input endpoint.
            # TV frontend connects to this WebSocket and forwards messages to noVNC.
            await ws.send_text(message)
    except WebSocketDisconnect:
        pass

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8765)
