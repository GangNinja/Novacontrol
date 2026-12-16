/* ── NovaControl Web UI — Orchestrator ────────────────────────
 *
 *  This file is the entry point.  All logic lives in the modules
 *  loaded before it via <script> tags in index.html:
 *
 *    js/dom.js          — DOM utilities (byId, el, clearNode, …)
 *    js/state.js        — App state, API helpers, textForSpeech
 *    js/render-utils.js — Loading, error, run, richBullet, …
 *    js/render-explore.js — AI answer page, source rail, citations
 *    js/render-panels.js  — Chat, command, build, workflow, …
 *    js/voice.js        — Speech recognition & synthesis
 *    js/effects.js      — 3D background & card tilt
 *    app.js             — This file: event binding & init
 * ──────────────────────────────────────────────────────────── */

/* ── Chat Submit ──────────────────────────────────────────── */

function submitChat(options = {}) {
  if (byId("askButton").classList.contains("loading")) return; // ignore rapid double-sends (input is cleared below)
  const request = byId("chatInput").value.trim();
  if (!request) { showToast("Type a message first"); return; }
  state.lastQuery = request;
  state.pendingSpeak = Boolean(options.speak);
  byId("chatInput").value = "";
  // No onSuccess recording: the server already appends this turn to the shared
  // transcript inside the request path (handle_request), for every client — the
  // browser posting it too stored each message twice.
  run("chatStream", "chat", () => requestJson("/ask", { request }), "askButton", {
    loadingText: "Thinking through your question...",
    successToast: "Response ready",
    onError: () => {
      state.pendingSpeak = false;
      if (state.voiceMode === "conversation") setVoiceStatus("Voice ready");
    },
  });
}

/* ── Build freshness ──────────────────────────────────────── */

// There is no build step: the CSS/JS on disk ARE the product. A tab left open
// (or restored) across an edit therefore keeps rendering a build that no longer
// exists on the server, which is how an already-fixed layout keeps getting
// reported as broken. Every asset URL carries a content hash and the sidebar
// shows it as `UI v<hex>`; /health reports the SAME hash for the build being
// served right now. When they disagree, this page is old — say so instead of
// letting the reader debug a build that is gone.
const BUILD_CHECK_INTERVAL_MS = 60000;
let staleBuildReported = false;

function currentBuildId() {
  const stamp = byId("uiVersion");
  const match = stamp && /v([0-9a-f]{6,})/.exec(stamp.textContent || "");
  return match ? match[1] : "";
}

function watchForStaleBuild() {
  const check = async () => {
    if (staleBuildReported || document.hidden) return;
    const shown = currentBuildId();
    if (!shown) return;
    let served = "";
    try {
      const response = await fetch("/health", { headers: authHeaders() });
      if (!response.ok) return;
      served = String((await response.json()).ui_version || "");
    } catch (_) { return; } // offline or restarting: nothing to compare against
    if (!served || served.startsWith(shown)) return;
    staleBuildReported = true;
    reportStaleBuild(shown, served.slice(0, 8));
  };
  check();
  setInterval(check, BUILD_CHECK_INTERVAL_MS);
  // Coming back to the tab is the moment a stale page is most likely to be
  // read as current, so re-check then rather than waiting out the interval.
  window.addEventListener("focus", check);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
}

function reportStaleBuild(shown, served) {
  const stamp = byId("uiVersion");
  if (stamp) {
    stamp.dataset.stale = "true";
    stamp.textContent = `UI v${shown} — old, server has v${served}`;
    stamp.title = "This tab was loaded before the UI files changed, so it is rendering an old build. Reload to get the current one.";
  }
  showToastWithAction({
    message: `This tab is running an older UI build (v${shown}); the server now serves v${served}. Reload to get the current build.`,
    actionLabel: "Reload",
    seconds: 600,
    onAction: () => { window.location.reload(); },
  });
}

/* ── Tab Navigation ───────────────────────────────────────── */

function setupTabs() {
  document.querySelectorAll(".nav-item").forEach((button) => {
    button.addEventListener("click", () => {
      // Every panel is hidden by the same class, so the target panel must be
      // cleared of any stray state before it is shown: a panel left laid out
      // under another one is exactly the "pages stack under Command" failure.
      document.querySelectorAll(".nav-item").forEach((item) => item.classList.remove("active"));
      document.querySelectorAll(".panel").forEach((panel) => panel.classList.remove("active"));
      button.classList.add("active");
      byId(button.dataset.panel).classList.add("active");
      // Panels share ONE scroll container, so the position left behind by the
      // previous panel carries over: opening a second panel could land the
      // reader a thousand pixels down it, mid-card, with the panel heading
      // off-screen above. Every switch starts at the top.
      const workspace = document.querySelector(".workspace");
      if (workspace) workspace.scrollTop = 0;
      // Panel choice survives reloads; restored on init by restoreActivePanel().
      try { localStorage.setItem("novacontrol.activePanel", button.dataset.panel); } catch (_) { /* storage unavailable */ }
    });
  });
}

function restoreActivePanel() {
  let saved = "";
  try { saved = localStorage.getItem("novacontrol.activePanel") || ""; } catch (_) { /* storage unavailable */ }
  // "homePanel" is the Command tab's real id (the old "commandPanel" fallback
  // matched no element, so a first visit restored nothing and only worked
  // because index.html ships homePanel pre-activated).
  const target = saved && byId(saved) ? saved : "homePanel";
  const nav = document.querySelector(`.nav-item[data-panel="${target}"]`);
  if (nav) nav.click();
}

/* ── Action Button Bindings ────────────────────────────────── */

