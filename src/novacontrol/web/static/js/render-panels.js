/* ── Chat Rendering ────────────────────────────────────────── */

function appendMessage(role, text, payload) {
  const stream = byId("chatStream");
  const message = el("article", `message ${role}`);
  message.appendChild(el("strong", "", role === "user" ? "You" : "NovaControl"));
  const body = el("div", "message-body");
  body.appendChild(renderMd(text)); // shared markdown renderer (dom.js)
  message.appendChild(body);
  if (payload) {
    const details = el("div", "pill-row");
    details.appendChild(el("span", "pill", payload.route || payload.decision?.intent || "response"));
    message.appendChild(details);
  }
  stream.appendChild(message);
  stream.scrollTop = stream.scrollHeight;
}

function renderChatResult(data) {
  const stream = byId("chatStream");
  clearNode(stream);
  stream.classList.remove("empty-state");
  // A running conversation: keep the user's question visible above the answer
  // instead of replacing the whole thread with just the latest answer page.
  if (state.lastQuery) appendMessage("user", state.lastQuery);

  // /ask answers travel in one flat envelope {route, intent, summary, data}:
  // `data` is the handler payload. Chat is a CONVERSATION, not an Explore page:
  // research answers render as a message bubble with the sourced answer text
  // and their source chips — the full report page (sections, sources rail,
  // follow-up chips) stays in the Explore panel where it belongs.
  const payload = data.data || data;

  if ((data.route === "desktop_automation" || payload.workflow?.actions) && payload.approval) {
    renderCommand(stream, payload);
    return;
  }

  if (looksLikeResearch(payload)) {
    renderResearchBubble(stream, payload);
    return;
  }

  const summary = cleanSummary(data); // shared extractor owns field precedence
  renderGeneralAiPage(stream, {
    query: state.lastQuery || "Ask NovaControl",
    summary,
    route: data.route || data.intent || "answer",
    payload,
  });
}

