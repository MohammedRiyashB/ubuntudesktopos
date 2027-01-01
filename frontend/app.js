(() => {
  const cfg = window.UBUNTU_DESKTOP_CONFIG || {};
  const $ = id => document.getElementById(id);
  let rfb = null;

  const setStatus = (label, online) => {
    $("statusText").textContent = label;
    $("statusDot").classList.toggle("online", !!online);
  };

  const setHint = message => {
    $("hint").textContent = message;
  };

  $("connectBtn").addEventListener("click", async () => {
    if (!cfg.apiBase || !cfg.websocketBase) {
      setHint("Configuration missing: check frontend/config.js.");
      return;
    }

    const sessionToken = window.prompt(
      "Paste the temporary Kaggle DESKTOP_TOKEN. It will not be saved:"
    );
    if (!sessionToken) {
      setHint("Connection cancelled. Tap Connect desktop to try again.");
      return;
    }

    const button = $("connectBtn");
    button.disabled = true;
    button.textContent = "Checking session…";
    setStatus("Checking Kaggle session…", false);
    setHint("Contacting your Kaggle desktop session…");

    try {
      const response = await fetch(
        cfg.apiBase.replace(/\/$/, "") + "/session",
        { headers: { Authorization: "Bearer " + sessionToken } }
      );

      if (!response.ok) {
        let detail = "Session unavailable (HTTP " + response.status + ")";
        try {
          const body = await response.json();
          if (body.detail) detail = body.detail;
        } catch (_) {}
        throw new Error(detail);
      }

      setStatus("Loading desktop viewer…", false);
      setHint("Session verified. Loading the browser viewer…");

      // Load noVNC only after the click handler is already active. A CDN
      // failure can therefore be reported on screen instead of disabling
      // the entire frontend module before the button is wired.
      const module = await import(
        "https://cdn.jsdelivr.net/npm/@novnc/novnc@1.5.0/core/rfb.js"
      );
      const RFB = module.default;
      if (!RFB) throw new Error("The noVNC viewer module did not load.");

      const ws = cfg.websocketBase.replace(/\/$/, "") +
        "/?token=" + encodeURIComponent(sessionToken);

      $("welcome").classList.add("hidden");
      $("viewer").classList.remove("hidden");

      rfb = new RFB($("screen"), ws);
      rfb.scaleViewport = true;
      rfb.resizeSession = false;
      rfb.showDotCursor = true;

      rfb.addEventListener("connect", () => {
        setStatus("Connected", true);
        setHint("Desktop connected.");
      });
      rfb.addEventListener("disconnect", event => {
        const reason = event.detail && event.detail.reason;
        setStatus("Disconnected", false);
        setHint(reason ? "Desktop disconnected: " + reason : "Desktop disconnected.");
      });
      rfb.addEventListener("credentialsrequired", () => {
        setStatus("VNC authentication required", false);
        setHint("The VNC server requested a password. Check the Kaggle VNC configuration.");
      });
      setStatus("Connecting to Ubuntu…", false);
    } catch (error) {
      const message = error && error.message ? error.message : String(error);
      setHint("Connection error: " + message);
      button.disabled = false;
      button.textContent = "Try again ↗";
      setStatus("Connection failed", false);
    }
  });

  $("disconnectBtn").addEventListener("click", () => {
    if (rfb) rfb.disconnect();
    rfb = null;
    $("viewer").classList.add("hidden");
    $("welcome").classList.remove("hidden");
    $("connectBtn").disabled = false;
    $("connectBtn").textContent = "Connect desktop ↗";
    setStatus("Not connected", false);
    setHint("Disconnected. Tap Connect desktop to reconnect.");
  });

  $("fullscreenBtn").addEventListener("click", () => {
    if ($("screen").requestFullscreen) $("screen").requestFullscreen();
  });
})();