function setupActions() {
  byId("refreshButton").addEventListener("click", refreshStatus);

  byId("homeHealthButton").addEventListener("click", () => {
    document.querySelector('[data-panel="systemPanel"]').click();
    byId("systemHealthButton").click();
  });

  byId("commandPlanButton").addEventListener("click", () => {
    const command = byId("commandInput").value.trim();
    if (!command) { showToast("Type a command first"); return; }
    if (state.autoApproveRun) {
      window.runAutoApproved = window.runAutoApproved || {};
      window.runAutoApproved[command] = () => byId("commandRunButton").click();
    }
    run("commandOutput", "command", () => requestJson("/command/plan", { command }), "commandPlanButton");
  });

  // ── J.A.R.V.I.S panel: one tab, Desktop / Phone device switch ─
  // Same plan → approve → execute lifecycle as the Command panel, pinned to the
  // dedicated device endpoints so a phone phrase can never land on the desktop
  // controller (and vice versa) regardless of intent classification. The active
  // device chooses the endpoints, chips, and visibility of phone-only controls;
  // it persists across reloads like the sidebar tab does.
  // Approve And Run mirrors the Command panel: reuse the token from the last
  // preview of THIS command, re-plan once when it expired. It stays disabled
  // while the phone bridge is unpaired (the plan then carries no token and
  // execute would just bounce back the pairing plan); any token-bearing plan,
  // executed result, or available bridge report re-enables it.
  let jarvisDevice = "desktop";
  try {
    const storedDevice = localStorage.getItem("novacontrol.jarvisDevice");
    jarvisDevice = storedDevice === "phone" || storedDevice === "browser" ? storedDevice : "desktop";
  } catch (_) { /* storage unavailable */ }

  const jarvisPlanEndpoint = () =>
    jarvisDevice === "phone" ? "/phone/plan" : jarvisDevice === "browser" ? "/browser/plan" : "/desktop/plan";
  const jarvisExecuteEndpoint = () =>
    jarvisDevice === "phone" ? "/phone/execute" : jarvisDevice === "browser" ? "/browser/execute" : "/desktop/execute";

  const setJarvisRunAvailability = (data) => {
    const button = byId("jarvisRunButton");
    if (!button) return;
    const blocked = !!data && data.status === "waiting_for_phone_bridge";
    button.disabled = blocked;
    button.title = blocked ? "Pair a phone bridge first — see the next steps in the output" : "";
  };

  const jarvisPlan = () => {
    const command = byId("jarvisInput").value.trim();
    if (!command) { showToast("Type a command first"); return; }
    state.lastQuery = command;
    recordJarvisHistory(command, "planned", jarvisDevice);
    // Auto-approve & run: register the execute flow so renderCommand can fire it
    // the moment the planned (tokened) result renders — one click saved.
    // Desktop and browser plans always carry an approval token when runnable;
    // phone plans may be bridge-blocked with no token, so stay manual there.
    if (state.autoApproveRun && jarvisDevice !== "phone") {
      window.runAutoApproved = window.runAutoApproved || {};
      window.runAutoApproved[command] = jarvisRun;
    }
    const correlationId = newCorrelationId();
    run("jarvisOutput", "command", () => requestJson(jarvisPlanEndpoint(), { command, correlation_id: correlationId }), "jarvisPlanButton", {
      correlationId,
      onSuccess: (data) => setJarvisRunAvailability(data),
    });
  };
  const jarvisRun = () => {
    const command = byId("jarvisInput").value.trim();
    if (!command) { showToast("Type a command first"); return; }
    state.lastQuery = command;
    // ONE id for this execution: the body carries it so the server echoes it on
    // every progress frame. Without it the frames arrive under an id this page
    // never opened, land as a FOREIGN "working" activity that no local result
    // can close, and the companion keeps reporting an operation that is over.
    const correlationId = newCorrelationId();
    const execute = (token) => requestJson(jarvisExecuteEndpoint(), { command, approval_token: token, correlation_id: correlationId });
    run("jarvisOutput", "command", async () => {
      const stored = approvalFor(command);
      if (stored) {
        try { return await execute(stored); }
        catch (error) {
          if (!/token|expired|unknown/i.test(String(error.message || ""))) throw error;
          clearApproval(command); // consumed or expired — fall through and re-plan once
        }
      }
      const plan = await requestJson(jarvisPlanEndpoint(), { command });
      const fresh = plan?.approval?.token;
      if (!fresh) return plan; // not an executable action — show the planned result
      return execute(fresh);
    }, "jarvisRunButton", {
      correlationId,
      onSuccess: (data) => {
        setJarvisRunAvailability(data); // executed results re-enable
        if (data && data.status === "executed") {
          clearApproval(command);
          recordJarvisHistory(command, "executed", jarvisDevice);
        }
      },
    });
  };

  function setJarvisDevice(device) {
    jarvisDevice = device === "phone" ? "phone" : device === "browser" ? "browser" : "desktop";
    try { localStorage.setItem("novacontrol.jarvisDevice", jarvisDevice); } catch (_) { /* storage unavailable */ }
    const phone = jarvisDevice === "phone";
    const browser = jarvisDevice === "browser";
    byId("jarvisDeviceDesktop").classList.toggle("active", jarvisDevice === "desktop");
    byId("jarvisDeviceDesktop").setAttribute("aria-selected", String(jarvisDevice === "desktop"));
    byId("jarvisDevicePhone").classList.toggle("active", phone);
    byId("jarvisDevicePhone").setAttribute("aria-selected", String(phone));
    byId("jarvisDeviceBrowser").classList.toggle("active", browser);
    byId("jarvisDeviceBrowser").setAttribute("aria-selected", String(browser));
    document.querySelectorAll(".phone-only").forEach((node) => { node.hidden = !phone; });
    document.querySelectorAll(".browser-only").forEach((node) => { node.hidden = !browser; });
    document.querySelectorAll(".desktop-only").forEach((node) => { node.hidden = jarvisDevice !== "desktop"; });
    byId("jarvisInput").placeholder = phone
      ? "e.g. open whatsapp on my phone, or text mom saying running late"
      : browser
        ? "e.g. search the web for quantum computing, or navigate to wikipedia.org"
        : "e.g. open notepad and type hello world";
    byId("jarvisHint").textContent = phone
      ? "To connect: install Android platform-tools, enable USB debugging on the phone (Settings → About → tap Build number 7× → Developer options → USB debugging), plug it in over USB, then press Connect Phone and accept the prompt on the phone."
      : browser
        ? "Drive a real browser: \"search the web for quantum computing\" plans a search AND reads the top result titles + links back as the answer, or navigate to a site (\"navigate to wikipedia.org\"). Commands are planned first — nothing runs until you approve it (or enable auto-run in Settings)."
        : "Drive this PC: open apps/folders, chain steps (\"open steam and go to library and launch gta v\"), dictate into apps (\"open notepad and type hello\"), or say \"stop that\". Commands are planned first — nothing runs until you approve it (or enable auto-run in Settings).";
    byId("jarvisOutput").className = "friendly-output empty-state";
    byId("jarvisOutput").innerHTML =
      '<div class="empty-hint"><span class="empty-hint-icon">&#9654;</span> Preview an action to see exactly what will run before you approve it</div>';
    setJarvisRunAvailability(null);
  }

  byId("jarvisDeviceDesktop").addEventListener("click", () => setJarvisDevice("desktop"));
  byId("jarvisDevicePhone").addEventListener("click", () => setJarvisDevice("phone"));
  byId("jarvisDeviceBrowser").addEventListener("click", () => setJarvisDevice("browser"));
  byId("jarvisPlanButton").addEventListener("click", jarvisPlan);
  byId("jarvisRunButton").addEventListener("click", jarvisRun);
  byId("jarvisInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") jarvisPlan();
  });

  // Connect Phone: runs the bridge pairing flow (starts ADB and probes for
  // devices so the phone shows its authorization prompt). Its result has the
  // bridge-status shape, so it renders through the same dedicated renderer.
  byId("jarvisPhoneConnectButton").addEventListener("click", () =>
    run("jarvisOutput", "phoneStatus", () => requestJson("/phone/connect", {}), "jarvisPhoneConnectButton", {
      successToast: "Pairing flow run — accept the prompt on your phone if it appeared",
    }));
  // Bridge Status: GET /phone/status has a neither-plan-nor-execution shape, so
  // it renders through the dedicated phone-status renderer, not renderCommand.
  byId("jarvisPhoneStatusButton").addEventListener("click", () =>
    run("jarvisOutput", "phoneStatus", () => requestJson("/phone/status"), "jarvisPhoneStatusButton", {
      onSuccess: (data) => setJarvisRunAvailability(data),
    }));

  // Quick chips: fill the panel input and plan — same contract as typing it.
  document.querySelectorAll("[data-jarvis-desktop]").forEach((chip) => {
    chip.addEventListener("click", () => {
      byId("jarvisInput").value = chip.dataset.jarvisDesktop;
      jarvisPlan();
    });
  });
  document.querySelectorAll("[data-jarvis-phone]").forEach((chip) => {
    chip.addEventListener("click", () => {
      byId("jarvisInput").value = chip.dataset.jarvisPhone;
      jarvisPlan();
    });
  });
  document.querySelectorAll("[data-jarvis-browser]").forEach((chip) => {
    chip.addEventListener("click", () => {
      byId("jarvisInput").value = chip.dataset.jarvisBrowser;
      jarvisPlan();
    });
  });

  byId("jarvisHistoryClearButton").addEventListener("click", clearJarvisHistory);
  byId("jarvisHistoryList").addEventListener("click", (event) => {
    const target = event.target.closest("[data-delete-jarvis]");
    if (target) deleteJarvisHistoryEntry(target.dataset.deleteJarvis);
  });

  setJarvisDevice(jarvisDevice); // restore the persisted device on load
  renderJarvisHistory();
  setupJarvisVoice(jarvisPlan); // shares this scope's plan flow (input + endpoints)

  byId("commandRunButton").addEventListener("click", () => {
    const command = byId("commandInput").value.trim();
    if (!command) { showToast("Type a command first"); return; }
    // Approve And Run: reuse the token from the last preview of THIS command and
    // only re-plan (which mints a fresh token) when none is stored. A consumed or
    // expired token gets one automatic re-plan so a stale approval can't dead-end.
    const correlationId = newCorrelationId();
    const execute = (token) => requestJson("/command/execute", { command, approval_token: token, correlation_id: correlationId });
    run("commandOutput", "command", async () => {
      const stored = approvalFor(command);
      if (stored) {
        try { return await execute(stored); }
        catch (error) {
          if (!/token|expired|unknown/i.test(String(error.message || ""))) throw error;
          clearApproval(command); // consumed or expired — fall through and re-plan once
        }
      }
      const plan = await requestJson("/command/plan", { command });
      const fresh = plan?.approval?.token;
      if (!fresh) return plan; // not an executable desktop action — show the planned result
      return execute(fresh);
    }, "commandRunButton", {
      correlationId,
      onSuccess: (data) => {
        if (data && data.status === "executed") {
          clearApproval(command);
        }
      },
    });
  });

  byId("askButton").addEventListener("click", () => submitChat());
  byId("speakButton").addEventListener("click", speakLast);

  // Brain mode switch (Chat panel): hot-swaps local scratch ↔ local LLM on the
  // server; no restart. The switch reflects the persisted server mode.
  byId("brainModeSwitch").addEventListener("change", async () => {
    const mode = byId("brainModeSwitch").value;
    try {
      const result = await requestJson("/brain/mode", { mode });
      showToast(brainModeToast(result));
      await refreshStatus();
      // Selecting Cloud before configuring one shows the way to Settings.
      if (mode === "cloud" && !result.cloud?.configured) {
        document.querySelector('[data-panel="settingsPanel"]').click();
      }
    } catch (error) {
      showToast(String(error.message || error));
      await syncBrainSwitch();
    }
  });

  // Brain model picker (Chat panel): picks WHICH local Ollama model the brain
  // uses — not just on/off. Empty = auto-pick. The pick persists server-side
  // and never touches a configured cloud LLM.
  byId("brainModelSwitch").addEventListener("change", async () => {
    const model = byId("brainModelSwitch").value;
    try {
      const result = await requestJson("/brain/local/model", { model });
      showToast(localModelToast(result, model));
      await refreshStatus();
    } catch (error) {
      showToast(String(error.message || error));
      await syncBrainSwitch();
    }
  });

  // Clear Chat: wipe the visible thread, the server-side conversation memory
  // (the LLM's multi-turn context), AND the shared persisted transcript, so
  // every browser starts fresh — not just this one.
  byId("clearChatButton").addEventListener("click", async () => {
    try {
      localStorage.removeItem("novacontrol.chatHistory"); // pre-server copy, if any
    } catch (_) { /* storage unavailable */ }
    const stream = byId("chatStream");
    clearNode(stream);
    stream.classList.add("empty-state");
    stream.appendChild(el("div", "empty-hint", "Chat cleared. Ask something to start a new conversation."));
    try { await requestJson("/chat/clear", {}); } catch (_) { /* local-only fallback */ }
    showToast("Chat history cleared");
  });

  byId("exploreButton").addEventListener("click", () => {
    const topic = byId("exploreInput").value.trim();
    if (!topic) { showToast("Enter a topic to research"); return; }
    state.lastQuery = topic;
    byId("exploreOutput").scrollIntoView({ behavior: "smooth", block: "start" });
    // Same run() lifecycle as every other action: shared loading/error/toast/button
    // state. Live research steps arrive over the single /events/stream activity
    // channel (run() shows them under the scan-line) while this POST completes
    // with the finished report.
    const correlationId = newCorrelationId();
    run("exploreOutput", "explore", async () => {
      const body = { topic, include_videos: true, correlation_id: correlationId };
      if (state.lastExploredTopic) body.last_topic = state.lastExploredTopic;
      return requestJson("/explore", body);
    }, "exploreButton", {
      correlationId,
      loadingText: "Researching — live progress appears below...",
      successToast: "Research complete",
      onSuccess: (report) => {
        trackExploredTopic(topic);
        recordExploreHistory(topic); // a completed search is history; a failed one is not
      },
    });
  });

  byId("planButton").addEventListener("click", () => {
    const goal = byId("planInput").value.trim();
    if (!goal) { showToast("Describe a goal to plan"); return; }
    run("buildOutput", "build", () => requestJson("/plan", { goal }), "planButton");
  });

  byId("codePlanButton").addEventListener("click", () => {
    const goal = byId("codePlanInput").value.trim();
    if (!goal) { showToast("Describe what to code"); return; }
    const language = byId("codeLanguage").value || "python";
    run("buildOutput", "build", () => requestJson("/plan/code", { goal, language }), "codePlanButton");
  });

  byId("codeProjectButton").addEventListener("click", async () => {
    const goal = byId("codeProjectInput").value.trim();
    if (!goal) { showToast("Describe the project to build"); return; }
    const language = byId("codeLanguage").value || "python";
    const button = byId("codeProjectButton");
    button.disabled = true;
    button.textContent = "Drafting project…";
    try {
      const data = await requestJson("/build/project", { goal, language });
      renderBuild(byId("buildOutput"), data);
      byId("buildOutput").classList.remove("empty-state");
      showToast(data.ran_ok ? "Project verified — entry point ran clean" : "Project drafted (ran with issues — see trace)");
      refreshWorkspaceArtifacts();
    } catch (error) {
      renderError("buildOutput", error);
      showToast(String(error.message || error));
    } finally {
      button.disabled = false;
      button.textContent = "Plan The Project";
    }
  });

  // Workspace artifacts: load when the Build panel opens; the container also
  // refreshes after each save/project so the Run list stays live.
  const buildPanel = document.getElementById("buildPanel");
  if (buildPanel) {
    const observer = new MutationObserver(() => {
      if (buildPanel.classList.contains("active")) refreshWorkspaceArtifacts();
    });
    observer.observe(buildPanel, { attributes: true, attributeFilter: ["class"] });
  }

  byId("improveButton").addEventListener("click", () => {
    const goal = byId("improveInput").value.trim() || "make NovaControl code itself and improve";
    state.lastBuildGoal = goal;
    run("buildOutput", "workflow", () => requestJson("/improve/workflow", { goal }), "improveButton");
  });

  byId("previewButton").addEventListener("click", () => {
    const goal = byId("improveInput").value.trim() || state.lastBuildGoal || "improve NovaControl safely";
    state.lastBuildGoal = goal;
    run("buildOutput", "workflow", () => requestJson("/improve/preview", { goal }), "previewButton");
  });

  byId("approveButton").addEventListener("click", () => {
    const goal = byId("improveInput").value.trim() || state.lastBuildGoal || "improve NovaControl safely";
    state.lastBuildGoal = goal;
    // Reuse the preview generated for THIS goal (rememberPreview bound it); an
    // empty id means no reusable preview, so the server derives a fresh one.
    run("buildOutput", "workflow", () =>
      requestJson("/improve/approve", { goal, preview_id: previewFor(goal) }), "approveButton", {
      onSuccess: (data) => {
        if (data && data.status === "approved_and_applied") clearPreview(goal);
      },
    });
  });

  byId("learnButton").addEventListener("click", () => {
    const goal = byId("learnGoal").value.trim() || "improve NovaControl";
    const feedback = byId("learnFeedback").value.trim();
    run("learnOutput", "learn", () => requestJson("/learn", { goal, feedback }), "learnButton");
  });

  byId("trainButton").addEventListener("click", () => {
    const goal = byId("learnGoal").value.trim() || "improve NovaControl";
    const feedback = byId("learnFeedback").value.trim();
    run("learnOutput", "learn", () => requestJson("/train", { goal, feedback, iterations: 3 }), "trainButton");
  });

  byId("teachButton").addEventListener("click", () => {
    const fact = byId("teachInput").value.trim();
    if (!fact) { showToast("Type a fact for me to learn"); return; }
    run("learnOutput", "learn", () => requestJson("/knowledge/teach", { fact }), "teachButton", {
      onSuccess: () => { byId("teachInput").value = ""; },
    });
  });

  byId("knowledgeListButton").addEventListener("click", () =>
    run("learnOutput", "learn", () => requestJson("/knowledge"), "knowledgeListButton")
  );

  byId("systemHealthButton").addEventListener("click", () =>
    run("systemOutput", "health", () => requestJson("/system/health"), "systemHealthButton")
  );

  /* ── Phase 34: self-management controls ─────────────────────── */

  function fillIncidentOptions(incidents) {
    const select = byId("selfManagementIncident");
    if (!select) return;
    const previous = select.value;
    clearNode(select);
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = incidents.length
      ? "Choose an open incident"
      : "No open incidents";
    select.appendChild(placeholder);
    incidents.forEach((incident) => {
      const option = document.createElement("option");
      option.value = String(incident.id || "");
      option.textContent = `${incident.component || "component"} — ${incident.title || incident.id} (${incident.severity || "warning"})`;
      select.appendChild(option);
    });
    if (incidents.some((incident) => String(incident.id) === previous)) select.value = previous;
  }

  function fillActionOptions(actions) {
    const select = byId("selfManagementAction");
    if (!select) return;
    clearNode(select);
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = actions.length ? "Choose an action" : "No registered action";
    select.appendChild(placeholder);
    actions.forEach((action) => {
      const option = document.createElement("option");
      option.value = String(action.id || "");
      option.textContent = `${action.title || action.id}${action.approval_required ? " (approval required)" : ""}`;
      select.appendChild(option);
    });
    const first = actions.find((action) => action.available !== false) || actions[0];
    if (first) select.value = String(first.id || "");
  }

  async function refreshSelfManagement() {
    const data = await requestJson("/self-management");
    render("selfManagementStatus", data, "selfManagement");
    fillIncidentOptions(data.active_incidents || data.open_incidents || []);
    if (byId("selfManagementMode") && data.recovery && data.recovery.mode) {
      byId("selfManagementMode").value = data.recovery.mode;
    }
    return data;
  }
  window.refreshSelfManagement = refreshSelfManagement;

  byId("selfManagementRefreshButton").addEventListener("click", () =>
    run("selfManagementStatus", "selfManagement", () => refreshSelfManagement(), "selfManagementRefreshButton")
  );
  byId("selfManagementHistoryButton").addEventListener("click", () =>
    run("selfManagementOutput", "selfManagement", () => requestJson("/self-management/incidents?open_only=false&limit=20"), "selfManagementHistoryButton")
  );
  byId("selfManagementHealthButton").addEventListener("click", () =>
    run(
      "selfManagementStatus",
      "selfManagement",
      async () => {
        await requestJson("/self-management/health", {});
        return refreshSelfManagement();
      },
      "selfManagementHealthButton",
      { loadingText: "Probing components…" }
    )
  );
  byId("selfManagementInvestigateButton").addEventListener("click", () => {
    const incident = byId("selfManagementIncident").value;
    if (!incident) { showToast("Choose an incident first"); return; }
    run(
      "selfManagementOutput",
      "selfManagement",
      async () => {
        const result = await requestJson(`/self-management/incidents/${encodeURIComponent(incident)}/investigate`, {
          agent: byId("selfManagementAgentAdvisory").checked,
        });
        await refreshSelfManagement();
        return result;
      },
      "selfManagementInvestigateButton"
    );
  });
  byId("selfManagementRecommendButton").addEventListener("click", () => {
    const incident = byId("selfManagementIncident").value;
    if (!incident) { showToast("Choose an incident first"); return; }
    run(
      "selfManagementOutput",
      "selfManagement",
      async () => {
        const data = await requestJson(`/self-management/incidents/${encodeURIComponent(incident)}/recommend`, {});
        fillActionOptions(data.actions || []);
        await refreshSelfManagement();
        return data;
      },
      "selfManagementRecommendButton"
    );
  });
  byId("selfManagementRecoverButton").addEventListener("click", () => {
    const incident = byId("selfManagementIncident").value;
    const action = byId("selfManagementAction").value;
    if (!incident) { showToast("Choose an incident first"); return; }
    if (!action) { showToast("Recommend and choose an action first"); return; }
    run(
      "selfManagementOutput",
      "selfManagement",
      async () => {
        const result = await requestJson(`/self-management/incidents/${encodeURIComponent(incident)}/recover`, {
          action_id: action,
          approved: byId("selfManagementApproved").checked,
        });
        await refreshSelfManagement();
        return result;
      },
      "selfManagementRecoverButton"
    );
  });
  byId("selfManagementModeButton").addEventListener("click", () =>
    run("selfManagementOutput", "selfManagement", async () => {
      await requestJson("/self-management/policy", { mode: byId("selfManagementMode").value });
      return refreshSelfManagement();
    }, "selfManagementModeButton")
  );
  byId("selfManagementPauseButton").addEventListener("click", () =>
    run("selfManagementOutput", "selfManagement", async () => {
      await requestJson("/self-management/pause", { reason: "operator pause" });
      return refreshSelfManagement();
    }, "selfManagementPauseButton")
  );
  byId("selfManagementResumeButton").addEventListener("click", () =>
    run("selfManagementOutput", "selfManagement", async () => {
      await requestJson("/self-management/resume", {});
      return refreshSelfManagement();
    }, "selfManagementResumeButton")
  );
  byId("selfManagementMaintenancePreviewButton").addEventListener("click", () =>
    run("selfManagementOutput", "selfManagement", async () => {
      const result = await requestJson("/self-management/maintenance/preview", {});
      await refreshSelfManagement();
      return result;
    }, "selfManagementMaintenancePreviewButton")
  );
  byId("selfManagementMaintenanceRunButton").addEventListener("click", () =>
    run("selfManagementOutput", "selfManagement", async () => {
      const result = await requestJson("/self-management/maintenance/run", {
        approved: byId("selfManagementMaintenanceApproved").checked,
      });
      await refreshSelfManagement();
      return result;
    }, "selfManagementMaintenanceRunButton")
  );
  byId("selfManagementConfigSnapshotButton").addEventListener("click", () =>
    run("selfManagementOutput", "selfManagement", async () => {
      const result = await requestJson("/self-management/configuration/snapshot", {
        note: byId("selfManagementConfigNote").value.trim(),
      });
      await refreshSelfManagement();
      return result;
    }, "selfManagementConfigSnapshotButton")
  );
  byId("selfManagementConfigRestoreButton").addEventListener("click", () => {
    const version = Number(byId("selfManagementConfigVersion").value);
    if (!Number.isInteger(version) || version < 1) {
      showToast("Enter a stored configuration version");
      return;
    }
    run("selfManagementOutput", "selfManagement", async () => {
      const result = await requestJson("/self-management/configuration/restore", {
        version,
        approved: byId("selfManagementConfigApproved").checked,
      });
      await refreshSelfManagement();
      return result;
    }, "selfManagementConfigRestoreButton");
  });
  byId("hardenButton").addEventListener("click", () =>
    run("systemOutput", "health", () => requestJson("/system/harden"), "hardenButton")
  );
  byId("packageButton").addEventListener("click", () =>
    run("systemOutput", "generic", () => requestJson("/system/package"), "packageButton")
  );

  byId("saveSettingsButton").addEventListener("click", saveSettings);
  byId("clearCliButton").addEventListener("click", () => { byId("cliOutput").textContent = ""; });

  setupApiAccess(); // Settings → API access: paste/save the server's key

  // Cloud LLM card: populate the provider picker, wire connect/remove.
  setupCloudLlmCard();
  byId("cloudTestButton").addEventListener("click", () => testCloudLlm());
  byId("cloudConnectButton").addEventListener("click", () => connectCloudLlm());
  byId("cloudClearButton").addEventListener("click", () => removeCloudLlm());

  byId("clearTasksButton").addEventListener("click", () => clearAllTasks());
}

