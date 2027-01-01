(() => {
  "use strict";
  const cfg = window.UBUNTU_DESKTOP_CONFIG || {};
  const $ = id => document.getElementById(id);
  let rfb = null;
  let sessionToken = "";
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