// Research answers INSIDE the conversation: the answer text as a markdown
// bubble (the shared extractor already prefers `answer` over `overview`) —
// the template builders structure it as an intro line, "**What it is:**" /
// "**Key points:**" headings and bullets, and renderMd renders those live.
// Under it: the source chips so every claim stays clickable, plus an
// "explore" hand-off chip that jumps to the Explore panel with the same
// topic pre-filled — the full report page (sections, sources rail, "Ask
// Next" chips) lives THERE, never duplicated inside the chat.
function renderResearchBubble(stream, report) {
  const answer = extractAnswerText(report, "");
  appendMessage(
    "assistant",
    answer || "I researched the topic but the sources returned nothing usable — try Explore for the full report.",
    { route: "explore" },
  );
  const bubble = stream.querySelector(".message.assistant:last-of-type");
  if (!bubble) return;
  if (report.source_chips?.length) bubble.appendChild(sourceChips(report.source_chips));
  const handoff = el("div", "pill-row");
  const chip = el("button", "explore-handoff", "explore");
  chip.type = "button";
  chip.title = "Open the full research report in Explore";
  chip.addEventListener("click", () => {
    // Hand off the ALREADY-FETCHED report: render it into the Explore output
    // directly (no second research round-trip), then switch to the panel.
    const output = byId("exploreOutput");
    if (output) {
      clearNode(output);
      output.classList.remove("empty-state");
      renderExplore(output, report);
      output.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    const nav = document.querySelector('.nav-item[data-panel="explorePanel"]');
    if (nav) nav.click();
  });
  handoff.appendChild(chip);
  bubble.appendChild(handoff);
}

// Request-understanding metadata, rendered under the question. This is SAFE
// OPERATIONAL metadata only: which component understood the request, the
// resolved intent, the measured confidence, the model (empty when none was
// needed) and the cost. The server never sends model reasoning, so there is no
// chain-of-thought here to leak — and none may be added.
function understandingMetaLine(nlu) {
  if (!nlu || !nlu.understanding) return null;
  const parts = [
    `Understanding: ${nlu.understanding}`,
    `Intent: ${label(nlu.intent || "unknown")}`,
    `Confidence: ${Math.round((nlu.confidence || 0) * 100)}%`,
    // "Not required" is the honest wording for the fast path: a request served
    // by the lightweight layers did not skip a model, it never needed one.
    `LLM: ${nlu.model || "Not required"}`,
  ];
  if (typeof nlu.latency_ms === "number") parts.push(`${nlu.latency_ms.toFixed(1)} ms`);
  if (nlu.requires_vision) parts.push("Vision");
  if (nlu.requires_confirmation) parts.push("Confirmation required");
  const row = el("div", "understanding-meta");
  parts.forEach((text) => row.appendChild(el("span", "understanding-meta-item", text)));
  row.title = nlu.reason || "How NovaControl understood this request.";
  return row;
}

function renderGeneralAiPage(target, { query, summary, route, payload }) {
  const layout = el("article", "ai-answer-layout");
  const main = el("div", "answer-main");
  main.appendChild(el("div", "query-chip", query));
  const understanding = understandingMetaLine(payload.nlu);
  if (understanding) main.appendChild(understanding);

  // Markdown-aware lead so scratch-brain answers render **bold** cleanly.
  const lead = el("div", "answer-lead");
  lead.appendChild(renderMd(summary));
  main.appendChild(lead);

  const section = el("section", "answer-section");
  section.appendChild(el("h3", "", label(route)));

  // The answer text already rendered in the lead above via the shared extractor
  // (summary) — never re-read payload.message/content here; only structure.
  if (payload.suggestions?.length) {
    const chips = el("div", "suggestion-row");
    payload.suggestions.forEach((suggestion) => {
      const button = el("button", "suggestion-chip", suggestion);
      button.type = "button";
      button.addEventListener("click", () => {
        byId("chatInput").value = suggestion;
        submitChat();
      });
      chips.appendChild(button);
    });
    section.appendChild(chips);
  } else if (payload.plan?.steps) {
    const list = el("ul", "");
    payload.plan.steps.forEach((step) => list.appendChild(richBullet(step.description || step.name || step.status)));
    section.appendChild(list);
  } else if (payload.sections?.length) {
    payload.sections.forEach((ps) => {
      const block = el("div", "reasoning-block");
      block.appendChild(el("h4", "", ps.title || "Reasoning"));
      const list = el("ul", "");
      (ps.items || []).forEach((item) => list.appendChild(richBullet(item)));
      block.appendChild(list);
      section.appendChild(block);
    });
  } else if (payload.actions) {
    const list = el("ul", "");
    payload.actions.forEach((action) => list.appendChild(richBullet(action.description || action.title)));
    section.appendChild(list);
  } else {
    section.appendChild(el("p", "", "I prepared the result in the local runtime."));
  }
  main.appendChild(section);

  if (payload.next_actions?.length) {
    const next = el("section", "answer-section");
    next.appendChild(el("h3", "", "Next Actions"));
    const list = el("ul", "");
    payload.next_actions.forEach((action) => list.appendChild(richBullet(action)));
    next.appendChild(list);
    main.appendChild(next);
  }

  const rail = el("aside", "source-rail");
  rail.appendChild(el("h3", "", "Context"));
  const card = el("div", "rail-card");
  card.appendChild(el("div", "rail-meta", "NovaControl"));
  card.appendChild(el("p", "", `Brain mode: ${payload.brain_mode || payload.provider || "local runtime"}.`));
  rail.appendChild(card);

  layout.appendChild(main);
  layout.appendChild(rail);
  target.appendChild(layout);
}

/* ── Approval Banner (shared by command + workflow) ────────── */

function approvalBanner(approval, doneTitle, doneText, tone) {
  // `tone` is the EXECUTION's verdict ("ok" | "warn" | "err"), never a guess
  // from the token: a consumed approval whose action failed is amber or red,
  // not green. Only a fully successful execution earns the "approved" skin.
  const executed = Boolean(approval && approval.approved);
  const skin = !executed
    ? "pending"
    : tone === "ok"
      ? "approved"
      : tone === "err"
        ? "failed"
        : "pending";
  const banner = el("div", `approval-banner ${skin}`);
  banner.appendChild(el("strong", "", executed ? doneTitle : "Approval needed"));
  // Once executed, drop the pre-approval caution text — it reads as if nothing ran yet.
  banner.appendChild(el("span", "", executed ? doneText : (approval.message || "")));
  return banner;
}

/* ── Execution status: ONE authority for the banner and the summary ────────

A token proves the operator authorized the plan. What actually happened is the
per-action result list and nothing else, so both the banner and the summary line
read this function: a consumed approval whose action failed can never render
"all planned actions completed", and a read-only discovery is reported as an
inspection, never as a completed desktop action. */
function executionStatus(data) {
  if (!data || !data.approval || !data.approval.approved) return null; // plan stage
  const results = Array.isArray(data.execution_results) ? data.execution_results : [];
  const planned = new Map((((data.workflow || {}).actions) || []).map((item) => [item.id, item]));
  const total = results.length;
  if (total === 0) {
    return {
      tone: "warn",
      title: "Approved — nothing was dispatched",
      detail: "The approval was consumed, but the workflow carried no action to run.",
      summary: "No action was dispatched.",
      // Nothing ran, so the server has no outcome to describe: state it plainly.
      serverSummary: false,
    };
  }
  const completed = results.filter((item) => item.status === "completed").length;
  const denied = results.filter((item) => item.status === "denied").length;
  const didNotRun = total - completed;
  const inspections = results.filter((item) => (planned.get(item.action_id) || {}).type === "uia_discover");
  // Discovery is an INSPECTION: it locates one control or refuses, and either
  // way it activated nothing — so it is never phrased as a completed action.
  if (inspections.length === total) {
    const discovery = (results[0].output || {}).discovery || {};
    const outcome = discovery.outcome || (completed === total ? "unique_match" : "");
    const element = (discovery.chosen || {}).element || {};
    if (completed === total && outcome === "unique_match") {
      const typed = element.name
        ? `'${element.name}'${element.control_type ? ` (${element.control_type})` : ""}`
        : "the requested control";
      return {
        tone: "ok",
        title: "Inspection complete — nothing was activated",
        detail: `Located ${typed}. Discovery is read-only: no keyboard, mouse or pattern action was performed.`,
        summary: "Discovery completed: unique match. Nothing was activated.",
        // The server words this as "Executed 1/1 action(s) successfully.", which
        // would read as a completed desktop action: discovery must say otherwise.
        serverSummary: false,
      };
    }
    return {
      tone: "err",
      title: "Inspection refused — nothing was activated",
      detail: `${outcome ? `${label(String(outcome).replace(/_/g, " "))}: ` : ""}${discovery.detail || results[0].error || "Discovery did not resolve one control."}`,
      summary: `Discovery completed: ${String(outcome || "no result").replace(/_/g, " ")}. Nothing was activated.`,
      serverSummary: false,
    };
  }
  if (completed === total) {
    return {
      tone: "ok",
      title: "Completed successfully",
      detail: `Approved and executed: all ${total} required action(s) completed.`,
      summary: `Executed ${completed}/${total} action(s) successfully.`,
      // The server's own summary can carry the answer itself (a browser search
      // composes "Top 6 web results: …" there), so keep it when it has one.
      serverSummary: true,
    };
  }
  if (completed > 0) {
    return {
      tone: "warn",
      title: "Partially completed",
      detail: `${completed} of ${total} action(s) completed; ${didNotRun} did not.`,
      summary: `Executed ${completed}/${total} action(s) successfully; ${didNotRun} did not complete.`,
      serverSummary: true,
    };
  }
  if (denied === total) {
    return {
      tone: "warn",
      title: "Refused",
      detail: `All ${total} action(s) were denied; nothing ran.`,
      summary: `Executed 0/${total} action(s): denied.`,
      serverSummary: true,
    };
  }
  return {
    tone: "err",
    title: "Failed",
    detail: `No action completed; ${didNotRun - denied} failed${denied ? `, ${denied} denied` : ""}.`,
    summary: `Executed 0/${total} action(s) successfully.`,
    serverSummary: true,
  };
}

/* ── Command Rendering ──────────────────────────────────────── */

// Control discovery is an INSPECTION: it must read as one. These helpers
// render the requested criteria and the typed outcome, and never reuse the
// "Action completed successfully" wording an executed action gets.
function discoveryCriteria(parameters) {
  const params = parameters || {};
  const rows = [];
  if (params.name) rows.push(["Name", params.name]);
  if (params.automation_id) rows.push(["Automation ID", params.automation_id]);
  if (params.control_type) rows.push(["Control type", params.control_type]);
  if (params.context && params.context.length) rows.push(["Dialog context", params.context.join(", ")]);
  if (params.operation) rows.push(["Required pattern", params.operation]);
  return rows;
}

function renderDiscoveryCard(action) {
  const card = el("article", "info-card discovery-card");
  card.appendChild(el("h4", "", "Control Discovery — inspection only"));
  card.appendChild(el("p", "", "Finds one control in the window observed at execution and returns its addressing evidence. It sends no keyboard or mouse input and performs no action."));
  discoveryCriteria(action.parameters).forEach(([key, value]) => {
    const row = el("p", "criteria-row");
    row.appendChild(el("strong", "", `${key}: `));
    row.appendChild(el("span", "", String(value)));
    card.appendChild(row);
  });
  card.appendChild(el("span", "pill warn", "No input"));
  if (action.parameters && action.parameters.action_requested) {
    card.appendChild(el("p", "criteria-note", "The request also asked for an action. That action is a separate step and is not part of this inspection."));
  }
  return card;
}

function renderDiscoveryResult(result, action) {
  const discovery = (result.output && result.output.discovery) || null;
  const outcome = (discovery && discovery.outcome) || (result.status === "completed" ? "unique_match" : "");
  const card = el("div", "result-item discovery-result");
  const tone = outcome === "unique_match" ? "ok" : "warn";
  card.appendChild(el("span", `pill ${tone}`, outcome ? label(String(outcome).replace(/_/g, " ")) : label(result.status || "result")));
  if (outcome === "unique_match" && discovery && discovery.chosen) {
    const found = discovery.chosen.element || {};
    const typed = found.control_type ? ` (${found.control_type})` : "";
    card.appendChild(el("p", "", `Resolved '${found.name || found.automation_id || action.target}'${typed}. Nothing was activated.`));
  } else {
    card.appendChild(el("p", "", (discovery && discovery.detail) || result.error || "Discovery did not resolve one control."));
  }
  if (discovery && Array.isArray(discovery.candidates)) {
    card.appendChild(el("p", "criteria-note", `${discovery.candidates.length} matching control(s); ${discovery.inspected || 0} inspected in the observed window.`));
  }
  card.appendChild(el("p", "criteria-note", "Read-only: no keyboard, mouse or pattern action was performed."));
  const details = el("pre", "result-details");
  details.textContent = JSON.stringify(discovery || result, null, 2);
  card.appendChild(details);
  return card;
}

function renderCommand(target, data) {
  // Any freshly previewed action becomes the stored approval for the sidebar's
  // "Approve And Run"; executed results (approval.approved) are skipped.
  rememberApproval(data);
  // The execution's own verdict, read once and reused by the summary and the
  // banner so the two can never disagree about what happened.
  const status = executionStatus(data);
  const summaryText = status
    ? (status.serverSummary ? (data.summary || status.summary) : status.summary)
    : (data.summary || "Command prepared.");
  target.appendChild(el("p", "summary", summaryText));

  // Settings → Auto-approve & run: a freshly planned, tokened command executes
  // immediately through the exact same approve flow (one click saved). Only
  // fires once per render of a waiting_for_approval plan with a token.
  if (
    state.autoApproveRun &&
    data &&
    data.status === "waiting_for_approval" &&
    data.approval && data.approval.token && !data.approval.approved &&
    typeof window.runAutoApproved === "function"
  ) {
    const command = data.command;
    if (command && typeof window.runAutoApproved[command] === "function") {
      const executeIt = window.runAutoApproved[command];
      delete window.runAutoApproved[command]; // single-shot
      // Defer so this render completes before the execution re-renders.
      setTimeout(executeIt, 0);
    }
  }

  // Phone bridge not paired: the plan is prepared but nothing can run until a
  // device reports available, so execution is replaced by pairing guidance.
  // Distinct from the approval banner: approving is not the missing step.
  const bridgeBlocked = data.status === "waiting_for_phone_bridge";

  // Show multi-step plan
  if (data.steps && data.steps.length > 0) {
    const stepsCard = el("article", "info-card");
    stepsCard.appendChild(el("h4", "", "Action Plan"));
    const ol = el("ol", "action-steps");
    data.steps.forEach((step, i) => {
      const li = el("li", "", `${step}`);
      li.style.padding = "4px 0";
      li.style.color = "var(--text-secondary)";
      ol.appendChild(li);
    });
    stepsCard.appendChild(ol);
    target.appendChild(stepsCard);
  }

  if (bridgeBlocked) {
    target.appendChild(bridgeBlockedCard(data.bridge));
  } else if (data.approval) {
    target.appendChild(
      status
        ? approvalBanner(data.approval, status.title, status.detail, status.tone)
        : approvalBanner(data.approval, "Approved", "Review the actions before running them on your computer."),
    );
  }

  // No inline Approve And Run while the bridge is blocked: the plan carries no
  // execution token then anyway, and the button would just re-plan forever.
  if (!bridgeBlocked && data.approval && !data.approval.approved && data.approval.token && data.command) {
    const row = el("div", "button-row action-row");
    const approve = el("button", "cyber-btn primary", "Approve And Run");
    approve.type = "button";
    approve.addEventListener("click", () => {
      // /command/execute re-dispatches on the intent, so this single button approves
      // desktop plans AND browser plans (which must reach execute_browser_command).
      // The correlation id keeps THIS execution's progress rows out of any
      // concurrent same-family run's panel (and vice versa).
      const correlationId = newCorrelationId();
      run(target.id, "command", () =>
        requestJson("/command/execute", { command: data.command, approval_token: data.approval.token, correlation_id: correlationId })
      , null, { correlationId, onSuccess: () => clearApproval(data.command) });
    });
    row.appendChild(approve);
    target.appendChild(row);
  }

  // Which planned actions were inspections: their results are rendered as a
  // typed discovery outcome, never as an executed action's success.
  const discoveryActions = new Map(
    (data.workflow?.actions || [])
      .filter((item) => item.type === "uia_discover")
      .map((item) => [item.id, item]),
  );

  // Show execution results
  if (data.execution_results && data.execution_results.length > 0) {
    const onlyDiscovery = data.execution_results.every((r) => discoveryActions.has(r.action_id));
    const resultsCard = el("article", "info-card");
    resultsCard.appendChild(el("h4", "", onlyDiscovery ? "Discovery Result" : "Execution Results"));
    data.execution_results.forEach((r) => {
      const planned = discoveryActions.get(r.action_id);
      if (planned) {
        resultsCard.appendChild(renderDiscoveryResult(r, planned));
        return;
      }
      const resultEl = el("div", "result-item");
      const statusClass = r.status === "completed" ? "ok" : r.status === "denied" ? "warn" : "err";
      resultEl.appendChild(el("span", `pill ${statusClass}`, label(r.status)));
      resultEl.appendChild(el("p", "", r.error || "Action completed successfully."));
      if (r.output && Object.keys(r.output).length > 0) {
        const details = el("pre", "result-details");
        details.textContent = JSON.stringify(r.output, null, 2);
        resultEl.appendChild(details);
      }
      resultsCard.appendChild(resultEl);
    });
    target.appendChild(resultsCard);
  }

  const grid = el("div", "command-grid");
  const action = el("article", "info-card");
  action.appendChild(el("h4", "", data.target || "Desktop action"));
  action.appendChild(el("p", "", data.command || "No command text"));
  action.appendChild(el("span", "pill", label(data.status || "planned")));
  grid.appendChild(action);

  if (data.bridge && !bridgeBlocked) {
    const bridge = el("article", "info-card");
    bridge.appendChild(el("h4", "", "Phone Bridge"));
    bridge.appendChild(el("p", "", `${label(data.bridge.state || "unknown")} via ${data.bridge.adapter || "adapter"}`));
    bridge.appendChild(el("span", `pill ${data.bridge.available ? "ok" : "warn"}`, data.bridge.available ? "Device ready" : "Pair needed"));
    (data.bridge.next_steps || []).slice(0, 2).forEach((step) => bridge.appendChild(el("p", "", step)));
    grid.appendChild(bridge);
  }

  (data.workflow?.actions || []).forEach((item) => {
    if (item.type === "uia_discover") {
      grid.appendChild(renderDiscoveryCard(item));
      return;
    }
    const card = el("article", "info-card");
    card.appendChild(el("h4", "", item.description || item.type));
    card.appendChild(el("p", "", item.target || ""));
    card.appendChild(el("span", "pill", label(item.type || "action")));
    grid.appendChild(card);
  });

  (data.results || []).forEach((result) => {
    const card = el("article", "info-card");
    card.appendChild(el("h4", "", label(result.status || "result")));
    card.appendChild(el("p", "", result.error || result.output?.target || "Action sent."));
    card.appendChild(el("span", `pill ${result.status === "completed" ? "ok" : "warn"}`, label(result.status || "result")));
    grid.appendChild(card);
  });
  target.appendChild(grid);
}

/* ── Phone Bridge Status (JARVIS Phone panel) ───────────────── */

// The waiting_for_phone_bridge banner: the plan IS prepared, but nothing can
// run until a device reports available — so approval is not the missing step
// and the Approve And Run button is suppressed. Shows ALL pairing next-steps
// (not the truncated two of the ready-bridge card).
function bridgeBlockedCard(bridge) {
  const card = el("article", "info-card bridge-blocked");
  card.appendChild(el("h4", "", "Phone bridge needed"));
  card.appendChild(el("span", "pill warn", label((bridge && bridge.state) || "not_configured")));
  card.appendChild(el("p", "", "The action is prepared, but no phone is paired yet — Approve And Run unlocks once a device reports available."));
  const steps = el("ul", "bridge-steps");
  ((bridge && bridge.next_steps) || []).forEach((step) => steps.appendChild(richBullet(step)));
  card.appendChild(steps);
  return card;
}

// GET /phone/status returns a PhoneBridgeState, not a plan/execution shape.
// Mirrors the bridge card renderCommand already draws so pairing guidance
// (next_steps) is shown exactly once, with the same labels.
function renderPhoneStatus(target, data) {
  const card = el("article", "info-card");
  card.appendChild(el("h4", "", "Phone Bridge"));
  card.appendChild(el("p", "", `${label(data.state || "unknown")} via ${data.adapter || "adapter"}`));
  card.appendChild(el("span", `pill ${data.available ? "ok" : "warn"}`, data.available ? "Device ready" : "Pair needed"));
  (data.next_steps || []).forEach((step) => card.appendChild(el("p", "", step)));
  target.appendChild(card);
}

/* ── Build / Improvement Rendering ──────────────────────────── */

function renderBuild(target, data) {
  // /plan returns a flat {plan} / {actions} body — no envelope, no payload key.
  if (data.mode === "code_project") {
    // Multi-file project: summary pill row, agent trace, then one editor per file.
    target.appendChild(el("p", "summary", data.summary || "Project ready."));
    const meta = el("div", "card-grid");
    const entry = el("article", "info-card");
    entry.appendChild(el("h4", "", "Entry point"));
    entry.appendChild(el("p", "", data.entry || "main.py"));
    entry.appendChild(el("span", "pill ok", data.ran_ok ? `verified · ${data.fix_rounds || 0} fix rounds` : "not verified"));
    meta.appendChild(entry);
    const filesCard = el("article", "info-card");
    filesCard.appendChild(el("h4", "", "Files"));
    filesCard.appendChild(el("p", "", (data.files || []).map((f) => f.path).join(", ")));
    filesCard.appendChild(el("span", "pill", `${(data.files || []).length} files · ${data.language || "python"}`));
    meta.appendChild(filesCard);
    target.appendChild(meta);
    renderAgentTrace(target, { steps: data.steps || [], final_output: data.final_output || "" });
    for (const file of data.files || []) {
      renderEditableArtifact(target, file, data.language || "python", data.goal || "");
    }
  } else if (data.mode === "code_plan") {
    // Code-aware plan: language pill, artifact card, then the plan steps.
    target.appendChild(el("p", "summary", data.summary || "Code plan ready."));
    const meta = el("div", "card-grid");
    const langCard = el("article", "info-card");
    langCard.appendChild(el("h4", "", "Language"));
    langCard.appendChild(el("span", "pill ok", data.language || "python"));
    meta.appendChild(langCard);
    if (data.artifact?.path) {
      const art = el("article", "info-card");
      art.appendChild(el("h4", "", "Artifact"));
      art.appendChild(el("p", "", data.artifact.path));
      art.appendChild(el("span", "pill", data.artifact.generated_by === "agent" ? "agent + verified" : data.artifact.generated_by === "llm" ? "drafted by LLM" : data.artifact.generated_by === "scaffold" ? "runnable scaffold" : "planned scaffold"));
      meta.appendChild(art);
    }
    target.appendChild(meta);
    renderAgentTrace(target, data.agent);
    if (data.artifact?.content) {
      renderEditableArtifact(target, data.artifact, data.language || "python", data.plan?.goal || "");
    } else if (data.artifact?.path) {
      // Plan-only scaffold (no LLM): offer the editor empty so the user can
      // write the code themselves and still save it to disk.
      renderEditableArtifact(target, { path: data.artifact.path, content: "" }, data.language || "python", data.plan?.goal || "");
    }
    if (data.plan?.steps) renderActionCards(target, data.plan.steps, "description");
  } else if (data.plan?.steps) {
    // Plan payloads identify themselves with `goal` (Plan.to_dict); the old
    // `name` read never matched, so the summary was always the fallback.
    target.appendChild(el("p", "summary", data.plan.name || data.plan.goal || "Plan created."));
    renderActionCards(target, data.plan.steps, "description");
  } else if (data.actions) {
    target.appendChild(el("p", "summary", `Found ${data.actions.length} improvement actions.`));
    renderActionCards(target, data.actions, "description");
    renderFindings(target, data.findings || []);
  } else {
    renderGeneric(target, data);
  }
}

/* ── Coding agent trace ─────────────────────────────────

/* Shows what the agent actually did: draft → run → fix → re-run. Every step
   is real (from the server's agent loop) — nothing is fabricated. */
function renderAgentTrace(target, agent) {
  if (!agent || !Array.isArray(agent.steps) || !agent.steps.length) return;
  const holder = el("section", "agent-trace");
  const head = el("div", "agent-trace-head");
  const ok = agent.ran_ok === true;
  const pillClass = ok ? "pill ok" : agent.ran_ok === false && agent.steps.some(s => s.kind === "run") ? "pill error" : "pill";
  const label = ok ? `verified · ${agent.fix_rounds || 0} fix round${agent.fix_rounds === 1 ? "" : "s"}` : agent.ran_ok === false ? "not verified" : "draft only";
  head.appendChild(el("strong", "", "Agent trace"));
  head.appendChild(el("span", pillClass, label));
  holder.appendChild(head);
  agent.steps.forEach((step) => {
    const row = el("div", "agent-step agent-step-" + step.kind);
    row.appendChild(el("span", "agent-step-kind", step.kind));
    row.appendChild(el("span", "agent-step-detail", step.detail));
    if (step.output) {
      const out = el("pre", "agent-step-output", step.output);
      row.appendChild(out);
    }
    holder.appendChild(row);
  });
  if (agent.final_output) {
    const out = el("div", "agent-final");
    out.appendChild(el("strong", "", "Program output"));
    out.appendChild(el("pre", "agent-step-output", agent.final_output));
    holder.appendChild(out);
  }
  target.appendChild(holder);
}

/* ── Editable Build artifact ───────────────────────────────

/* The drafted code renders as a live editor pane (not a dead <pre>): edit it,
   copy it, or save it to build_workspace/ on the server. This closes the
   Build loop — typed goal → real code → file on disk. */
function renderEditableArtifact(target, artifact, language, goal) {
  const holder = el("section", "artifact-editor");
  const head = el("div", "artifact-editor-head");
  head.appendChild(el("strong", "", artifact.path || `artifact.${language === "python" ? "py" : "txt"}`));
  const actions = el("div", "artifact-editor-actions");

  const copy = el("button", "cyber-btn small", "Copy");
  copy.type = "button";
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(editor.value);
      showToast("Code copied to clipboard");
    } catch (_) {
      // Clipboard API can be blocked: select-all fallback so Ctrl+C works.
      editor.focus();
      editor.select();
      showToast("Press Ctrl+C to copy");
    }
  });

  const save = el("button", "cyber-btn ok small", "Save to disk");
  save.type = "button";
  save.addEventListener("click", async () => {
    if (!editor.value.trim()) { showToast("Nothing to save — write or generate code first"); return; }
    save.disabled = true;
    try {
      const result = await requestJson("/build/save", {
        filename: artifact.path || "",
        content: editor.value,
        language,
        goal,
      });
      showToast(`Saved → ${result.filename} (${result.bytes} bytes)`);
      const note = el("p", "summary", `Saved to ${result.path}`);
      holder.appendChild(note);
      refreshWorkspaceArtifacts();
    } catch (error) {
      showToast(String(error.message || error));
    } finally {
      save.disabled = false;
    }
  });

  actions.appendChild(copy);
  actions.appendChild(save);
  head.appendChild(actions);
  holder.appendChild(head);

  const editor = document.createElement("textarea");
  editor.className = "artifact-code-editor";
  editor.spellcheck = false;
  editor.setAttribute("aria-label", "Generated code editor");
  editor.value = artifact.content || "";
  editor.rows = Math.min(30, Math.max(8, editor.value.split("\n").length + 2));
  holder.appendChild(editor);
  target.appendChild(holder);
}