/* ── API access (Settings → API access) ───────────────────── */

let apiAccessHintShown = false;

function setApiKeyStatus(text, tone) {
  const node = byId("apiKeyStatus");
  if (!node) return;
  node.textContent = text || "";
  node.classList.toggle("is-ok", tone === "ok");
  node.classList.toggle("is-error", tone === "error");
}

// Ask the server whether the CURRENT key is accepted. /status is the cheapest
// authenticated read and the one the whole UI depends on.
async function verifyApiKey() {
  try {
    const payload = await requestJson("/status");
    const modules = payload && payload.app && Array.isArray(payload.app.modules) ? payload.app.modules.length : 0;
    setApiKeyStatus(`Full access — ${modules} modules available.`, "ok");
    return true;
  } catch (error) {
    setApiKeyStatus(`Key rejected: ${String(error.message || error)}`, "error");
    return false;
  }
}

// A credential change re-launches the page: every panel, the SSE channel and
// the companion bind their auth at boot, so a clean reload is the ONE path that
// leaves nothing stuck in its pre-unlock 401 state (the "some sections are
// missing until I refresh" report).
function reloadAfterApiKeyChange() {
  window.setTimeout(() => window.location.reload(), 350);
}

async function unlockApiAccess() {
  const input = byId("apiKeyInput");
  const key = input ? input.value.trim() : "";
  if (!key) {
    showToast("Paste the API key first");
    if (input) input.focus();
    return;
  }
  rememberApiKey(key);
  if (!(await verifyApiKey())) return;
  showToast("API key accepted — loading the full app");
  reloadAfterApiKeyChange();
}

