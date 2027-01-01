import RFB from "https://cdn.jsdelivr.net/npm/@novnc/novnc@1.5.0/core/rfb.js";
(() => {
  const cfg = window.UBUNTU_DESKTOP_CONFIG || {};
  const $ = id => document.getElementById(id);
  let rfb = null;
  const setStatus = (label, online) => {
    $("statusText").textContent = label;
    $("statusDot").classList.toggle("online", !!online);
  };
  $("connectBtn").addEventListener("click", async () => {
    if (!cfg.apiBase || !cfg.websocketBase) {
      $("hint").textContent = "Set apiBase and websocketBase in frontend/config.js first.";
      return;
    }
    const sessionToken = window.prompt("Paste the temporary Kaggle DESKTOP_TOKEN. It will not be saved:");
    if (!sessionToken) return;
    const button = $("connectBtn");
    button.disabled = true; button.textContent = "Checking session…";
    try {
      const response = await fetch(cfg.apiBase.replace(/\/$/, "") + "/session", {
        headers: { Authorization: "Bearer " + sessionToken }
      });
      if (!response.ok) {
        let detail = "Session unavailable";
        try { detail = (await response.json()).detail || detail; } catch (_) {}
        throw new Error(detail);
      }
      $("welcome").classList.add("hidden");
      $("viewer").classList.remove("hidden");
      const ws = cfg.websocketBase.replace(/\/$/, "") + "/?token=" + encodeURIComponent(sessionToken);
      rfb = new RFB($("screen"), ws);
      rfb.scaleViewport = true;
      rfb.resizeSession = false;
      rfb.showDotCursor = true;
      rfb.addEventListener("connect", () => setStatus("Connected", true));
      rfb.addEventListener("disconnect", () => setStatus("Disconnected", false));
      setStatus("Connecting…", false);
    } catch (error) {
      $("hint").textContent = error.message || "Unable to connect.";
      button.disabled = false; button.textContent = "Try again ↗";
      setStatus("Connection failed", false);
    }
  });
  $("disconnectBtn").addEventListener("click", () => {
    if (rfb) rfb.disconnect();
    rfb = null;
    $("viewer").classList.add("hidden"); $("welcome").classList.remove("hidden");
    $("connectBtn").disabled = false; $("connectBtn").textContent = "Connect desktop ↗";
    setStatus("Not connected", false);
  });
  $("fullscreenBtn").addEventListener("click", () => {
    if ($("screen").requestFullscreen) $("screen").requestFullscreen();
  });
})();
