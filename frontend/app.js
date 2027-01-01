(() => {
  "use strict";
  const cfg = window.UBUNTU_DESKTOP_CONFIG || {};
  const $ = id => document.getElementById(id);
  let rfb = null;
  let fitToScreen = true;
  let toastTimer = null;

  const setStatus = (label, online = false) => {
    $("statusText").textContent = label;
    $("statusDot").classList.toggle("online", !!online);
    $("screenState").textContent = online ? "Stream connected" : label;
  };

  const setHint = message => { $("hint").textContent = message; };
  const showToast = message => {
    const toast = $("toast");
    toast.textContent = message;
    toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.add("hidden"), 2600);
  };

  const closeMenu = () => {
    $("appMenu").classList.add("hidden");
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
      if (!document.fullscreenElement) {
        await $("appShell").requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch (_) {
      showToast("Fullscreen is not available in this browser.");
    }
  };

  const disconnect = () => {
    if (rfb) {
      try { rfb.disconnect(); } catch (_) {}
    }
    rfb = null;
    $("viewer").classList.add("hidden");
    $("welcome").classList.remove("hidden");
    $("screenLoading").classList.remove("hidden");
    $("connectBtn").disabled = false;
    $("connectBtn").innerHTML = '<span>Connect desktop</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6"/></svg>';
    setStatus("Ready to connect", false);
    setHint("Connect to your running desktop session to continue.");
    document.body.classList.remove("in-workspace");
    showToast("Desktop disconnected");
  };

  const openHelp = () => {
    closeMenu();
    $("helpOverlay").classList.remove("hidden");
    $("closeHelpBtn").focus();
  };
  const closeHelp = () => $("helpOverlay").classList.add("hidden");

  $("connectBtn").addEventListener("click", async () => {
    if (!cfg.apiBase || !cfg.websocketBase) {
      setHint("Connection URLs are missing from config.js.");
      return;
    }

    const token = window.prompt("Enter the private desktop session token:");
    if (!token) return;

    const button = $("connectBtn");
    button.disabled = true;
    button.textContent = "Connecting…";
    setStatus("Checking session", false);
    setHint("Verifying your desktop session…");

    try {
      const response = await fetch(cfg.apiBase.replace(/\/$/, "") + "/session", {
        method: "GET",
        headers: { Authorization: "Bearer " + token },
        cache: "no-store"
      });
      if (!response.ok) {
        let message = "Session unavailable (HTTP " + response.status + ")";
        try { const data = await response.json(); if (data.detail) message = data.detail; } catch (_) {}
        throw new Error(message);
      }

      setStatus("Loading remote viewer", false);
      const { default: RFB } = await import("https://cdn.jsdelivr.net/gh/novnc/noVNC@v1.5.0/core/rfb.js");
      if (!RFB) throw new Error("Remote viewer module could not load.");

      $("welcome").classList.add("hidden");
      $("viewer").classList.remove("hidden");
      document.body.classList.add("in-workspace");
      $("screenLoading").classList.remove("hidden");

      const wsUrl = cfg.websocketBase.replace(/\/$/, "") + "/?token=" + encodeURIComponent(token);
      rfb = new RFB($("screen"), wsUrl);
      rfb.scaleViewport = fitToScreen;
      rfb.resizeSession = false;
      rfb.showDotCursor = false;

      rfb.addEventListener("connect", () => {
        $("screenLoading").classList.add("hidden");
        setStatus("Connected", true);
        showToast("Ubuntu desktop connected");
      });
      rfb.addEventListener("disconnect", event => {
        $("screenLoading").classList.remove("hidden");
        const reason = event.detail && event.detail.reason;
        setStatus("Disconnected", false);
        showToast(reason || "Desktop connection closed");
      });
      rfb.addEventListener("credentialsrequired", () => {
        setStatus("VNC authentication required", false);
        showToast("The VNC server requested a password.");
      });
      setStatus("Connecting to desktop", false);
      closeMenu();
    } catch (error) {
      const message = error && error.message ? error.message : String(error);
      setStatus("Connection failed", false);
      setHint(message);
      button.disabled = false;
      button.innerHTML = '<span>Try again</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6"/></svg>';
    }
  });

  $("menuBtn").addEventListener("click", event => {
    event.stopPropagation();
    const menu = $("appMenu");
    const opening = menu.classList.contains("hidden");
    menu.classList.toggle("hidden", !opening);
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

  $("fullscreenBtn").addEventListener("click", toggleFullscreen);
  $("closeHelpBtn").addEventListener("click", closeHelp);
  $("helpDoneBtn").addEventListener("click", closeHelp);
  $("helpOverlay").addEventListener("click", event => {
    if (event.target === $("helpOverlay")) closeHelp();
  });

  document.addEventListener("click", event => {
    if (!$("appMenu").contains(event.target) && event.target !== $("menuBtn")) closeMenu();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      closeMenu();
      closeHelp();
    }
    if ((event.key === "f" || event.key === "F") && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
      event.preventDefault();
      toggleFullscreen();
    }
  });
  document.addEventListener("fullscreenchange", () => {
    $("fullscreenBtn").setAttribute("aria-label", document.fullscreenElement ? "Exit fullscreen" : "Enter fullscreen");
  });

  // Let the browser deliver the full mouse button and wheel stream to noVNC.
  // Suppress only the browser's own context menu over the remote desktop.
  $("screen").addEventListener("contextmenu", event => event.preventDefault());
})();