function forgetApiAccess() {
  rememberApiKey("");
  setApiKeyStatus("Key cleared — reloading locked.", "error");
  // ?forget=1 also drops the short-lived local session cookie, so a local page
  // really locks instead of being re-issued a session by the reload.
  window.setTimeout(() => { window.location.href = "/?forget=1"; }, 350);
}

function setupApiAccess() {
  hydrateApiKey(); // a saved key unlocks the page before the first request
  byId("apiKeySaveButton").addEventListener("click", unlockApiAccess);
  byId("apiKeyForgetButton").addEventListener("click", forgetApiAccess);
  byId("apiKeyInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") unlockApiAccess();
  });
  // The sidebar field is the SAME credential, never a second one: saving there
  // persists it and reloads the panels that were locked.
  byId("tokenInput").addEventListener("change", async () => {
    const key = rememberApiKey(byId("tokenInput").value);
    if (!key) return;
    if (await verifyApiKey()) {
      showToast("API key accepted — loading the full app");
      reloadAfterApiKeyChange();
    }
  });
}

/* ── Recent Activity (Command Center timeline) ────────────── */

// The timeline lives in js/activity.js and is SERVER-fed: /activity seeds it,
// completion events on /events/stream append live. The old localStorage copy
// (ACTIVITY_KEY + recordActivity) is gone — the server journal is the source,
// so actions from every client (CLI, GUI, any tab) appear and nothing is
// duplicated per-browser.

/* ── Chat History (SERVER-persisted, shared by every browser) ── */

// The thread lives on the server (data/chat_transcript.json): GET /chat/history
// seeds the panel, POST /chat/history appends turns, /chat/clear wipes it. Any
// tab, browser, or client (CLI) sees the same conversation. A browser's old
// localStorage copy is migrated into the server thread exactly once.
const CHAT_MIGRATION_KEY = "novacontrol.chatHistoryMigrated";

// APPENDING a turn has exactly ONE owner: the server, which records the pair
// inside handle_request — the path the UI, the CLI and the GUI all take. The
// browser used to POST /chat/history as well, so every message was stored twice
// and rendered twice after a reload. The client only READS the thread (below)
// and migrates a pre-server localStorage copy into it, once per browser.

// Seed the chat panel from the SERVER thread, then (once per browser) merge in
// this browser's old localStorage copy so an upgrade does not lose history.
async function renderChatHistory() {
  const stream = byId("chatStream");
  if (!stream) return;
  let entries = [];
  try {
    const data = await requestJson("/chat/history");
    entries = Array.isArray(data.turns) ? data.turns : [];
  } catch (_) { /* unreachable server: nothing to seed */ }
  if (entries.length) {
    stream.classList.remove("empty-state");
    entries.forEach((entry) =>
      appendMessage(entry.role === "user" ? "user" : "assistant", entry.text, entry.route ? { route: entry.route } : undefined)
    );
  }
  await migrateLocalChatHistory(entries.length);
}

// One-time migration of this browser's localStorage thread into the server
// transcript (idempotent server-side per (role, text, at); the marker flag
// makes the common path free).
async function migrateLocalChatHistory(serverCount) {
  let migrated = null;
  try { migrated = localStorage.getItem(CHAT_MIGRATION_KEY); } catch (_) { /* no storage */ }
  if (migrated) return;
  let local = [];
  try {
    local = JSON.parse(localStorage.getItem("novacontrol.chatHistory") || "[]");
    if (!Array.isArray(local)) local = [];
  } catch (_) { local = []; }
  try {
    if (local.length) {
      const result = await requestJson("/chat/history", { action: "migrate", turns: local });
      // Rows the server did not already have now need rendering too.
      if (serverCount === 0 && result.imported > 0) {
        const stream = byId("chatStream");
        if (stream) {
          stream.classList.remove("empty-state");
          local.forEach((entry) =>
            appendMessage(entry.role === "user" ? "user" : "assistant", entry.text, entry.route ? { route: entry.route } : undefined)
          );
        }
      }
    }
    localStorage.setItem(CHAT_MIGRATION_KEY, "1");
  } catch (_) { /* no marker: migration retries next load (server-side dedupe keeps it safe) */ }
}

/* ── J.A.R.V.I.S command history ─────────────────────────── */

const JARVIS_HISTORY_KEY = "novacontrol.jarvisHistory";
const JARVIS_HISTORY_LIMIT = 30;