/* ── Workspace artifacts strip (Run saved code) ───────────── */

async function refreshWorkspaceArtifacts() {
  const holder = document.getElementById("workspaceArtifacts");
  if (!holder) return;
  let data;
  try {
    data = await requestJson("/build/artifacts");
  } catch (_) {
    holder.hidden = true; // panel not authenticated yet; silent
    return;
  }
  const items = (data && data.artifacts) || [];
  holder.hidden = items.length === 0;
  clearNode(holder);
  if (!items.length) return;
  const title = el("h3", "", "Saved Artifacts");
  title.appendChild(el("span", "pill", `${items.length}`));
  holder.appendChild(title);
  for (const item of items) {
    const row = el("div", "workspace-artifact-row");
    row.appendChild(el("span", "artifact-name", item.filename));
    row.appendChild(el("span", "pill", `${Math.max(1, Math.round(item.bytes / 1024))} KB`));
    if (item.runnable) {
      const runBtn = el("button", "cyber-btn small", "Run");
      runBtn.type = "button";
      runBtn.addEventListener("click", async () => {
        runBtn.disabled = true;
        runBtn.textContent = "Running…";
        try {
          const result = await requestJson("/build/run", { filename: item.filename });
          renderBuild(byId("buildOutput"), {
            mode: "code_plan",
            summary: `${result.filename} → ${result.ran_ok ? "ran clean" : "FAILED"}`,
            language: result.language,
            artifact: { path: result.filename, content: "", generated_by: "saved" },
            agent: { steps: [{ kind: result.ran_ok ? "run" : "gave_up", detail: `Run of saved ${result.filename}`, output: result.output || "(no output)" }], final_output: result.output || "" },
          }, "build");
          showToast(result.ran_ok ? `${result.filename} ran clean` : `${result.filename} failed — see output`);
          const out = byId("buildOutput");
          if (out) out.scrollIntoView({ behavior: "smooth", block: "nearest" });
        } catch (error) {
          showToast(String(error.message || error));
        } finally {
          runBtn.disabled = false;
          runBtn.textContent = "Run";
        }
      });
      row.appendChild(runBtn);
    }
    holder.appendChild(row);
  }
}

