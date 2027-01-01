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
  let toastTimer = null;
  let keyboardShift = false;
  let keyboardNumbers = false;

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
      audioContext = new (window.AudioContext || window.webkitAudioContext)();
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
          if (audioContext) { try { audioContext.close(); } catch (_) {} audioContext = null; }
          audioSocket = null;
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

  const setKeyboardOpen = open => {
    const panel = $("keyboardPanel");
    panel.classList.toggle("hidden", !open);
    const button = $(' [data-action="keyboard"]'.trim());
    if (button) button.setAttribute("aria-pressed", String(open));
    $("keyboardCheck").textContent = open ? "✓" : "";
    if (open) closeMenu();
    else {
      keyboardShift = false;
      $("keyboardKeys").querySelector('[data-key="shift"]').classList.remove("active");
    }
  };

  const sendDesktopKey = key => {
    if (!rfb) { showToast("Connect the desktop first."); return; }
    try {
      if (key === "shift") {
        keyboardShift = !keyboardShift;
        $("keyboardKeys").querySelector('[data-key="shift"]').classList.toggle("active", keyboardShift);
        return;
      }
      if (key === "123") {
        keyboardNumbers = !keyboardNumbers;
        $("keyboardNumbers").classList.toggle("hidden", !keyboardNumbers);
        return;
      }
      if (key === "space") key = " ";
      if (key === "backspace") {
        rfb.sendKey(0xff08);
      } else if (key === "enter") {
        rfb.sendKey(0xff0d);
      } else {
        const value = keyboardShift && key.length === 1 ? key.toUpperCase() : key;
        for (const char of value) rfb.sendKey(char.codePointAt(0));
      }
      if (keyboardShift) {
        keyboardShift = false;
        $("keyboardKeys").querySelector('[data-key="shift"]').classList.remove("active");
      }
      try { rfb.focus(); } catch (_) {}
    } catch (_) {
      showToast("Keyboard input is not available in this desktop session.");
    }
  };

  const disconnect = async () => {
    await stopSound();
    setKeyboardOpen(false);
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
      $("pinInput").value = "";
      const { default: RFB } = await import("https://cdn.jsdelivr.net/gh/novnc/noVNC@v1.5.0/core/rfb.js");
      if (!RFB) throw new Error("Remote desktop viewer failed to load.");

      $("welcome").classList.add("hidden");
      $("viewer").classList.remove("hidden");
      $("bar").classList.remove("hidden");
      $("screenLoading").classList.remove("hidden");
      document.body.classList.add("in-workspace");

      const wsUrl = cfg.websocketBase.replace(/\/$/, "") + "/?token=" + encodeURIComponent(sessionToken);
      rfb = new RFB($("screen"), wsUrl);
      // Explicitly keep all pointer input enabled for the TV's USB mouse.
      rfb.viewOnly = false;
      rfb.focusOnClick = true;
      rfb.clipViewport = false;
      rfb.dragViewport = false;
      rfb.scaleViewport = true;
      rfb.resizeSession = false;
      rfb.showDotCursor = false;

      rfb.addEventListener("connect", () => {
        $("screenLoading").classList.add("hidden");
        // noVNC exposes focus() to grab keyboard input for the remote X11 session.
        // A normal DOM focus on the wrapper alone is not enough on every TV browser.
        try { rfb.focus(); } catch (_) { $("screen").focus(); }
        showToast("Desktop connected");
      });
      rfb.addEventListener("disconnect", event => {
        $("screenLoading").classList.remove("hidden");
        const reason = event.detail && event.detail.reason;
        showToast(reason || "Desktop connection ended");
        if (audioSocket) stopSound();
        rfb = null;
        sessionToken = "";
        $("viewer").classList.add("hidden");
        $("bar").classList.add("hidden");
        $("welcome").classList.remove("hidden");
        $("connectBtn").disabled = false;
        $("connectBtn").innerHTML = "<span>CONNECT</span><b>→</b>";
        $("pinInput").value = "";
      });
      rfb.addEventListener("securityfailure", event => {
        const reason = event.detail && event.detail.reason;
        showToast(reason || "The remote desktop security handshake failed.");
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
    const actionButton = event.target.closest("[data-action]");
    const action = actionButton ? actionButton.dataset.action : "";
    if (!action) return;
    if (action === "fullscreen") { closeMenu(); toggleFullscreen(); }
    if (action === "keyboard") setKeyboardOpen($("keyboardPanel").classList.contains("hidden"));
    if (action === "sound") toggleSound();
  });
  document.addEventListener("click", event => {
    if (!$("appMenu").contains(event.target) && event.target !== $("menuBtn")) closeMenu();
  });
  $("keyboardClose").addEventListener("click", () => setKeyboardOpen(false));
  $("keyboardKeys").addEventListener("click", event => {
    const keyButton = event.target.closest("[data-key]");
    if (keyButton) sendDesktopKey(keyButton.dataset.key);
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      if (!$("keyboardPanel").classList.contains("hidden")) setKeyboardOpen(false);
      else closeMenu();
    }
  });
  $("screen").addEventListener("contextmenu", event => event.preventDefault());
  $("screen").addEventListener("pointerdown", () => {
    if (rfb) { try { rfb.focus(); } catch (_) {} }
  });
  window.addEventListener("focus", () => {
    if (rfb) { try { rfb.focus(); } catch (_) {} }
  });
  document.addEventListener("fullscreenchange", () => {
    if (rfb) {
      rfb.scaleViewport = true;
      try { rfb.focus(); } catch (_) {}
    }
  });
})();