function loadJarvisHistory() {
  try {
    const parsed = JSON.parse(localStorage.getItem(JARVIS_HISTORY_KEY) || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

// Record one planned/executed JARVIS command. A repeat of the immediately
// preceding command updates that entry's status instead of duplicating it
// (plan → approve of the same command is one history row, promoted to executed).
function recordJarvisHistory(command, status, device) {
  const clean = String(command || "").trim();
  if (!clean) return;
  const entries = loadJarvisHistory();
  const last = entries[entries.length - 1];
  if (last && last.command === clean && last.device === device) {
    last.status = status;
    last.at = Date.now();
  } else {
    entries.push({ id: `jh${Date.now()}${Math.random().toString(36).slice(2, 7)}`, command: clean.slice(0, 200), status, device: device || "desktop", at: Date.now() });
  }
  try {
    localStorage.setItem(JARVIS_HISTORY_KEY, JSON.stringify(entries.slice(-JARVIS_HISTORY_LIMIT)));
  } catch (_) { /* storage unavailable — history lives for this session */ }
  renderJarvisHistory();
}

function deleteJarvisHistoryEntry(id) {
  const entries = loadJarvisHistory().filter((entry) => entry.id !== id);
  try { localStorage.setItem(JARVIS_HISTORY_KEY, JSON.stringify(entries)); } catch (_) { /* ignore */ }
  renderJarvisHistory();
}

function clearJarvisHistory() {
  try { localStorage.removeItem(JARVIS_HISTORY_KEY); } catch (_) { /* ignore */ }
  renderJarvisHistory();
  showToast("JARVIS history cleared");
}

function renderJarvisHistory() {
  const list = byId("jarvisHistoryList");
  if (!list) return;
  const entries = loadJarvisHistory();
  byId("jarvisHistory").hidden = entries.length === 0;
  clearNode(list);
  [...entries].reverse().forEach((entry) => {
    const row = el("div", "jarvis-history-row");
    row.title = "Click to reuse this command";
    const badge = el("span", `jarvis-history-device ${entry.device === "phone" ? "is-phone" : "is-desktop"}`, entry.device === "phone" ? "Phone" : "Desktop");
    const text = el("span", "jarvis-history-command", entry.command);
    const status = el("span", `jarvis-history-status is-${entry.status}`, entry.status);
    const remove = el("button", "jarvis-history-delete", "Delete");
    remove.type = "button";
    remove.setAttribute("aria-label", `Delete history entry: ${entry.command}`);
    remove.dataset.deleteJarvis = entry.id;
    row.append(badge, text, status, remove);
    row.addEventListener("click", (event) => {
      if (event.target === remove) return;
      byId("jarvisInput").value = entry.command;
      byId("jarvisInput").focus();
    });
    list.appendChild(row);
  });
}

// JARVIS voice mode: speak a command, it fills the input and immediately runs
// the same plan → preview the typed flow uses. Independent from the chat voice
// so the two mics never fight over the same recognizer instance.
function setupJarvisVoice(jarvisPlan) {
  const button = byId("jarvisVoiceButton");
  if (!button) return;
  const input = byId("jarvisInput");
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) {
    button.disabled = true;
    button.title = "Voice is not available in this browser";
    return;
  }
  const recognition = new Recognition();
  recognition.continuous = false;
  // Interim results are what make a failed attempt visible: without them the
  // input stays empty until the engine commits, and a silent miss looks like
  // a dead button.
  recognition.interimResults = true;
  recognition.lang = "en-US";
  let listening = false;
  let heardFinal = false;
  let blocked = "";
  let cancelled = false; // the user pressed Stop: an empty session is not a miss

  const resetButton = (label = "Voice") => {
    listening = false;
    button.classList.remove("listening");
    button.textContent = label;
    button.setAttribute("aria-pressed", "false");
  };

  recognition.onstart = () => {
    blocked = ""; // a successful mic acquisition clears a prior block
    heardFinal = false;
    listening = true;
    button.classList.add("listening");
    button.textContent = "Listening...";
    button.setAttribute("aria-pressed", "true");
  };

  recognition.onresult = (event) => {
    let finalText = "";
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      const alternative = event.results[index][0];
      if (event.results[index].isFinal) finalText += alternative.transcript;
      else if (input) input.value = alternative.transcript.trim();
    }
    // Spoken transcripts end in a period; that is sentence punctuation, not
    // part of the app name or payload.
    const transcript = finalText.trim().replace(/[.,!?;:]+$/, "");
    if (!transcript) return;
    heardFinal = true;
    if (input) input.value = transcript;
    jarvisPlan(); // spoken commands follow the exact same plan → approve path
  };

  recognition.onerror = (event) => {
    const code = event.error || "unknown";
    if (code === "aborted") return; // abort on the Stop click is intentional
    // Permission/device failures persist until the user fixes them; transient
    // ones (no speech, network) only explain this attempt.
    if (["not-allowed", "service-not-allowed", "security", "audio-capture"].includes(code)) {
      blocked = code;
      button.title = "Microphone blocked — allow mic access for this site, then reload";
    }
    if (code === "not-allowed" || code === "service-not-allowed") {
      showToast("Microphone blocked — allow mic access for this site, then retry");
    } else if (code === "no-speech") {
      showToast("No speech heard — press Voice and speak again");
    } else if (code === "network") {
      showToast("Speech service unreachable — check your connection and retry");
    } else if (code === "audio-capture") {
      showToast("No microphone found — connect one and retry");
    } else {
      showToast(`Voice input failed (${code}). Try again.`);
    }
  };

  recognition.onend = () => {
    const wasBlocked = blocked !== "";
    const heard = heardFinal;
    const stopped = cancelled;
    cancelled = false;
    resetButton(wasBlocked ? "Mic blocked" : "Voice");
    if (wasBlocked) return;
    // A session that ends without a single committed word (a silent miss, a
    // click on a denied mic, an immediate stop) must say so instead of
    // returning to "Voice" as if nothing happened.
    if (!heard && !stopped) showToast("No speech heard — press Voice and speak again");
  };

  button.addEventListener("click", () => {
    if (listening) {
      cancelled = true;
      try { recognition.abort(); } catch (_) { /* already stopped */ }
      return;
    }
    // Starting while the previous session is still closing throws
    // InvalidStateError, which used to be swallowed — the click did nothing.
    try { recognition.abort(); } catch (_) { /* nothing running */ }
    try {
      recognition.start();
    } catch (error) {
      const name = error && error.name ? String(error.name).toLowerCase() : "";
      if (name === "invalidstateerror") {
        setTimeout(() => { try { recognition.start(); } catch (_) { /* still closing */ } }, 200);
        return;
      }
      const denied = name === "notallowederror" || /permission/i.test((error && error.message) || "");
      button.textContent = denied ? "Mic blocked" : "Voice";
      showToast(
        denied
          ? "Microphone blocked — allow mic access for this site, then reload"
          : "Voice could not start. Allow microphone access and try again."
      );
    }
  });
}

/* ── Status & Settings ────────────────────────────────────── */

async function refreshStatus() {
  try {
    const status = await requestJson("/status");
    setStatus(`Ready | ${status.app.modules.length} modules`);
    updateMetrics(status);
    renderBrainStatus(status); // always-visible LLM provider/model card on the System panel
    await refreshModelRouting(); // Phase 33: live provider/model catalogue + controls
    if (window.refreshSelfManagement) {
      try { await window.refreshSelfManagement(); } catch (_) { /* card stays empty until opened */ }
    }
    renderBuildModelHint(status.app.brain); // Build tab: is a coding-capable model live?
    render("homeResult", status, "generic");
    renderActivityFeed();
    renderTaskList(status.app.tasks || []);
    if (window.NovaActivity) window.NovaActivity.setTasks(status.app.tasks || []);
    await syncBrainSwitch();
    await loadSettings();
    setApiKeyStatus(
      status.auth_enabled
        ? `Full access — ${status.app.modules.length} modules available.`
        : "No key required on this server (local access).",
      "ok"
    );
  } catch (error) {
    const message = String(error.message || error);
    const locked = /authentication required|bearer token/i.test(message);
    setStatus(locked ? "API key required — Settings → API access" : message);
    setApiKeyStatus(`Locked: ${message}`, "error");
    // One nudge per load: the sidebar field and the Settings card are the only
    // ways in, and a locked page otherwise just looks broken.
    if (locked && !apiKey() && !apiAccessHintShown) {
      apiAccessHintShown = true;
      showToast("API key required — paste it in Settings → API access");
    }
  }
}

/* Phase 33: read the LIVE adaptive-routing catalogue. This is a separate small
   read from /models/routing (not derived from /status) so provider health and
   controls reflect the routing layer itself. A failure leaves the card hidden
   rather than showing invented state. */
async function refreshModelRouting() {
  const container = byId("modelRoutingStatus");
  if (!container) return;
  try {
    const status = await requestJson("/models/routing");
    renderModelRouting(status);
  } catch (_) {
    clearNode(container);
  }
}

function showRoutingPreview(data) {
  const out = byId("modelRoutingPreview");
  if (!out) return;
  clearNode(out);
  const card = el("article", "info-card");
  const route = String((data && data.route) || "none");
  card.appendChild(el("h4", "", `Routing preview: ${route}`));
  card.appendChild(
    el(
      "p",
      "",
      data && data.deterministic
        ? "Handled by the local deterministic path; no model call is needed."
        : data && data.model
          ? `${String(data.model)} via ${String(data.provider_id || "provider")}`
          : "No compatible model is available for this task."
    )
  );
  (Array.isArray(data && data.rationale) ? data.rationale : []).slice(0, 6).forEach((reason) => {
    card.appendChild(el("p", "muted", String(reason)));
  });
  const rejected = (Array.isArray(data && data.candidates) ? data.candidates : [])
    .filter((candidate) => candidate && candidate.eligible === false)
    .slice(0, 4);
  rejected.forEach((candidate) => {
    const endpoint = candidate.endpoint || {};
    card.appendChild(
      el(
        "p",
        "muted",
        `Rejected ${String(endpoint.model || "model")}: ${(candidate.rejected_because || []).join("; ")}`
      )
    );
  });
  out.appendChild(card);
}

function setupModelRouting() {
  const container = byId("modelRoutingStatus");
  if (!container) return;
  container.addEventListener("click", async (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) return;
    try {
      if (target.id === "modelRoutingPreviewButton") {
        const text = byId("modelRoutingPrompt").value.trim();
        if (!text) { showToast("Enter a task to preview"); return; }
        const data = await requestJson("/models/routing/route", { text });
        // Refresh the catalogue BEFORE rendering the preview: the refresh
        // rebuilds #modelRoutingStatus, so rendering first erased the result
        // the operator had just asked for.
        await refreshModelRouting();
        showRoutingPreview(data);
        return;
      }
      if (target.id === "modelRoutingApplyButton") {
        const concurrency = Number(byId("modelRoutingConcurrency").value || 1);
        const capText = byId("modelRoutingCostCap").value.trim();
        await requestJson("/models/routing/config", {
          max_concurrency: concurrency,
          max_cost_per_request: capText === "" ? null : Number(capText),
        });
        showToast("Routing limits applied");
        await refreshModelRouting();
        return;
      }
      if (target.id === "modelRoutingPolicyActivate") {
        await requestJson("/models/routing/policy/activate", {});
        showToast("Learned routing policy activated");
        await refreshModelRouting();
        return;
      }
      if (target.id === "modelRoutingPolicyRollback") {
        await requestJson("/models/routing/policy/rollback", {});
        showToast("Routing policy rolled back");
        await refreshModelRouting();
        return;
      }
      const providerId = target.dataset ? target.dataset.providerToggle : "";
      if (providerId) {
        await requestJson("/models/routing/providers", {
          provider_id: providerId,
          enabled: target.dataset.providerEnabled === "true",
        });
        showToast("Provider setting applied");
        await refreshModelRouting();
      }
    } catch (error) {
      showToast(String(error.message || error));
    }
  });
}