/* ── Workflow Rendering ─────────────────────────────────────── */

function renderWorkflow(target, data) {
  target.appendChild(el("p", "summary", data.summary || "Improvement workflow ready."));
  // Bind a freshly generated preview's id to its goal so Approve And Apply can
  // reuse it (rememberPreview skips approve responses that carry it back applied).
  rememberPreview(data);

  if (data.approval) {
    target.appendChild(approvalBanner(data.approval, "Approved", "All planned changes completed."));
  }

  if (data.preview?.changes?.length) {
    renderPreviewPanel(target, data.preview);
  }

  if (data.apply_results?.length) {
    renderApplyResults(target, data.apply_results);
  }

  const tracker = el("div", "workflow");
  renderStepGroup(tracker, "Done", data.completed || [], "done");
  renderStepGroup(tracker, "Current", data.current ? [data.current] : [], "current");
  renderStepGroup(tracker, "Remaining", data.remaining || [], "remaining");
  target.appendChild(tracker);

  if (data.findings?.length) renderFindings(target, data.findings);
}

function renderPreviewPanel(target, preview) {
  const panel = el("section", "preview-panel");
  panel.appendChild(el("h3", "", "Temporary Code Preview"));
  const meta = el("div", "pill-row");
  meta.appendChild(el("span", "pill", `Preview ${preview.id.slice(0, 8)}`));
  meta.appendChild(el("span", `pill ${preview.verification?.ok ? "ok" : "error"}`, preview.verification?.ok ? "Syntax OK" : "Syntax Error"));
  panel.appendChild(meta);
  preview.changes.forEach((change) => {
    const card = el("article", "preview-card");
    card.appendChild(el("strong", "", change.relative_path));
    card.appendChild(el("p", "", change.description));
    if (change.content_preview?.length) {
      card.appendChild(el("pre", "", change.content_preview.join("\n")));
    }
    panel.appendChild(card);
  });
  target.appendChild(panel);
}

function renderApplyResults(target, results) {
  const section = el("section", "preview-panel");
  section.appendChild(el("h3", "", "Apply Results"));
  results.forEach((result) => {
    const item = el("div", "list-item");
    item.appendChild(el("strong", "", result.path));
    item.appendChild(el("span", `pill ${result.status === "applied" ? "ok" : "error"}`, label(result.status)));
    item.appendChild(el("p", "", result.message));
    section.appendChild(item);
  });
  target.appendChild(section);
}

