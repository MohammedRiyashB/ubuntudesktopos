(() => {
  "use strict";
  const cfg = window.UBUNTU_DESKTOP_CONFIG || {};
  const $ = id => document.getElementById(id);
  let rfb = null;
  let sessionToken = "";
  let phoneSocket = null;
  let fitToScreen = true;
  let toastTimer = null;

  const setHint = message => { $("hint").textContent = message; };
  const showToast = message => {
    const toast = $("toast");
    toast.textContent = message;
    toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.add("hidden"), 2600);
  };
  const closeMenu = () => {
    $("appMenu").classList.remove("open");
    $("menuBtn").setAttribute("aria-expanded", "false");
  };
  const setFit = enabled => {
    fitToScreen = !!enabled;
    if (rfb) rfb.scaleViewport = fitToScreen;
    $("fitCheck").classList.toggle("hidden", !fitToScreen);
    showToast(fitToScreen ? "Fit to screen enabled" : "Original desktop scaling selected");
  };
  const toggleFullscreen = async () => {
    try {
      if (!document.fullscreenElement) await $("appShell").requestFullscreen();
      else await document.exitFullscreen();
    } catch (_) { showToast("Fullscreen is not available in this browser."); }
  };
  const disconnect = () => {
    if (phoneSocket) { try { phoneSocket.close(); } catch (_) {} phoneSocket = null; }
    if (rfb) { try { rfb.disconnect(); } catch (_) {} }
    rfb = null;
    sessionToken = "";
    $("viewer").classList.add("hidden");
    $("welcome").classList.remove("hidden");
    $("screenLoading").classList.remove("hidden");
    $("connectBtn").disabled = false;
    $("connectBtn").innerHTML = '<span>CONNECT TO DESKTOP</span><b>→</b>';
    setHint("Connect to your running desktop session to continue.");
    document.body.classList.remove("in-workspace");
    showToast("Desktop disconnected");
  };
  const pairPhoneKeyboard = () => {
    closeMenu();
    if (!rfb) { showToast("Connect the Linux desktop first."); return; }
    const host = window.prompt("Enter the phone hotspot IP shown on your Termux keyboard page (example: 192.168.43.1). Chrome may ask to allow local-network access.");
    if (!host) return;
    const address = host.trim().replace(/^https?:\\/\\//, "").replace(/\\/$/, "");
    if (!/^[a-zA-Z0-9.:-]+$/.test(address)) { showToast("Invalid phone hotspot IP address."); return; }
    try { if (phoneSocket) phoneSocket.close(); } catch (_) {}
    try {
      phoneSocket = new WebSocket("ws://" + address + ":8765/ws?role=tv");
      phoneSocket.onopen = () => showToast("Phone keyboard connected. Allow local-network access in Chrome if prompted.");
      phoneSocket.onclose = () => showToast("Phone keyboard disconnected");
      phoneSocket.onerror = () => showToast("Phone keyboard connection failed. Check the hotspot IP and Chrome local-network permission.");
      phoneSocket.onmessage = event => {
        if (!rfb || typeof event.data !== "string") return;
        let msg;
        try { msg = JSON.parse(event.data); } catch (_) { return; }
        const keys = {
          ESC:0xff1b,TAB:0xff09,ENTER:0xff0d,SPACE:0x20,BACKSPACE:0xff08,DELETE:0xffff,
          UP:0xff52,DOWN:0xff54,LEFT:0xff51,RIGHT:0xff53,HOME:0xff50,END:0xff57,
          PAGEUP:0xff55,PAGEDOWN:0xff56,F1:0xffbe,F2:0xffbf,F3:0xffc0,F4:0xffc1,
          F5:0xffc2,F6:0xffc3,F7:0xffc4,F8:0xffc5,F9:0xffc6,F10:0xffc7,F11:0xffc8,F12:0xffc9
        };
        const modifiers = {CTRL:0xffe3,ALT:0xffe9,SHIFT:0xffe1};
        const send = (sym, down) => rfb.sendKey(sym, "Unidentified", down);
        const tap = sym => { send(sym,true); send(sym,false); };
        if (msg.type === "key") {
          const sym = keys[msg.key] || modifiers[msg.key];
          if (!sym) return;
          if (typeof msg.down === "boolean") send(sym,msg.down);
          else tap(sym);
        } else if (msg.type === "chord" && Array.isArray(msg.keys)) {
          const pressed = [];
          for (const name of msg.keys) {
            const sym = modifiers[name] || (name.length === 1 ? name.toLowerCase().codePointAt(0) : keys[name]);
            if (!sym) continue;
            send(sym,true); pressed.push(sym);
          }
          for (const sym of [...pressed].reverse()) send(sym,false);
        } else if (msg.type === "text" && typeof msg.text === "string") {
          const held = [];
          for (const name of (Array.isArray(msg.modifiers) ? msg.modifiers : [])) {
            if (modifiers[name]) { send(modifiers[name],true); held.push(modifiers[name]); }
          }
          for (const ch of msg.text) {
            const cp = ch.codePointAt(0);
            tap(cp <= 0xff ? cp : (0x01000000 | cp));
          }
          for (const sym of held.reverse()) send(sym,false);
        }
      };
    } catch (_) { showToast("Could not start the phone keyboard connection."); }
  };

  const openHelp = () => {
    closeMenu();
    $("helpOverlay").classList.remove("hidden");
    $("closeHelpBtn").focus();
  };
  const closeHelp = () => $("helpOverlay").classList.add("hidden");

  $("connectBtn").addEventListener("click", async () => {
    try { if (!document.fullscreenElement) $("appShell").requestFullscreen().catch(() => {}); } catch (_) {}
    if (!cfg.apiBase || !cfg.websocketBase) {
      setHint("Connection URLs are missing from config.js.");
      return;
    }
    const pin = $("tokenInput").value.trim();
    if (!/^\d{4,8}$/.test(pin)) {
      setHint("Enter your 4–8 digit desktop PIN.");
      $("tokenInput").focus();
      return;
    }
    const button = $("connectBtn");
    button.disabled = true;
    button.textContent = "CONNECTING…";
    setHint("Verifying your desktop PIN…");
    try {
      const response = await fetch(cfg.apiBase.replace(/\/$/, "") + "/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin }),
        cache: "no-store"
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Session unavailable (HTTP " + response.status + ")");
      sessionToken = data.session_token;
      if (!sessionToken) throw new Error("The server did not issue a session token.");
      $("tokenInput").value = "";
      const { default: RFB } = await import("https://cdn.jsdelivr.net/gh/novnc/noVNC@v1.5.0/core/rfb.js");
      if (!RFB) throw new Error("Remote viewer module could not load.");
      $("welcome").classList.add("hidden");
      $("viewer").classList.remove("hidden");
      document.body.classList.add("in-workspace");
      $("screenLoading").classList.remove("hidden");
      const wsUrl = cfg.websocketBase.replace(/\/$/, "") + "/?token=" + encodeURIComponent(sessionToken);
      rfb = new RFB($("screen"), wsUrl);
      rfb.scaleViewport = fitToScreen;
      rfb.resizeSession = false;
      rfb.showDotCursor = false;
      rfb.addEventListener("connect", () => {
        $("screenLoading").classList.add("hidden");
        showToast("Remote desktop ready");
      });
      rfb.addEventListener("disconnect", event => {
        $("screenLoading").classList.remove("hidden");
        showToast((event.detail && event.detail.reason) || "Remote session ended");
      });
      rfb.addEventListener("credentialsrequired", () => showToast("The VNC server requested a password."));
      closeMenu();
    } catch (error) {
      setHint(error && error.message ? error.message : String(error));
      button.disabled = false;
      button.innerHTML = '<span>TRY AGAIN</span><b>→</b>';
    }
  });

  $("menuBtn").addEventListener("click", event => {
    event.stopPropagation();
    const menu = $("appMenu");
    const opening = !menu.classList.contains("open");
    menu.classList.toggle("open", opening);
    $("menuBtn").setAttribute("aria-expanded", String(opening));
  });
  $("appMenu").addEventListener("click", event => {
    const item = event.target.closest("[data-action]");
    if (!item) return;
    const action = item.dataset.action;
    closeMenu();
    if (action === "fullscreen") toggleFullscreen();
    if (action === "fit") setFit(!fitToScreen);
    if (action === "input") openHelp();
    if (action === "phone-keyboard") pairPhoneKeyboard();
    if (action === "disconnect") disconnect();
  });
  $("closeHelpBtn").addEventListener("click", closeHelp);
  $("helpDoneBtn").addEventListener("click", closeHelp);
  $("helpOverlay").addEventListener("click", event => {
    if (event.target === $("helpOverlay")) closeHelp();
  });
  document.addEventListener("click", event => {
    if (!$("appMenu").contains(event.target) && event.target !== $("menuBtn")) closeMenu();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") { closeMenu(); closeHelp(); }
    if ((event.key === "f" || event.key === "F") && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
      event.preventDefault();
      toggleFullscreen();
    }
  });
  $("screen").addEventListener("contextmenu", event => event.preventDefault());
  $("loginPanel").addEventListener("submit", event => { event.preventDefault(); $("connectBtn").click(); });
})();