/* Build tab model hint: tell the user BEFORE typing whether the coding agent
   is live (real model → draft-run-fix loop) or scaffolding only. */
function renderBuildModelHint(brain) {
  const container = byId("buildModelHint");
  if (!container) return;
  clearNode(container);
  const configured = !!(brain && brain.model_configured);
  const hint = el("p", "build-model-hint");
  if (configured) {
    const model = (brain && brain.model) || (brain && brain.provider) || "model";
    hint.appendChild(el("span", "pill ok", "Coding agent live"));
    hint.appendChild(el("span", "", ` Drafts with ${model}, runs the code, reads real errors, and fixes itself (up to 3 rounds).`));
  } else {
    hint.appendChild(el("span", "pill warn", "No coding model"));
    hint.appendChild(el("span", "", " Currently only a starter scaffold is possible. Connect Ollama or a cloud key in Settings → Cloud LLM to unlock the full coding agent."));
  }
  container.appendChild(hint);
}

/* ── Brain mode switch (Chat panel) ───────────────────────── */

// Keep the select in sync with the persisted server mode (survives reloads).
async function syncBrainSwitch() {
  try {
    const brain = await requestJson("/brain/mode");
    const select = byId("brainModeSwitch");
    if (select && brain.mode) select.value = brain.mode;
  } catch (_) { /* switch just keeps its last value */ }
  await syncBrainModelPicker();
}

// Populate the local-model picker with a FRESH probe every refresh, so models
// pulled after boot appear. Unreachable Ollama leaves one disabled hint row.
async function syncBrainModelPicker() {
  const picker = byId("brainModelSwitch");
  if (!picker) return;
  let models = [];
  let picked = "";
  try {
    const data = await requestJson("/brain/ollama/models");
    models = data.available || [];
    picked = data.picked || "";
  } catch (_) { /* picker falls back to the hint row */ }
  clearNode(picker);
  const auto = el("option", "", "Auto-pick");
  auto.value = "";
  picker.appendChild(auto);
  if (!models.length) {
    const none = el("option", "", "Ollama not running");
    none.value = "";
    none.disabled = true;
    picker.appendChild(none);
    picker.value = "";
    return;
  }
  for (const model of models) {
    const option = el("option", "", model);
    option.value = model;
    picker.appendChild(option);
  }
  picker.value = models.includes(picked) ? picked : "";
}

// Short, human confirmation for a local-model pick, honest about whether the
// swap took effect NOW (auto/llm with a live provider) or on the next switch.
function localModelToast(result, picked) {
  const label = picked ? picked : "auto-pick";
  if (result?.mode === "cloud") return `Local model saved (${label}) — cloud LLM stays active`;
  if (result?.mode === "scratch") return `Local model saved (${label}) — active when you leave Scratch`;
  if (result?.model) return `Local brain now on ${result.model}`;
  return `Local model saved (${label}) — starts with Ollama`;
}

// Short, human confirmation for the mode change based on the server's answer.
function brainModeToast(result) {
  const mode = result?.mode || "";
  if (mode === "scratch") return "Scratch brain active — answering locally";
  if (mode === "cloud") {
    return result.cloud?.configured
      ? `Cloud LLM active — ${result.cloud.label || result.cloud.provider}`
      : "Cloud LLM selected — configure a provider in Settings first";
  }
  if (mode === "llm") {
    return result.model
      ? `Local LLM active — ${result.model}`
      : "LLM mode saved — start Ollama to activate a model";
  }
  return "Auto mode — LLM when available, scratch otherwise";
}

/* ── Cloud LLM card (Settings panel) ──────────────────────── */

// Populate the provider picker from the server's preset registry (no secrets
// travel here), then reflect the configured cloud LLM in the status line.
let cloudPresets = [];

async function setupCloudLlmCard() {
  try {
    const { presets } = await requestJson("/brain/cloud/presets");
    cloudPresets = presets || [];
    const picker = byId("cloudProvider");
    clearNode(picker);
    for (const preset of cloudPresets) {
      const option = el("option", "", preset.label);
      option.value = preset.id;
      picker.appendChild(option);
    }
    // Switching providers updates the model placeholder to that provider's default.
    picker.addEventListener("change", () => {
      const preset = cloudPresets.find((row) => row.id === picker.value);
      if (preset) byId("cloudModel").placeholder = preset.default_model;
    });
    await refreshCloudStatus();
  } catch (_) {
    byId("cloudStatus").textContent = "Provider list unavailable";
  }
}

async function refreshCloudStatus() {
  try {
    const brain = await requestJson("/brain/mode");
    const cloud = brain.cloud || {};
    const status = byId("cloudStatus");
    if (cloud.configured) {
      status.textContent = `Active: ${cloud.label || cloud.provider}`
        + (cloud.api_key_hint ? ` — key ${cloud.api_key_hint}` : "");
    } else {
      status.textContent = "No cloud LLM configured";
    }
  } catch (_) { /* keep the last status line */ }
}

// Ping the picked provider with the PASTED key — one tiny completion through
// the exact construction the real connect uses, nothing persisted. The result
// lands in the cloud status line (and a toast), so a bad key never reaches
// the Connect button unchallenged.
async function testCloudLlm() {
  const provider = byId("cloudProvider").value;
  const apiKey = byId("cloudApiKey").value.trim();
  const model = byId("cloudModel").value.trim();
  const status = byId("cloudStatus");
  if (!provider) { showToast("Pick a cloud provider first"); return; }
  if (!apiKey) { showToast("Paste the API key you want to test first"); return; }
  const button = byId("cloudTestButton");
  button.disabled = true;
  const previous = button.textContent;
  button.textContent = "Testing...";
  status.textContent = `Pinging ${provider}...`;
  try {
    const result = await requestJson("/brain/cloud/test", { provider, api_key: apiKey, model });
    status.textContent = `Connection OK — ${result.label}${result.model ? ` (${result.model})` : ""}${result.sample ? ` — replied: “${result.sample}”` : ""}`;
    showToast("Connection OK — key works (not saved yet)");
  } catch (error) {
    status.textContent = String(error.message || error);
    showToast("Connection failed — see the status line");
  } finally {
    button.disabled = false;
    button.textContent = previous;
  }
}

async function connectCloudLlm() {
  const provider = byId("cloudProvider").value;
  const apiKey = byId("cloudApiKey").value.trim();
  const model = byId("cloudModel").value.trim();
  if (!provider) { showToast("Pick a cloud provider first"); return; }
  if (!apiKey) { showToast("Paste the provider's API key first"); return; }
  const button = byId("cloudConnectButton");
  button.disabled = true;
  try {
    const result = await requestJson("/brain/cloud", { provider, api_key: apiKey, model });
    byId("cloudApiKey").value = ""; // never linger in the DOM after install
    // Saving a key does NOT switch the brain (the server keeps the current
    // mode), so say what happened instead of implying the cloud is now live.
    showToast(result.mode === "cloud"
      ? brainModeToast(result)
      : `Cloud LLM saved — still answering locally until you pick Cloud LLM in the Brain switch`);
    await refreshCloudStatus();
    await refreshStatus(); // brain switch + AI Brain card follow the cloud mode
  } catch (error) {
    showToast(String(error.message || error));
  } finally {
    button.disabled = false;
  }
}

async function removeCloudLlm() {
  const button = byId("cloudClearButton");
  button.disabled = true;
  try {
    await requestJson("/brain/cloud/clear", {});
    byId("cloudApiKey").value = "";
    showToast("Cloud LLM removed — local brain active");
    await refreshCloudStatus();
    await refreshStatus();
  } catch (error) {
    showToast(String(error.message || error));
  } finally {
    button.disabled = false;
  }
}

async function loadSettings() {
  const settings = await requestJson("/settings");
  byId("approvalMode").value = settings.approval_mode || "ask";
  byId("detailedExplanations").checked = Boolean(settings.detailed_explanations);
  byId("includeVideos").checked = Boolean(settings.include_videos_in_explore);
  byId("autoApproveRun").checked = Boolean(settings.auto_approve_run);
  state.autoApproveRun = Boolean(settings.auto_approve_run);
}

async function saveSettings() {
  await run("settingsOutput", "settings", () =>
    requestJson("/settings", {
      approval_mode: byId("approvalMode").value,
      detailed_explanations: byId("detailedExplanations").checked,
      include_videos_in_explore: byId("includeVideos").checked,
      auto_approve_run: byId("autoApproveRun").checked,
    })
  , "saveSettingsButton");
}

/* ── Vision panel ────────────────────────────────────────── */