function renderStepGroup(target, title, steps, status) {
  if (!steps.length) return;
  const group = el("section", "step-group");
  group.appendChild(el("h3", "", title));
  steps.forEach((step) => {
    const item = el("article", `step-item ${status}`);
    item.appendChild(el("span", `step-dot ${status}`, status === "done" ? "Done" : status === "current" ? "Now" : "Next"));
    const body = el("div", "");
    body.appendChild(el("h4", "", step.title));
    body.appendChild(el("p", "", step.detail || ""));
    if (step.verification?.length) {
      const row = el("div", "pill-row");
      step.verification.forEach((t) => row.appendChild(el("span", "pill", t)));
      body.appendChild(row);
    }
    item.appendChild(body);
    group.appendChild(item);
  });
  target.appendChild(group);
}

/* ── Learning Rendering ─────────────────────────────────────── */

function renderLearning(target, data) {
  if (data.mode === "knowledge_teach") {
    // Teach result: confirm what was learned (or that it was already known).
    target.appendChild(el("p", "summary", data.message || "Learned."));
    if (data.duplicate) target.appendChild(el("span", "pill", "already known"));
    if (data.memory?.key) target.appendChild(el("span", "pill ok", data.memory.key));
    return;
  }
  if (data.mode === "knowledge_list") {
    // Taught-knowledge listing: one card per fact.
    const facts = data.facts || [];
    target.appendChild(el("p", "summary", facts.length ? `${facts.length} thing${facts.length === 1 ? "" : "s"} I learned from you:` : "Nothing taught yet — type a fact above and press Teach."));
    if (facts.length) {
      const grid = el("div", "card-grid");
      facts.forEach((fact) => {
        const card = el("article", "info-card");
        card.appendChild(el("p", "", fact.text || ""));
        card.appendChild(el("span", "pill ok", fact.key));
        grid.appendChild(card);
      });
      target.appendChild(grid);
    }
    return;
  }
  target.appendChild(el("p", "summary", data.message || data.training_scope || "Learning cycle complete."));
  if (data.iterations) {
    const grid = el("div", "card-grid");
    data.iterations.forEach((item) => {
      const card = el("article", "info-card");
      card.appendChild(el("h4", "", `Iteration ${item.iteration}`));
      card.appendChild(el("p", "", `${item.action_count} actions, ${item.finding_count} findings`));
      card.appendChild(el("span", "pill ok", item.memory_key));
      grid.appendChild(card);
    });
    target.appendChild(grid);
  }
  if (data.plan?.actions) renderActionCards(target, data.plan.actions, "description");
}

/* ── Health Rendering ───────────────────────────────────────── */

function renderHealth(target, data) {
  const checks = data.checks || data.health?.checks || data.hardening?.checks || [];
  const ready = data.ready ?? data.ok ?? data.health?.ok ?? data.hardening?.ready;
  const pendingCount = checks.filter((check) => !(check.ok ?? check.level === "ok")).length;
  const hasError = checks.some((check) => check.level === "error" || check.ok === false);
  let summary = "System is ready.";
  if (ready === false || hasError) summary = "Needs attention.";
  else if (pendingCount) summary = `System is ready — ${pendingCount} item${pendingCount === 1 ? "" : "s"} to review.`;
  target.appendChild(el("p", "summary", summary));
  const list = el("div", "health-list");
  checks.forEach((check) => {
    const item = el("div", "list-item");
    const ok = check.ok ?? check.level === "ok";
    item.appendChild(el("strong", "", check.name));
    item.appendChild(el("span", `pill ${ok ? "ok" : "warn"}`, ok ? "OK" : "Review"));
    item.appendChild(el("p", "", check.detail || check.message || ""));
    list.appendChild(item);
  });
  target.appendChild(list);
}

/* ── Phase 34: trustworthy self-management ──────────────────── */

function renderSelfManagementRecommendation(target, data) {
  const incident = data.incident || {};
  const actions = data.actions || [];
  target.appendChild(el("p", "summary", `Recovery options for ${incident.component || "component"} — ${String(incident.state || "unknown").toUpperCase()}`));
  target.appendChild(el("p", "muted", data.note || "Recommendations are not execution."));
  if (!actions.length) {
    target.appendChild(el("article", "info-card", "No registered recovery action exists for this component. Investigate or escalate instead."));
    return;
  }
  actions.forEach((action) => {
    const card = el("article", "info-card");
    card.appendChild(el("h4", "", `${action.title || action.id} — ${String(action.risk || "").toUpperCase()} risk`));
    card.appendChild(el("p", "", `${action.id} · ${action.available ? "available" : "unavailable"} · ${action.approval_required ? "approval required" : "no approval required"}`));
    card.appendChild(el("p", "", action.description || ""));
    card.appendChild(el("p", "muted", `Impact: ${action.impact || "not stated"} · attempts ${action.attempts ?? 0}/${action.max_attempts ?? "?"}${action.cooldown_seconds_remaining ? ` · cooldown ${action.cooldown_seconds_remaining}s` : ""}`));
    if (action.reason) card.appendChild(el("p", "muted", action.reason));
    target.appendChild(card);
  });
  if (data.learning && Object.keys(data.learning).length) {
    const learning = el("article", "info-card");
    learning.appendChild(el("h4", "", "Learning advice (advisory only)"));
    Object.entries(data.learning).forEach(([key, value]) => learning.appendChild(el("p", "muted", `${label(key)}: ${typeof value === "object" ? JSON.stringify(value) : value}`)));
    target.appendChild(learning);
  }
}

function renderSelfManagementInvestigation(target, data) {
  const diagnosis = data.diagnosis || {};
  const incident = data.incident || {};
  target.appendChild(el("p", "summary", `${diagnosis.title || incident.title || "Finding"} — ${String(diagnosis.confidence || "unknown").toUpperCase()}`));
  const card = el("article", "info-card");
  card.appendChild(el("h4", "", `${incident.component || diagnosis.component || "component"} (${String(incident.state || "").toUpperCase()})`));
  card.appendChild(el("p", "", diagnosis.cause || incident.impact || ""));
  if (diagnosis.impact) card.appendChild(el("p", "muted", `Impact: ${diagnosis.impact}`));
  if (diagnosis.rationale) card.appendChild(el("p", "muted", `Why: ${diagnosis.rationale}`));
  (data.evidence || diagnosis.evidence || []).slice(0, 8).forEach((row) => card.appendChild(el("p", "muted", `• ${row}`)));
  (diagnosis.recommendations || []).slice(0, 6).forEach((row) => card.appendChild(el("p", "muted", `→ ${row}`)));
  target.appendChild(card);
  const advisory = data.agent_advice || {};
  if (Object.keys(advisory).length) {
    const agent = el("article", "info-card");
    agent.appendChild(el("h4", "", "Specialist second opinion (advisory only)"));
    agent.appendChild(el("p", "", advisory.available ? `${advisory.agent || "debug agent"} (${advisory.role || "debug"})` : (advisory.reason || "No advice available")));
    agent.appendChild(el("p", "muted", data.authority || "It cannot authorize recovery."));
    target.appendChild(agent);
  }
}

function renderSelfManagementRecovery(target, data) {
  const incident = data.incident || {};
  const verification = data.verification || {};
  target.appendChild(el("p", "summary", `${data.ok ? "Recovery verified" : "Recovery did not verify"} — ${data.action?.title || data.action?.id || "action"}`));
  const card = el("article", "info-card");
  card.appendChild(el("h4", "", `${incident.component || "component"} (${String(incident.state || "unknown").toUpperCase()})`));
  card.appendChild(el("p", "", `${data.status || "unknown"} · ${data.detail || verification.detail || "no detail"}`));
  card.appendChild(el("p", "muted", `Verified: ${data.verified ? "yes" : "no"} · probe: ${verification.component || "not reported"} (${verification.status || "unknown"})`));
  target.appendChild(card);
}

function renderSelfManagementMaintenance(target, data) {
  const items = data.items || [];
  target.appendChild(el("p", "summary", `${data.mode === "preview" ? "Maintenance preview" : "Maintenance run"} — ${items.length} item(s), ${data.changed_files ?? 0} changed, ${data.removed_bytes ?? 0} byte(s) reclaimed.`));
  if (data.approved_by) target.appendChild(el("p", "muted", `Approved by ${data.approved_by}.`));
  (data.errors || []).forEach((error) => target.appendChild(el("p", "muted", `Error: ${error}`)));
  const list = el("div", "health-list");
  items.forEach((item) => {
    const row = el("div", "list-item");
    row.appendChild(el("strong", "", `${item.kind || "maintenance"} — ${item.action || "inspect"}`));
    row.appendChild(el("span", `pill ${item.protected ? "warn" : item.status === "done" ? "ok" : "warn"}`, String(item.status || "proposed").toUpperCase()));
    row.appendChild(el("p", "", item.target || ""));
    row.appendChild(el("p", "muted", item.detail || ""));
    list.appendChild(row);
  });
  target.appendChild(list);
  if (data.skipped && data.skipped.length) {
    target.appendChild(el("p", "muted", `${data.skipped.length} protected/skipped item(s) were not changed.`));
  }
}

