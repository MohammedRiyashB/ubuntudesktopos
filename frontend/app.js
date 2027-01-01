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
    const host = window.prompt("Enter your phone hotspot IP address (shown by the Termux keyboard server):");
    if (!host) return;
    const address = host.trim().replace(/^https?:\\/\\//, "").replace(/\\/$/, "");
    if (!/^[a-zA-Z0-9.:-]+$/.test(address)) { showToast("Invalid phone IP address."); return; }
    try { if (phoneSocket) phoneSocket.close(); } catch (_) {}
    try {
      phoneSocket = new WebSocket("ws://" + address + ":8765/ws?role=tv");
      phoneSocket.onopen = () => showToast("Phone keyboard connected");
      phoneSocket.onclose = () => showToast("Phone keyboard disconnected");
      phoneSocket.onerror = () => showToast("Phone keyboard connection failed. Check same hotspot and TV browser local-network permissions.");
      phoneSocket.onmessage = event => {
        if (!rfb || typeof event.data !== "string") return;
        let msg;
        try { msg = JSON.parse(event.data); } catch (_) { return; }
        const keys = {ESC:0xff1b,TAB:0xff09,ENTER:0xff0d,SPACE:0x20,UP:0xff52,DOWN:0xff54,LEFT:0xff51,RIGHT:0xff53,HOME:0xff50,END:0xff57,PGUP:0xff55,PGDN:0xff56,DEL:0xffff,CTRL:0xffe3,ALT:0xffe9,F1:0xffbe,F2:0xffbf,F5:0xffc2};
        if (msg.type === "key") {
          if (msg.key === "CTRL_ALT_T") {
            [0xffe3,0xffe9,0x74].forEach(k => { rfb.sendKey(k,"Unidentified",true); rfb.sendKey(k,"Unidentified",false); });
          } else if (keys[msg.key]) {
            const k = keys[msg.key]; rfb.sendKey(k,"Unidentified",true); rfb.sendKey(k,"Unidentified",false);
          }
        } else if (msg.type === "text" && typeof msg.text === "string") {
          for (const ch of msg.text) {
            const cp = ch.codePointAt(0), sym = cp <= 0xff ? cp : (0x01000000 | cp);
            rfb.sendKey(sym,"Unidentified",true); rfb.sendKey(sym,"Unidentified",false);
          }
        }
      };
    } catch (_) { showToast("Could not start phone keyboard connection."); }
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