function setupVision() {
  const describe = () =>
    run("visionDescribeOutput", "generic", () => requestJson("/vision/describe", {}), "visionDescribeButton");
  byId("visionDescribeButton").addEventListener("click", describe);

  byId("visionClickButton").addEventListener("click", () => {
    const label = byId("visionClickInput").value.trim();
    if (!label) { showToast("Type what to click first"); return; }
    run("visionDescribeOutput", "visionClick", () => requestJson("/vision/click", { label }), "visionClickButton", {
      successToast: "Vision click executed",
    });
  });

  // ── Vision model card (semantic element location) ───────────────
  // Same key-storage shape as the chat cloud LLM: provider+key persist in the
  // gitignored data dir, /vision/status carries only a redacted tail.
  const renderVisionModelCard = (status) => {
    const configured = status && status.configured;
    byId("visionModelStatus").textContent = configured
      ? `configured: ${status.label} · ${status.model}${status.api_key_hint ? ` (key ${status.api_key_hint})` : ""}`
      : "not configured — OCR + landmarks";
    // Ollama needs no API key; hide the key field for it.
    byId("visionModelKeyField").hidden = byId("visionModelProvider").value === "ollama";
  };

  const refreshVisionModelCard = async () => {
    try { renderVisionModelCard((await requestJson("/vision/status")).vision_llm); }
    catch (_) { byId("visionModelStatus").textContent = "status unavailable"; }
  };

  byId("visionModelProvider").addEventListener("change", () => {
    byId("visionModelKeyField").hidden = byId("visionModelProvider").value === "ollama";
  });

  byId("visionModelConnectButton").addEventListener("click", async () => {
    const provider = byId("visionModelProvider").value;
    const body = { provider, model: byId("visionModelName").value.trim() };
    if (provider !== "ollama") body.api_key = byId("visionModelKey").value.trim();
    if (provider !== "ollama" && !body.api_key) { showToast("Paste the provider's API key first"); return; }
    try {
      const status = await requestJson("/vision/model", body);
      renderVisionModelCard(status);
      showToast(`Vision model connected: ${status.model}`);
    } catch (error) {
      showToast(String(error.message || error));
    }
  });

  byId("visionModelClearButton").addEventListener("click", async () => {
    try {
      const status = await requestJson("/vision/model/clear", {});
      renderVisionModelCard(status);
      byId("visionModelKey").value = "";
      showToast("Vision model removed — element location is OCR-only again");
    } catch (error) {
      showToast(String(error.message || error));
    }
  });

  refreshVisionModelCard();

  byId("visionStatusButton").addEventListener("click", async () => {
    try {
      const status = await requestJson("/vision/status");
      showToast(status.vision_model
        ? "Vision model wired — screen understanding is live"
        : "No vision model — using window probes and OCR landmarks (configure one in the Vision Model card)");
    } catch (error) {
      showToast(String(error.message || error));
    }
  });

  const renderBugs = (container, data) => {
    container.classList.remove("empty-state");
    container.innerHTML = "";
    const bugs = (data && data.bugs) || [];
    byId("bugOpenCount").textContent = bugs.length ? `(${data.open_count} open)` : "";
    if (!bugs.length) {
      container.innerHTML = '<div class="empty-hint"><span class="empty-hint-icon">&#10003;</span> No bugs recorded</div>';
      return;
    }
    bugs.forEach((bug) => {
      const row = el("div", "jarvis-history-row" + (bug.status === "fixed" ? " fixed" : ""));
      const main = el("div", "jarvis-history-main");
      const proof = bug.status === "fixed" && bug.details && bug.details.auto_resolved
        ? ` · auto-resolved ${String(bug.details.auto_resolved.resolved_at || "")}` +
          (bug.details.auto_resolved.changed_pct != null ? ` (screen changed ${bug.details.auto_resolved.changed_pct}%)` : "")
        : "";
      main.appendChild(el("span", "jarvis-history-text", bug.what));
      main.appendChild(el("span", "jarvis-history-meta", `${bug.where} · ${bug.when}${bug.status === "fixed" ? " · fixed" : ""}${proof}`));
      row.appendChild(main);
      if (bug.status !== "fixed") {
        const fixBtn = el("button", "jarvis-history-delete", "Mark fixed");
        fixBtn.type = "button";
        fixBtn.setAttribute("aria-label", `Mark bug fixed: ${bug.what}`);
        fixBtn.addEventListener("click", async () => {
          try {
            await requestJson(`/bugs/${bug.id}/fix`, {});
            showToast("Bug marked fixed");
            refreshBugs();
          } catch (error) { showToast(String(error.message || error)); }
        });
        row.appendChild(fixBtn);
      }
      container.appendChild(row);
    });
  };

  const refreshBugs = () =>
    run("bugList", "generic", () => requestJson("/bugs"), "bugRefreshButton", {
      loadingText: "Loading bugs…",
    });
  // render() would use renderGeneric; render the bug rows ourselves.
  byId("bugRefreshButton").addEventListener("click", async () => {
    try {
      renderBugs(byId("bugList"), await requestJson("/bugs"));
    } catch (error) {
      showToast(String(error.message || error));
    }
  });
  byId("bugClearFixedButton").addEventListener("click", async () => {
    try {
      const result = await requestJson("/bugs/clear-fixed", {});
      showToast(`Removed ${result.removed} fixed bug(s)`);
      refreshBugs();
    } catch (error) {
      showToast(String(error.message || error));
    }
  });
  refreshBugs();
}

/* ── Initialize ────────────────────────────────────────────── */

/* ── Trending Explore topics ──────────────────────────────── */

// The Explore panel's topic chips come from live top-story news (server-fed,
// rotating hourly, invalidated daily) — never a hardcoded list. The static
// HTML chips are the offline fallback and stay until real topics arrive.
//
// `force` is the panel's Refresh control: it asks the server to bypass its
// 30-minute cache AND hides the topics already on screen, so pressing it gives
// a different slice of today's headlines rather than waiting for a relaunch.
async function loadTrendingTopics(force = false) {
  const holder = byId("trendingChips");
  if (!holder) return;
  const button = byId("trendingRefreshButton");
  const shown = Array.from(holder.querySelectorAll(".trending-chip"))
    .map((chip) => (chip.textContent || "").trim())
    .filter(Boolean);
  if (button) {
    button.disabled = true;
    button.textContent = force ? "Refreshing…" : "Refresh news";
  }
  try {
    const params = new URLSearchParams({ count: "6" });
    if (force) {
      params.set("refresh", "true");
      if (shown.length) params.set("exclude", shown.join(","));
    }
    const data = await requestJson(`/explore/trending?${params.toString()}`);
    const topics = Array.isArray(data.topics) ? data.topics.filter((t) => typeof t === "string" && t.trim()) : [];
    setTrendingStatus(trendingStatusText(data));
    if (!topics.length) {
      // Feed unavailable: keep whatever is on screen (static chips on a cold
      // start) and say why rather than showing an empty card.
      if (force) showToast("News feed unavailable — keeping the topics on screen");
      return;
    }
    clearNode(holder);
    topics.forEach((topic) => {
      const chip = el("button", "example-chip trending-chip", topic);
      chip.type = "button";
      chip.title = "Research this topic";
      chip.addEventListener("click", () => {
        byId("exploreInput").value = topic;
        byId("exploreButton").click();
      });
      holder.appendChild(chip);
    });
    if (force) showToast("News topics refreshed");
  } catch (_) {
    // Offline or auth-less: the chips already on screen remain valid.
    if (force) {
      setTrendingStatus("Could not refresh — showing the topics already on screen.");
      showToast("Could not refresh news topics");
    }
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = "Refresh news";
    }
  }
}