function renderSelfManagementSnapshot(target, data) {
  const version = data.version || {};
  target.appendChild(el("p", "summary", `Configuration snapshot v${version.version ?? "?"} recorded — ${version.known_good ? "known-good" : "INVALID"}`));
  const card = el("article", "info-card");
  card.appendChild(el("h4", "", version.note || "Configuration version"));
  card.appendChild(el("p", "", `Checksum ${String(version.checksum || "").slice(0, 12)}…`));
  const report = data.report || {};
  card.appendChild(el("p", "muted", `Current configuration is ${report.valid ? "valid" : "INVALID"}; ${(report.versions || []).length} stored version(s).`));
  target.appendChild(card);
}

function renderSelfManagementConfigRestore(target, data) {
  const restored = data.restored_from || {};
  const recorded = data.recorded_version || {};
  target.appendChild(el("p", "summary", `Restored configuration v${restored.version ?? "?"} as new version v${recorded.version ?? "?"}`));
  const config = data.configuration || {};
  const health = data.health || {};
  const card = el("article", "info-card");
  card.appendChild(el("h4", "", `Configuration is ${config.valid ? "valid" : "INVALID"}`));
  (config.issues || []).forEach((issue) => card.appendChild(el("p", "muted", issue)));
  card.appendChild(el("p", "muted", `Configuration probe: ${health.status || "not run"} — ${health.message || ""}`));
  target.appendChild(card);
}

function renderSelfManagement(target, data) {
  if (!data) {
    target.appendChild(el("p", "muted", "No result was returned."));
    return;
  }
  if (data.restored_from && data.recorded_version) {
    renderSelfManagementConfigRestore(target, data);
    return;
  }
  if (Object.prototype.hasOwnProperty.call(data, "ok") && data.incident && data.action) {
    renderSelfManagementRecovery(target, data);
    return;
  }
  if (data.diagnosis && data.incident) {
    renderSelfManagementInvestigation(target, data);
    return;
  }
  if (Array.isArray(data.actions) && data.incident) {
    renderSelfManagementRecommendation(target, data);
    return;
  }
  if (data.mode && Array.isArray(data.items)) {
    renderSelfManagementMaintenance(target, data);
    return;
  }
  if (data.version && data.report) {
    renderSelfManagementSnapshot(target, data);
    return;
  }
  if (data && Array.isArray(data.incidents) && !data.health && !data.open_incidents) {
    const rows = data.incidents;
    target.appendChild(el("p", "summary", `${rows.length} stored incident(s) — ${String(data.report?.open ?? 0)} open.`));
    if (!rows.length) target.appendChild(el("p", "muted", "No incidents have been recorded yet."));
    rows.forEach((incident) => {
      const card = el("article", "info-card");
      card.appendChild(el("h4", "", `${incident.title || incident.component} (${incident.severity || "warning"})`));
      card.appendChild(el("p", "", `${incident.component} · ${incident.state} · cause ${String(incident.cause_confidence || "unknown").toUpperCase()}`));
      card.appendChild(el("p", "muted", `${incident.detected_at || ""}${incident.resolved_at ? ` → ${incident.resolved_at}` : ""}`));
      if (incident.impact) card.appendChild(el("p", "muted", incident.impact));
      (incident.recovery_attempts || []).slice(-3).forEach((attempt) =>
        card.appendChild(el("p", "muted", `• ${attempt.action_id}: ${attempt.outcome || attempt.status}`))
      );
      target.appendChild(card);
    });
    return;
  }
  const health = data.health || null;
  const recovery = data.recovery || {};
  const config = data.configuration || {};
  const summary = health
    ? `Overall ${String(health.overall || "unknown").toUpperCase()} — ${(health.components || []).length} component(s), ${health.duration_ms ?? 0} ms`
    : "No live health pass has run in this session; stored incidents and configuration are shown below.";
  target.appendChild(el("p", "summary", summary));
  if (health) {
    const cards = el("div", "card-grid");
    const metrics = health.metrics || {};
    const metricNames = {
      free_ram_bytes: "Free RAM",
      critical_ram_bytes: "Critical RAM floor",
      process_rss_bytes: "Process RSS",
      cpu_percent: "CPU",
      max_cpu_percent: "CPU ceiling",
      queue_depth: "Queue depth",
      background_tasks: "Background tasks",
    };
    const metricText = (key, value) => {
      const number = Number(value);
      if (/_bytes$/.test(key) && Number.isFinite(number)) {
        return `${(number / (1024 * 1024 * 1024)).toFixed(1)} GB`;
      }
      if (/_percent$/.test(key) && Number.isFinite(number)) return `${number}%`;
      return String(value);
    };
    Object.entries(metrics)
      .filter(([, value]) => value !== null && value !== undefined)
      .slice(0, 8)
      .forEach(([key, value]) => {
        const card = el("article", "info-card");
        card.appendChild(el("h4", "", metricNames[key] || label(key)));
        card.appendChild(el("p", "", metricText(key, value)));
        cards.appendChild(card);
      });
    target.appendChild(cards);
    const unhealthy = (health.components || []).filter((row) => row.status !== "ok" && row.status !== "skipped");
    const listed = (unhealthy.length ? unhealthy : health.components || []).slice(0, 10);
    const list = el("div", "health-list");
    listed.forEach((row) => {
      const item = el("div", "list-item");
      item.appendChild(el("strong", "", `${row.component} (${row.category || "component"})`));
      item.appendChild(el("span", `pill ${row.status === "ok" ? "ok" : "warn"}`, String(row.status || "unknown").toUpperCase()));
      item.appendChild(el("p", "", row.message || ""));
      list.appendChild(item);
    });
    target.appendChild(list);
  }

  const policy = el("article", "info-card");
  policy.appendChild(el("h4", "", "Autonomy policy"));
  policy.appendChild(el("p", "", `Mode: ${String(recovery.mode || "recommend")}${recovery.paused ? " — PAUSED" : ""}`));
  policy.appendChild(el("p", "muted", `Window budget: ${String(recovery.max_actions_per_window ?? "?")} action(s) per ${String(recovery.window_seconds ?? "?")} s. ${String(recovery.note || "")}`));
  target.appendChild(policy);

  const incidents = (data.open_incidents || data.incidents || []).slice(0, 8);
  if (incidents.length) {
    const heading = el("h4", "", "Open incidents");
    target.appendChild(heading);
    incidents.forEach((incident) => {
      const card = el("article", "info-card");
      card.appendChild(el("h4", "", `${incident.title || incident.component} (${incident.severity || "warning"})`));
      card.appendChild(el("p", "", `${incident.component} · ${incident.state} · cause ${String(incident.cause_confidence || "unknown").toUpperCase()}`));
      if (incident.impact) card.appendChild(el("p", "muted", incident.impact));
      (incident.evidence || []).slice(0, 4).forEach((evidence) => card.appendChild(el("p", "muted", `• ${evidence}`)));
      target.appendChild(card);
    });
  } else {
    target.appendChild(el("p", "muted", "No open incidents."));
  }

  const pending = (data.pending_approvals || []).slice(0, 6);
  if (pending.length) {
    const approvals = el("article", "info-card");
    approvals.appendChild(el("h4", "", "Approval-gated actions"));
    pending.forEach((row) => {
      approvals.appendChild(
        el("p", "muted", `${row.component || "component"} → ${row.action?.title || row.action?.id || "action"}`)
      );
    });
    target.appendChild(approvals);
  }

  (data.diagnoses || []).slice(0, 6).forEach((finding) => {
    const card = el("article", "info-card");
    card.appendChild(el("h4", "", `${finding.title} — ${String(finding.confidence || "unknown").toUpperCase()}`));
    card.appendChild(el("p", "", finding.cause || ""));
    (finding.evidence || []).slice(0, 4).forEach((evidence) => card.appendChild(el("p", "muted", `• ${evidence}`)));
    (finding.recommendations || []).slice(0, 4).forEach((action) => card.appendChild(el("p", "muted", `→ ${action}`)));
    target.appendChild(card);
  });

  const cfg = el("article", "info-card");
  cfg.appendChild(el("h4", "", "Configuration integrity"));
  cfg.appendChild(el("p", "", `${config.valid ? "Valid" : "INVALID"} · checksum ${String(config.checksum || "").slice(0, 12)}… · active v${String(config.active_version ?? "none")}`));
  (config.issues || []).forEach((issue) => cfg.appendChild(el("p", "muted", issue)));
  cfg.appendChild(el("p", "muted", `${(config.versions || []).length} stored version(s); known-good rollback is available where marked.`));
  target.appendChild(cfg);

  const last = data.maintenance && data.maintenance.last;
  if (last) {
    const m = el("article", "info-card");
    m.appendChild(el("h4", "", `Last maintenance — ${last.mode}`));
    m.appendChild(el("p", "", `${last.changed_files} file(s), ${last.removed_bytes} byte(s) reclaimed, ${last.skipped.length} skipped`));
    (last.errors || []).slice(0, 3).forEach((error) => m.appendChild(el("p", "muted", error)));
    target.appendChild(m);
  }
}

