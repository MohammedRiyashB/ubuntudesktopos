(() => {
  "use strict";
  const cfg = window.UBUNTU_DESKTOP_CONFIG || {};
  const $ = id => document.getElementById(id);

  let rfb = null;
  let sessionToken = "";
  let audioSocket = null;
  let audioContext = null;
  let audioNextTime = 0;
  let soundEnabled = false;
  let phoneSocket = null;
  let toastTimer = null;

  const showToast = message => {
    const toast = $("toast");
    toast.textContent = message;
    toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.add("hidden"), 2800);
  };
  const setHint = message => { $("hint").textContent = message; };
  const closeMenu = () => {
    $("appMenu").classList.remove("open");
    $("menuBtn").setAttribute("aria-expanded", "false");
  };
  const setSoundMenu = enabled => {
    soundEnabled = !!enabled;
    $("soundLabel").textContent = soundEnabled ? "Disable Sound" : "Enable Sound";
    $("soundCheck").textContent = soundEnabled ? "✓" : "";
    $("menuBtn").setAttribute("aria-label", "Desktop controls");
  };
  const toggleFullscreen = async () => {
    try {
      if (!document.fullscreenElement) await $("appShell").requestFullscreen();
      else await document.exitFullscreen();
    } catch (_) {
      showToast("Fullscreen is not supported by this TV browser.");
    }
  };

  const stopSound = async () => {
    if (audioSocket) {
      try { audioSocket.close(); } catch (_) {}
      audioSocket = null;
    }
    if (audioContext) {
      try { await audioContext.close(); } catch (_) {}
      audioContext = null;
    }
    audioNextTime = 0;
    setSoundMenu(false);
  };

  const startSound = async () => {
    if (!sessionToken) { showToast("Connect the desktop first."); return; }
    try {
      const base = cfg.websocketBase.replace(/\/$/, "");
      const audioUrl = base + "/?token=" + encodeURIComponent(sessionToken) + "&channel=audio";
      audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 48000 });
      await audioContext.resume();
      audioNextTime = audioContext.currentTime + 0.06;
      audioSocket = new WebSocket(audioUrl);
      audioSocket.binaryType = "arraybuffer";
      audioSocket.onopen = () => {
        setSoundMenu(true);
        showToast("Desktop sound enabled");
      };
      audioSocket.onmessage = event => {
        if (!audioContext || !(event.data instanceof ArrayBuffer)) return;
        const pcm = new Int16Array(event.data);
        const frames = Math.floor(pcm.length / 2);
        if (!frames) return;
        const buffer = audioContext.createBuffer(2, frames, 48000);
        const left = buffer.getChannelData(0);
        const right = buffer.getChannelData(1);
        for (let i = 0; i < frames; i++) {
          left[i] = pcm[i * 2] / 32768;
          right[i] = pcm[i * 2 + 1] / 32768;
        }
        const source = audioContext.createBufferSource();
        source.buffer = buffer;
        source.connect(audioContext.destination);
        const duration = frames / 48000;
        const startAt = Math.max(audioContext.currentTime + 0.025, audioNextTime);
        source.start(startAt);
        audioNextTime = startAt + duration;
      };
      audioSocket.onerror = () => {
        showToast("Audio stream unavailable. Check that desktop audio is running.");
        stopSound();
      };
      audioSocket.onclose = () => {
        if (soundEnabled) {
          setSoundMenu(false);
          showToast("Desktop sound disconnected");
        }
      };
    } catch (error) {
      await stopSound();
      showToast("Could not enable desktop sound: " + (error.message || "audio is unavailable"));
    }
  };

  const toggleSound = async () => {
    closeMenu();
    if (soundEnabled || audioSocket) await stopSound();
    else await startSound();
  };

  const connectPhoneKeyboard = () => {
    const host = String(cfg.phoneKeyboardHost || "192.168.43.1").trim();
    if (!host || !rfb) return;
    try { if (phoneSocket) phoneSocket.close(); } catch (_) {}
    try {
      phoneSocket = new WebSocket("ws://" + host + ":8765/ws?role=tv");
      phoneSocket.onopen = () => showToast("Phone keyboard linked");
      phoneSocket.onerror = () => {
        // Phone input is optional; do not interrupt desktop mouse use.
        console.info("Phone keyboard is not reachable at", host);
      };
      phoneSocket.onmessage = event => {
        if (!rfb || typeof event.data !== "string") return;
        let message;
        try { message = JSON.parse(event.data); } catch (_) { return; }
        const keysyms = {
          ESC:0xff1b,TAB:0xff09,ENTER:0xff0d,SPACE:0x20,BACKSPACE:0xff08,DELETE:0xffff,
          INSERT:0xff63,HOME:0xff50,END:0xff57,PAGEUP:0xff55,PAGEDOWN:0xff56,
          UP:0xff52,DOWN:0xff54,LEFT:0xff51,RIGHT:0xff53,
          PRINTSCREEN:0xff61,SCROLLLOCK:0xff14,PAUSE:0xff13,CAPSLOCK:0xffe5,NUMLOCK:0xff7f,
          CTRL:0xffe3,CTRL_R:0xffe4,SHIFT:0xffe1,SHIFT_R:0xffe2,ALT:0xffe9,ALTGR:0xffea,
          META:0xffeb,MENU:0xff67,
          F1:0xffbe,F2:0xffbf,F3:0xffc0,F4:0xffc1,F5:0xffc2,F6:0xffc3,
          F7:0xffc4,F8:0xffc5,F9:0xffc6,F10:0xffc7,F11:0xffc8,F12:0xffc9,
          KP0:0xffb0,KP1:0xffb1,KP2:0xffb2,KP3:0xffb3,KP4:0xffb4,KP5:0xffb5,
          KP6:0xffb6,KP7:0xffb7,KP8:0xffb8,KP9:0xffb9,KP_DECIMAL:0xffae,
          KP_DIVIDE:0xffaf,KP_MULTIPLY:0xffaa,KP_SUBTRACT:0xffad,KP_ADD:0xffab,KP_ENTER:0xff8d,
          BACKQUOTE:0x60,MINUS:0x2d,EQUAL:0x3d,BRACKET_LEFT:0x5b,BRACKET_RIGHT:0x5d,
          BACKSLASH:0x5c,SEMICOLON:0x3b,QUOTE:0x27,COMMA:0x2c,PERIOD:0x2e,SLASH:0x2f
        };
        const sendKey = (sym, down) => rfb.sendKey(sym, "Unidentified", down);
        const tap = sym => { sendKey(sym, true); sendKey(sym, false); };
        const resolveKey = raw => {
          const name = String(raw || "").toUpperCase();
          if (keysyms[name]) return keysyms[name];
          if (/^[A-Z]$/.test(name)) return name.toLowerCase().charCodeAt(0);
          if (/^DIGIT[0-9]$/.test(name)) return name.slice(-1).charCodeAt(0);
          return 0;
        };
        if (message.type === "tap") {
          const sym = resolveKey(message.key);
          if (!sym) return;
          const held = [];
          const modifiers = {CTRL:0xffe3,SHIFT:0xffe1,ALT:0xffe9,ALTGR:0xffea};
          for (const name of (Array.isArray(message.modifiers) ? message.modifiers : [])) {
            const mod = modifiers[String(name).toUpperCase()];
            if (mod) { sendKey(mod, true); held.push(mod); }
          }
          tap(sym);
          for (const mod of held.reverse()) sendKey(mod, false);
        } else if (message.type === "key") {
          const name = String(message.key || "").toUpperCase();
          let sym = keysyms[name];
          if (!sym && /^[A-Z]$/.test(name)) sym = name.toLowerCase().charCodeAt(0);
          if (!sym && /^DIGIT[0-9]$/.test(name)) sym = name.slice(-1).charCodeAt(0);
          if (!sym) return;
          if (typeof message.down === "boolean") sendKey(sym, message.down);
          else tap(sym);
        } else if (message.type === "chord" && Array.isArray(message.keys)) {
          const down = [];
          for (const name of message.keys) {
            const upper = String(name).toUpperCase();
            let sym = keysyms[upper];
            if (!sym && /^[A-Z]$/.test(upper)) sym = upper.toLowerCase().charCodeAt(0);
            if (sym) { sendKey(sym, true); down.push(sym); }
          }
          for (const sym of down.reverse()) sendKey(sym, false);
        } else if (message.type === "text" && typeof message.text === "string") {
          for (const char of message.text) {
            const cp = char.codePointAt(0);
            tap(cp <= 0xff ? cp : (0x01000000 | cp));
          }
        }
      };
    } catch (error) {
      console.info("Phone keyboard connection could not start:", error);
    }
  };

  const disconnect = async () => {
    await stopSound();
    if (phoneSocket) { try { phoneSocket.close(); } catch (_) {} phoneSocket = null; }
    if (rfb) { try { rfb.disconnect(); } catch (_) {} }
    rfb = null;
    sessionToken = "";
    $("viewer").classList.add("hidden");
    $("bar").classList.add("hidden");
    $("welcome").classList.remove("hidden");
    $("screenLoading").classList.remove("hidden");
    $("connectBtn").disabled = false;
    $("connectBtn").innerHTML = "<span>CONNECT</span><b>→</b>";
    $("pinInput").value = "";
    document.body.classList.remove("in-workspace");
  };

  $("loginPanel").addEventListener("submit", async event => {
    event.preventDefault();
    if (!cfg.apiBase || !cfg.websocketBase) {
      setHint("Backend connection URLs are not configured.");
      return;
    }
    const pin = $("pinInput").value.trim();
    if (!/^\d{6}$/.test(pin)) {
      setHint("Enter exactly six digits.");
      $("pinInput").focus();
      return;
    }
    // Fullscreen is requested while the PIN form still has the user's activation.
    try { if (!document.fullscreenElement) $("appShell").requestFullscreen().catch(() => {}); } catch (_) {}
    const button = $("connectBtn");
    button.disabled = true;
    button.innerHTML = "<span>CONNECTING…</span>";
    setHint("Checking PIN and starting your desktop…");
    try {
      const response = await fetch(cfg.apiBase.replace(/\/$/, "") + "/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin }),
        cache: "no-store"
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Desktop connection failed.");
      sessionToken = data.session_token;
      if (!sessionToken) throw new Error("Backend did not return a session.");
      const { default: RFB } = await import("https://cdn.jsdelivr.net/gh/novnc/noVNC@v1.5.0/core/rfb.js");
      if (!RFB) throw new Error("Remote desktop viewer failed to load.");

      $("welcome").classList.add("hidden");
      $("viewer").classList.remove("hidden");
      $("bar").classList.remove("hidden");
      $("screenLoading").classList.remove("hidden");
      document.body.classList.add("in-workspace");

      const wsUrl = cfg.websocketBase.replace(/\/$/, "") + "/?token=" + encodeURIComponent(sessionToken);
      rfb = new RFB($("screen"), wsUrl);
      rfb.scaleViewport = true;
      rfb.resizeSession = false;
      rfb.showDotCursor = false;

      rfb.addEventListener("connect", () => {
        $("screenLoading").classList.add("hidden");
        $("screen").focus();
        showToast("Desktop connected");
        connectPhoneKeyboard();
      });
      rfb.addEventListener("disconnect", event => {
        $("screenLoading").classList.remove("hidden");
        const reason = event.detail && event.detail.reason;
        showToast(reason || "Desktop connection ended");
        if (phoneSocket) { try { phoneSocket.close(); } catch (_) {} phoneSocket = null; }
        if (audioSocket) stopSound();
      });
      rfb.addEventListener("credentialsrequired", () => showToast("The VNC server requested a password."));
      closeMenu();
    } catch (error) {
      setHint(error && error.message ? error.message : String(error));
      button.disabled = false;
      button.innerHTML = "<span>CONNECT</span><b>→</b>";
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
    const action = event.target.closest("[data-action]")?.dataset.action;
    if (!action) return;
    if (action === "fullscreen") { closeMenu(); toggleFullscreen(); }
    if (action === "sound") toggleSound();
  });
  document.addEventListener("click", event => {
    if (!$("appMenu").contains(event.target) && event.target !== $("menuBtn")) closeMenu();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") closeMenu();
  });
  $("screen").addEventListener("contextmenu", event => event.preventDefault());
  document.addEventListener("fullscreenchange", () => {
    if (rfb) rfb.scaleViewport = true;
  });
})();