function trendingStatusText(data) {
  const stamp = Number(data && (data.fetched_at || data.updated_at));
  if (!Number.isFinite(stamp) || stamp <= 0) return "";
  const when = new Date(stamp * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return `Headlines fetched at ${when}`;
}

function setTrendingStatus(text) {
  const node = byId("trendingStatus");
  if (node) node.textContent = text || "";
}

function setupExplorePanel() {
  setupExploreHistory();
  const refresh = byId("trendingRefreshButton");
  if (refresh) refresh.addEventListener("click", () => loadTrendingTopics(true));
  loadTrendingTopics();
}

/* ── Phase 35: Business Opportunities workspace ─────────────── */

let businessSelectedId = "";

function businessFilterParams() {
  const params = new URLSearchParams();
  const query = byId("businessSearch").value.trim();
  const stage = byId("businessStageFilter").value;
  const industry = byId("businessIndustryFilter").value.trim();
  if (query) params.set("q", query);
  if (stage) params.set("stage", stage);
  if (industry) params.set("industry", industry);
  params.set("limit", "100");
  return params;
}

async function refreshBusinessStatus() {
  const data = await requestJson("/business/status");
  const limits = data.limits || {};
  byId("businessStatus").textContent =
    `${data.opportunities ?? 0} stored opportunit${data.opportunities === 1 ? "y" : "ies"} · ` +
    `Explore ${data.research_provider_configured ? "configured" : "unavailable"} · ` +
    `score threshold ${limits.score_threshold ?? "?"} · ` +
    `research budget ${limits.max_research_runs_per_opportunity ?? "?"} run(s) · ` +
    `external actions executed: ${data.boundaries?.external_actions_executed ? "yes" : "no"}`;
  return data;
}

async function refreshBusinessList() {
  const data = await requestJson(`/business/opportunities?${businessFilterParams().toString()}`);
  render("businessList", data, "business");
  return data;
}

async function loadBusinessOpportunityDetail(id) {
  if (!id) return null;
  businessSelectedId = id;
  const data = await requestJson(`/business/opportunities/${encodeURIComponent(id)}`);
  render("businessDetail", data, "business");
  byId("businessEvidenceCard").hidden = false;
  byId("businessAssessCard").hidden = false;
  return data;
}
// Keep the implementation name distinct from the window entry point. A
// function declaration and its window property share one binding, so a
// wrapper that called loadBusinessOpportunity here would call itself and
// recurse until the page froze.
window.loadBusinessOpportunity = (id) =>
  run("businessDetail", "business", () => loadBusinessOpportunityDetail(id), null, {
    loadingText: "Loading opportunity evidence…",
  });

function businessNumberField(id, labelText) {
  const raw = byId(id).value.trim();
  if (!raw) return null;
  const value = Number(raw);
  if (!Number.isFinite(value) || value < 0) throw new Error(`${labelText} must be a non-negative number`);
  return value;
}

function businessListField(id) {
  return byId(id).value
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function businessAssessmentPayload() {
  // Only send fields the operator actually supplied. Sending a full object of
  // nulls would overwrite the assumptions already stored on the opportunity
  // when the form is blank, silently turning a complete assessment into a
  // missing-input one.
  const financial = {};
  const financialFields = {
    price: ["businessPrice", "Price"],
    units_per_month: ["businessUnits", "Units per month"],
    variable_cost_per_unit: ["businessVariable", "Variable cost"],
    fixed_monthly_costs: ["businessFixed", "Fixed monthly costs"],
    infrastructure_monthly: ["businessInfra", "Infrastructure cost"],
    marketing_monthly: ["businessMarketing", "Marketing cost"],
    customer_acquisition_cost: ["businessCac", "Customer acquisition cost"],
    customer_lifetime_months: ["businessLifetime", "Customer lifetime"],
    initial_investment: ["businessInitial", "Initial investment"],
    development_cost: ["businessDevelopment", "Development cost"],
  };
  Object.entries(financialFields).forEach(([key, [id, labelText]]) => {
    const value = businessNumberField(id, labelText);
    if (value !== null) financial[key] = value;
  });
  if (Object.keys(financial).length) financial.currency = byId("businessCurrency").value.trim() || "USD";

  const feasibility = {};
  const feasibilityFields = {
    operational_score: ["businessOperational", "Operational score"],
    legal_score: ["businessLegal", "Legal score"],
    technical_required_ram_gb: ["businessRequiredRam", "Required RAM"],
    technical_complexity: ["businessTechnicalComplexity", "Technical complexity"],
    execution_complexity: ["businessExecutionComplexity", "Execution complexity"],
  };
  Object.entries(feasibilityFields).forEach(([key, [id, labelText]]) => {
    const value = businessNumberField(id, labelText);
    if (value !== null) feasibility[key] = value;
  });
  if (byId("businessRequiresGpu").checked) feasibility.technical_requires_gpu = true;
  const legalBlockers = businessListField("businessLegalBlockers");
  const dependencies = businessListField("businessDependencies");
  if (legalBlockers.length) feasibility.legal_blockers = legalBlockers;
  if (dependencies.length) feasibility.dependency_risks = dependencies;

  const differentiation = businessNumberField("businessDifferentiation", "Differentiation");
  const payload = {};
  if (Object.keys(financial).length) payload.financial_inputs = financial;
  if (Object.keys(feasibility).length) payload.feasibility_inputs = feasibility;
  if (differentiation !== null) payload.assessment_inputs = { differentiation };
  return payload;
}

async function businessRefreshAfterMutation() {
  await refreshBusinessList();
  return requestJson(`/business/opportunities/${encodeURIComponent(businessSelectedId)}`);
}

window.businessAction = (action, opportunityId, extra = {}) => {
  if (!opportunityId) { showToast("Select an opportunity first"); return; }
  businessSelectedId = opportunityId;
  const reason = byId("businessReason").value.trim();
  const base = `/business/opportunities/${encodeURIComponent(opportunityId)}`;
  let path = base;
  let payload = {};
  let loadingText = "Updating opportunity…";
  if (action === "research") { path = `${base}/research`; loadingText = "Running Explore research…"; }
  else if (action === "assess") {
    path = `${base}/assess`;
    try { payload = businessAssessmentPayload(); } catch (error) { showToast(String(error.message || error)); return; }
    loadingText = "Computing evidence, feasibility and score…";
  }
  else if (action === "plan") { path = `${base}/experiments/plan`; loadingText = "Planning validation experiments…"; }
  else if (action === "evaluate") { path = `${base}/evaluate`; loadingText = "Deriving verdict from recorded evidence…"; }
  else if (action === "pause") { path = `${base}/pause`; payload = { reason }; }
  else if (action === "resume") { path = `${base}/resume`; payload = { reason }; }
  else if (action === "reject") {
    if (!reason) { showToast("Enter a rejection reason in Lifecycle reason"); return; }
    path = `${base}/reject`; payload = { reason };
  }
  else if (action === "archive") { path = `${base}/archive`; payload = { reason }; }
  else { showToast("Unknown business action"); return; }
  run("businessDetail", "business", async () => {
    await requestJson(path, payload);
    return businessRefreshAfterMutation();
  }, null, { loadingText });
};

window.businessExperiment = (action, opportunityId, extra = {}) => {
  if (!opportunityId || !extra.experimentId) { showToast("Select an experiment first"); return; }
  const base = `/business/opportunities/${encodeURIComponent(opportunityId)}/experiments/${encodeURIComponent(extra.experimentId)}`;
  let path = `${base}/approval`;
  let payload = { approved: Boolean(extra.approved), note: byId("businessReason").value.trim() };
  let loadingText = "Recording operator decision…";
  if (action === "experiment-outcome") {
    const outcome = window.prompt("What was the observed outcome? Do not record an outcome that was not measured.");
    if (!outcome) { showToast("Outcome was not recorded"); return; }
    path = `${base}/outcome`;
    payload = { outcome, result: { note: byId("businessReason").value.trim() } };
    loadingText = "Recording measured experiment outcome…";
  }
  run("businessDetail", "business", async () => {
    await requestJson(path, payload);
    return businessRefreshAfterMutation();
  }, null, { loadingText });
};

function setupBusinessOpportunities() {
  if (!byId("businessRefreshButton")) return;
  byId("businessRefreshButton").addEventListener("click", () =>
    run("businessList", "business", async () => {
      await refreshBusinessStatus();
      return refreshBusinessList();
    }, "businessRefreshButton")
  );
  byId("businessSearch").addEventListener("input", () => { refreshBusinessList().catch(() => {}); });
  byId("businessStageFilter").addEventListener("change", () => { refreshBusinessList().catch(() => {}); });
  byId("businessIndustryFilter").addEventListener("input", () => { refreshBusinessList().catch(() => {}); });
  byId("businessScanButton").addEventListener("click", () => {
    const query = byId("businessScanQuery").value.trim();
    if (!query) { showToast("Enter a discovery query"); return; }
    run("businessScanResults", "business", () => requestJson("/business/discovery/scan", {
      query,
      signal_type: byId("businessScanSignal").value,
      limit: 6,
    }), "businessScanButton", { loadingText: "Scanning permitted sources for signals…" });
  });
  byId("businessDiscoverButton").addEventListener("click", () => {
    const title = byId("businessTitle").value.trim();
    const problem = byId("businessProblem").value.trim();
    const solution = byId("businessSolution").value.trim();
    const sourceTitle = byId("businessSourceTitle").value.trim();
    const sourceUrl = byId("businessSourceUrl").value.trim();
    const sourceReference = byId("businessSourceReference").value.trim();
    if (!title || !problem || !solution) { showToast("Title, customer problem and proposed solution are required"); return; }
    if (!sourceTitle && !sourceUrl && !sourceReference) { showToast("Add a source URL or a named brief/reference"); return; }
    run("businessDetail", "business", async () => {
      const detail = await requestJson("/business/opportunities", {
        title,
        customer_problem: problem,
        proposed_solution: solution,
        target_audience: byId("businessAudience").value.trim(),
        industry: byId("businessIndustry").value.trim(),
        category: byId("businessCategory").value.trim(),
        description: byId("businessDescription").value.trim(),
        signal_type: byId("businessSignal").value,
        source_title: sourceTitle,
        source_url: sourceUrl,
        source_reference: sourceReference,
      });
      businessSelectedId = detail.id;
      await refreshBusinessList();
      byId("businessEvidenceCard").hidden = false;
      byId("businessAssessCard").hidden = false;
      return detail;
    }, "businessDiscoverButton", { loadingText: "Recording sourced opportunity…" });
  });
  byId("businessEvidenceButton").addEventListener("click", () => {
    if (!businessSelectedId) { showToast("Select an opportunity first"); return; }
    let value = {};
    const rawValue = byId("businessEvidenceValue").value.trim();
    if (rawValue) {
      try { value = JSON.parse(rawValue); } catch (_) { showToast("Value must be valid JSON"); return; }
      if (!value || typeof value !== "object" || Array.isArray(value)) { showToast("Value must be a JSON object"); return; }
    }
    const claim = byId("businessEvidenceClaim").value.trim();
    if (!claim) { showToast("Enter the evidence claim"); return; }
    run("businessDetail", "business", async () => {
      await requestJson(`/business/opportunities/${encodeURIComponent(businessSelectedId)}/evidence`, {
        kind: byId("businessEvidenceKind").value,
        quality: byId("businessEvidenceQuality").value,
        claim,
        source_title: byId("businessEvidenceSourceTitle").value.trim(),
        source_url: byId("businessEvidenceSourceUrl").value.trim(),
        source_reference: byId("businessEvidenceSourceReference").value.trim(),
        supplied_by: byId("businessEvidenceSuppliedBy").value.trim(),
        confidence: byId("businessEvidenceConfidence").value,
        value,
      });
      return businessRefreshAfterMutation();
    }, "businessEvidenceButton", { loadingText: "Recording evidence and provenance…" });
  });
  byId("businessAssessButton").addEventListener("click", () => window.businessAction("assess", businessSelectedId));
  byId("businessPlanButton").addEventListener("click", () => window.businessAction("plan", businessSelectedId));
  byId("businessEvaluateButton").addEventListener("click", () => window.businessAction("evaluate", businessSelectedId));
  refreshBusinessStatus().catch(() => {});
  refreshBusinessList().catch(() => {});
}

setupTabs();
setupActions();
setupBusinessOpportunities();
setupModelRouting(); // Phase 33: real provider/model routing controls
setupVision();
setupOperations(); // Phase 30: the persistent board reads real stored state
watchForStaleBuild(); // a tab left open across an edit is rendering an old build
setupRoutingExplorer();
setupNovaForge(); // Forge Mission Control: session polling + real frames
setupVoice();
setupCompanion(); // Extra 1: the animated companion, driven by the real events above
setupAtrium(); // Extra 2: the isometric workspace map, bound before the saved panel is restored
if (window.NovaOrbs) window.NovaOrbs.mount(); // Extra 4: four orbs, one activity adapter
restoreActivePanel(); // must run after setupTabs binds the nav clicks
renderChatHistory();
connectActivitySource(); // one live activity channel for the whole page
loadActivityFromServer(); // seed the timeline from the server journal
setupExplorePanel(); // Explore chips from today's news + research history
refreshStatus();
setupTelemetrySection(); // Command Center metric cards + NOVA CORE indicator
startTelemetry(); // one poll loop feeds both, paused while the tab is hidden