/* ── Settings Rendering ─────────────────────────────────────── */

function renderSettingsResult(target, data) {
  target.appendChild(el("p", "summary", "Settings saved."));
  const grid = el("div", "card-grid");
  Object.entries(data).forEach(([key, value]) => {
    const card = el("article", "info-card");
    card.appendChild(el("h4", "", label(key)));
    card.appendChild(el("p", "", String(value)));
    grid.appendChild(card);
  });
  target.appendChild(grid);
}

/* ── Generic Fallback ───────────────────────────────────────── */

function renderGeneric(target, data) {
  if (data.commands) {
    const grid = el("div", "card-grid");
    Object.entries(data.commands).forEach(([name, command]) => {
      const card = el("article", "info-card");
      card.appendChild(el("h4", "", label(name)));
      card.appendChild(el("p", "", command));
      grid.appendChild(card);
    });
    target.appendChild(grid);
    return;
  }
  const card = el("article", "info-card");
  card.appendChild(el("h4", "", "Result"));
  card.appendChild(el("p", "", textForSpeech(data)));
  target.appendChild(card);
}

/* ── Phase 33: adaptive model & compute routing ────────────────────────────

   Renders the LIVE catalogue read from GET /models/routing: provider health,
   configured endpoints, the last selection and its rationale, routing limits
   and the learned policy. Every control below is posted to a real route; a
   provider row is not shown as enabled unless the server says it is. */
function renderModelRouting(status) {
  const container = byId("modelRoutingStatus");
  if (!container) return;
  const data = status || {};
  const providers = Array.isArray(data.providers) ? data.providers : [];
  const models = Array.isArray(data.models) ? data.models : [];
  const prefs = data.preferences || {};
  const policy = data.policy || {};

  clearNode(container);
  const card = el("article", "info-card brain-card model-routing-card");
  const head = el("div", "surface-head-row");
  head.appendChild(el("h4", "", "Adaptive Model Routing"));
  const statePill = el(
    "span",
    `pill ${data.enabled ? "ok" : "warn"}`,
    data.enabled ? "Automatic" : "Disabled"
  );
  head.appendChild(statePill);
  card.appendChild(head);

  const summary = el("p", "brain-line");
  summary.appendChild(el("span", "pill", `${providers.length} provider(s)`));
  summary.appendChild(el("span", "pill", `${models.length} model(s)`));
  summary.appendChild(
    el(
      "span",
      `pill ${policy.active ? "ok" : ""}`,
      policy.active ? `Policy v${policy.version}` : "Evidence-only policy"
    )
  );
  card.appendChild(summary);

  if (!providers.length) {
    card.appendChild(
      el(
        "p",
        "muted",
        "No provider is configured yet. Connect Ollama or a cloud LLM in Settings; routing never invents a model."
      )
    );
  }

  if (providers.length) {
    const list = el("div", "model-provider-list");
    providers.forEach((provider) => {
      const row = el("div", "model-provider-row");
      const health = provider.health || {};
      const available = provider.available === true;
      row.appendChild(
        el(
          "span",
          `pill ${available ? "ok" : provider.enabled ? "warn" : "error"}`,
          available ? "available" : provider.enabled ? "unavailable" : "disabled"
        )
      );
      row.appendChild(el("strong", "", String(provider.label || provider.provider_id || "provider")));
      row.appendChild(
        el(
          "span",
          "muted",
          `${provider.kind || ""} · ${(provider.endpoints || []).length} model(s)` +
            (health.last_error_kind ? ` · last failure: ${health.last_error_kind}` : "")
        )
      );
      const toggle = el(
        "button",
        "cyber-btn small",
        provider.enabled ? "Disable" : "Enable"
      );
      toggle.type = "button";
      toggle.dataset.providerToggle = String(provider.provider_id || "");
      toggle.dataset.providerEnabled = provider.enabled ? "false" : "true";
      row.appendChild(toggle);
      list.appendChild(row);
    });
    card.appendChild(list);
  }

  if (models.length) {
    const modelList = el("ul", "vision-result-lines");
    models.slice(0, 12).forEach((model) => {
      const caps = Array.isArray(model.capabilities) ? model.capabilities.join(", ") : "";
      modelList.appendChild(
        el(
          "li",
          "",
          `${String(model.model || "model")} · ${String(model.provider_id || "")}` +
            (caps ? ` · ${caps}` : "") +
            (model.context_length ? ` · ${model.context_length} ctx` : " · context unknown") +
            (model.declared === false ? " · capabilities not declared" : "")
        )
      );
    });
    card.appendChild(modelList);
  }

  const last = data.last_route;
  if (last) {
    const routeBox = el("div", "model-route-result");
    routeBox.appendChild(
      el(
        "p",
        "",
        `Last: ${String(last.route || "none")} · ${String(last.model || "no model")}` +
          (last.provider_id ? ` via ${String(last.provider_id)}` : "")
      )
    );
    (Array.isArray(last.rationale) ? last.rationale : []).slice(0, 5).forEach((reason) => {
      routeBox.appendChild(el("p", "muted", String(reason)));
    });
    card.appendChild(routeBox);
  }

  const controls = el("div", "model-routing-controls");
  const prompt = el("input", "cyber-input");
  prompt.id = "modelRoutingPrompt";
  prompt.type = "text";
  prompt.placeholder = "Preview: which model would answer this task?";
  prompt.setAttribute("aria-label", "Routing preview task");
  controls.appendChild(prompt);
  const preview = el("button", "cyber-btn small", "Preview routing");
  preview.id = "modelRoutingPreviewButton";
  preview.type = "button";
  controls.appendChild(preview);
  const concurrency = el("input", "cyber-input model-routing-number");
  concurrency.id = "modelRoutingConcurrency";
  concurrency.type = "number";
  concurrency.min = "1";
  concurrency.max = "8";
  concurrency.value = String(prefs.max_concurrency || 1);
  concurrency.setAttribute("aria-label", "Maximum concurrent model calls");
  controls.appendChild(concurrency);
  const cost = el("input", "cyber-input model-routing-number");
  cost.id = "modelRoutingCostCap";
  cost.type = "number";
  cost.min = "0";
  cost.step = "0.000001";
  cost.placeholder = "no cost cap";
  cost.value =
    prefs.max_cost_per_request === null || prefs.max_cost_per_request === undefined
      ? ""
      : String(prefs.max_cost_per_request);
  cost.setAttribute("aria-label", "Maximum estimated provider cost per request");
  controls.appendChild(cost);
  const apply = el("button", "cyber-btn small", "Apply limits");
  apply.id = "modelRoutingApplyButton";
  apply.type = "button";
  controls.appendChild(apply);
  card.appendChild(controls);

  const policyRow = el("div", "button-row");
  const activate = el("button", "cyber-btn small", "Activate learned policy");
  activate.id = "modelRoutingPolicyActivate";
  activate.type = "button";
  const rollback = el("button", "cyber-btn small", "Roll back policy");
  rollback.id = "modelRoutingPolicyRollback";
  rollback.type = "button";
  policyRow.appendChild(activate);
  policyRow.appendChild(rollback);
  card.appendChild(policyRow);
  card.appendChild(
    el(
      "p",
      "muted",
      "A policy only activates after enough measured observations in a category; rollback restores the previous policy."
    )
  );

  const previewOut = el("div", "model-routing-preview");
  previewOut.id = "modelRoutingPreview";
  card.appendChild(previewOut);
  container.appendChild(card);
}

/* ── Metrics Update ─────────────────────────────────────────── */

// Always-visible AI brain status for the System panel: mode + provider + model
// from /status (status.app.brain), so which brain is answering is visible at a
// glance without reading JSON. Unknown/missing brain renders a neutral state.
function renderBrainStatus(status) {
  const container = byId("brainStatus");
  if (!container) return;
  const brain = status?.app?.brain || {};
  const active = Boolean(brain.model_configured);
  const effective = brain.effective_mode || (active ? "llm" : "scratch");
  const cloud = brain.cloud || {};
  const card = el("article", "info-card brain-card");
  card.appendChild(el("h4", "", "AI Brain"));
  const row = el("p", "brain-line");
  const modeText = effective === "scratch" ? "Local scratch brain" : effective === "llm" ? "Local LLM" : "Auto";
  row.appendChild(el("span", `pill ${active ? "ok" : "warn"}`, modeText));
  const provider = label(brain.provider || "unknown");
  row.appendChild(el("strong", "", provider + (brain.model ? ` · ${brain.model}` : "")));
  card.appendChild(row);
  card.appendChild(
    el(
      "p",
      "",
      effective === "scratch"
        ? "Answering locally with the built-in scratch brain. Switch back to Auto or Local LLM in the Chat panel to use Ollama."
        : active
          ? brain.provider === "cloud"
            ? "Chat and Explore synthesis use this cloud model."
            : "Chat and Explore synthesis use this local model."
          : "Auto mode: answering locally until the Ollama server is detected."
    )
  );
  // Cloud LLM telemetry: lifetime token usage (from the provider's own usage
  // blocks) and the last error verbatim — so a failing key/connection is
  // visible where the brain is monitored, not just at request time.
  if (cloud.configured) {
    const usage = cloud.usage;
    if (usage && typeof usage.total_tokens === "number") {
      card.appendChild(
        el(
          "p",
          "brain-usage",
          `Token usage — ${usage.total_tokens.toLocaleString()} total`
            + (usage.prompt_tokens ? ` (in ${usage.prompt_tokens.toLocaleString()}` : "")
            + (usage.completion_tokens ? `, out ${usage.completion_tokens.toLocaleString()})` : usage.prompt_tokens ? ")" : "")
            + (usage.requests ? ` across ${usage.requests} request${usage.requests === 1 ? "" : "s"}` : "")
        )
      );
    } else {
      card.appendChild(el("p", "brain-usage", "Token usage — none recorded yet (usage appears after the first cloud answer)."));
    }
    if (cloud.last_error) {
      const err = el("p", "brain-last-error");
      err.appendChild(el("span", "pill error", "Last error"));
      err.appendChild(el("span", "", ` ${cloud.last_error}`));
      card.appendChild(err);
    }
  }
  clearNode(container);
  container.appendChild(card);
}

/* ── Tracked Tasks (System panel) ───────────────────────────── */

function renderTaskList(tasks) {
  const container = byId("taskList");
  if (!container) return;
  clearNode(container);
  if (!Array.isArray(tasks) || !tasks.length) {
    container.appendChild(el("p", "task-empty", "No tracked tasks yet — every request you make creates one."));
    return;
  }
  tasks.slice(0, 30).forEach((task) => {
    const row = el("div", "task-row");
    const body = el("div", "task-row-body");
    body.appendChild(el("span", "task-row-title", task.title || "(untitled task)"));
    const when = task.created_at ? new Date(task.created_at).toLocaleString() : "";
    body.appendChild(el("span", "task-row-meta", `${label(task.status || "pending")} · ${label(task.kind || "general")} · ${when}`));
    row.appendChild(body);
    row.appendChild(el("span", `pill ${task.status === "completed" ? "ok" : task.status === "failed" ? "err" : "warn"}`, label(task.status || "pending")));
    const del = el("button", "cyber-btn danger small task-delete", "Delete");
    del.type = "button";
    del.addEventListener("click", () => deleteTask(task.id));
    row.appendChild(del);
    container.appendChild(row);
  });
}

async function deleteTask(id) {
  if (!id) return;
  await requestJson("/tasks/delete", { id });
  showToast("Task deleted");
  await refreshStatus();
}

// "Delete All Tasks" is protected twice: the button needs a second click to
// confirm (a misclick just disarms it), and the wipe itself is undoable for a
// short window via a toast Undo button backed by a server-side snapshot.
let clearTasksArmedTimer = null;

function disarmClearTasksButton() {
  clearTimeout(clearTasksArmedTimer);
  clearTasksArmedTimer = null;
  const button = byId("clearTasksButton");
  if (!button) return;
  button.classList.remove("armed");
  button.textContent = "Delete All Tasks";
}

async function clearAllTasks() {
  const button = byId("clearTasksButton");
  if (!button.classList.contains("armed")) {
    // First click: arm only — nothing is deleted yet.
    button.classList.add("armed");
    button.textContent = "Click again to delete ALL";
    clearTimeout(clearTasksArmedTimer);
    clearTasksArmedTimer = setTimeout(disarmClearTasksButton, 4000);
    return;
  }
  disarmClearTasksButton();
  const result = await requestJson("/tasks/clear", {});
  const deleted = result.deleted ?? 0;
  const undo = result.undo;
  if (!undo || !undo.token) {
    showToast(`Deleted ${deleted} task(s)`);
  } else {
    showToastWithAction({
      message: `Deleted ${deleted} task(s)`,
      actionLabel: "Undo",
      seconds: Number(undo.window_seconds) || 30,
      onAction: async () => {
        const restored = await requestJson("/tasks/clear/undo", { token: undo.token });
        showToast(`Restored ${restored.restored ?? 0} task(s)`);
        await refreshStatus();
      },
      onExpire: () => showToast("Undo window closed"),
    });
  }
  await refreshStatus();
}

function updateMetrics(status) {
  const app = status.app || {};
  const metrics = [
    ["Runtime", app.runtime_started ? "Running" : "Ready"],
    ["Modules", app.modules?.length || 0],
    ["Tasks", app.tracked_tasks || 0],
    ["Projects", app.projects || 0],
  ];
  const grid = byId("metricGrid");
  clearNode(grid);
  metrics.forEach(([name, value]) => {
    const card = el("article", "metric-card");
    card.appendChild(el("span", "", name));
    card.appendChild(el("strong", "", String(value)));
    grid.appendChild(card);
  });

  const capabilities = byId("capabilityList");
  clearNode(capabilities);
  const heading = el("div", "pill-row");
  heading.appendChild(el("span", "pill ok", "Modules"));
  heading.appendChild(el("span", "pill", "API actions update automatically"));
  capabilities.appendChild(heading);
  (app.modules || []).forEach((module) => {
    const item = el("div", "list-item");
    item.appendChild(el("strong", "", label(module)));
    item.appendChild(el("span", "", "Available"));
    capabilities.appendChild(item);
  });
  (status.api?.routes || []).forEach((route) => {
    const item = el("div", "list-item");
    item.appendChild(el("strong", "", route.path));
    item.appendChild(el("span", "pill", route.method));
    item.appendChild(el("p", "", route.description));
    capabilities.appendChild(item);
  });
}

/* ── Vision guided-click result card ───────────────────────── */

// A guided click renders its own card, not the generic JSON dump: action
// status, how the element was located, whether verification SAW the screen
// change ("Verified" vs "Unverified" vs the honest reason it could not),
// and any open bugs this verified click auto-resolved.
function renderVisionClickResult(target, data) {
  const verification = data.verification || {};
  const changed = verification.changed;
  const locatedBy = data.output && data.output.located_by ? String(data.output.located_by) : "ocr";
  const point = data.output && data.output.coordinates ? data.output.coordinates : null;

  const card = el("article", "info-card vision-result-card");
  card.appendChild(el("h4", "", `Guided click: ${String(data.label || "")}`));

  const statusRow = el("p", "pill-row");
  const statusOk = data.status === "completed";
  statusRow.appendChild(el("span", `pill ${statusOk ? "ok" : "error"}`, statusOk ? "Completed" : String(data.status || "failed")));
  if (changed === true) statusRow.appendChild(el("span", "pill ok", "Verified"));
  else if (changed === false) statusRow.appendChild(el("span", "pill error", "Unverified: no visible change"));
  else statusRow.appendChild(el("span", "pill warn", "Unverified"));
  statusRow.appendChild(el("span", "pill", `located by ${locatedBy}`));
  card.appendChild(statusRow);

  const lines = [];
  if (point) lines.push(`Clicked at (${point[0]}, ${point[1]})`);
  if (verification.changed_pct != null) lines.push(`Screen changed by ${verification.changed_pct}%`);
  if (verification.label_gone_near_click === true) lines.push("The label left the click area (button likely activated)");
  if (verification.note) lines.push(String(verification.note));
  if (typeof data.resolved_bugs === "number" && data.resolved_bugs > 0) {
    lines.push(`Auto-resolved ${data.resolved_bugs} open bug(s) for this flow — the log now records the passing evidence.`);
  }
  if (data.error) lines.push(`Error: ${String(data.error)}`);
  if (!lines.length) lines.push(textForSpeech(data) || "Click executed.");
  const list = el("ul", "vision-result-lines");
  lines.forEach((line) => list.appendChild(el("li", "", line)));
  card.appendChild(list);

  clearNode(target);
  target.appendChild(card);
}
