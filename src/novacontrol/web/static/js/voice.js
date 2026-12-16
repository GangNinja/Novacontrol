/* ── Voice System ───────────────────────────────────────────── */

function setupVoice() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const voiceButton = byId("voiceButton");
  const voiceChatButton = byId("voiceChatButton");
  const stopVoiceButton = byId("stopVoiceButton");

  if (!SpeechRecognition) {
    voiceButton.disabled = true;
    voiceChatButton.disabled = true;
    stopVoiceButton.disabled = true;
    setVoiceStatus("Voice is unavailable in this browser.");
    return;
  }

  state.recognition = new SpeechRecognition();
  state.recognition.continuous = false;
  state.recognition.interimResults = true;
  state.recognition.lang = "en-US";

  state.recognition.onstart = () => {
    state.voiceError = ""; // a successful mic acquisition clears any prior block
    setVoiceStatus("Listening...");
    if (window.NovaCompanion) window.NovaCompanion.onListening();
    if (window.NovaActivity) window.NovaActivity.voiceListening();
  };

  state.recognition.onresult = (event) => {
    let transcript = "";
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      transcript += event.results[index][0].transcript;
      if (!event.results[index].isFinal) {
        const live = voiceTargetInput();
        if (live) live.value = transcript.trim();
        return;
      }
    }
    transcript = transcript.trim();
    if (!transcript) return;
    const target = voiceTargetInput();
    if (target) target.value = transcript;
    if (window.NovaActivity) window.NovaActivity.voiceProcessing();
    if (state.voiceTarget === "companion" && window.NovaCompanion && typeof window.NovaCompanion.submitTranscript === "function") {
      setVoiceStatus("Sent to Nova");
      window.NovaCompanion.submitTranscript(transcript);
    } else if (state.voiceMode === "conversation") {
      setVoiceStatus("Thinking...");
      submitChat({ speak: true });
    } else {
      setVoiceStatus("Captured. Press Send when ready.");
    }
  };

  state.recognition.onerror = (event) => {
    const code = event.error || "unknown";
    if (code === "aborted") return; // abort on Stop is intentional, not a failure
    // Permission/device failures persist until fixed; transient ones (no speech,
    // network) only flash guidance and let the status return to ready.
    const persistent = ["not-allowed", "service-not-allowed", "security", "audio-capture"].includes(code);
    setVoiceError(code, persistent);
  };

  state.recognition.onend = () => {
    if (window.NovaCompanion) window.NovaCompanion.onListeningEnd();
    if (window.NovaActivity) {
      if (state.voiceError) window.NovaActivity.voiceError(voiceGuidance(state.voiceError)[0]);
      else window.NovaActivity.voiceEnd();
    }
    // A permission block must not be masked by the normal ready state.
    if (state.voiceError) {
      const [statusText] = voiceGuidance(state.voiceError);
      setVoiceStatus(statusText);
      return;
    }
    if (state.voiceMode !== "conversation" || !state.voiceChatActive) {
      setVoiceStatus("Voice ready");
    }
  };

  voiceButton.addEventListener("click", () => startVoice("dictation"));
  voiceChatButton.addEventListener("click", () => {
    state.voiceChatActive = true;
    startVoice("conversation");
  });
  stopVoiceButton.addEventListener("click", stopVoiceChat);
}

/* The one microphone can dictate into Chat or into the Nova workspace; the
 * active surface is chosen when capture starts and reset to Chat after. */
function voiceTargetInput() {
  return state.voiceTarget === "companion" ? byId("companionChatInput") : byId("chatInput");
}

function startVoice(mode, target) {
  if (!state.recognition) return;
  state.voiceMode = mode;
  state.voiceTarget = target === "companion" ? "companion" : "chat";
  try { state.recognition.abort(); } catch {}
  try {
    state.recognition.start();
  } catch (error) {
    const name = error && error.name ? String(error.name).toLowerCase() : "";
    if (name === "notallowederror" || /permission/i.test((error && error.message) || "")) {
      setVoiceError("not-allowed");
    } else {
      setVoiceStatus("Voice could not start.");
      renderVoiceNotice("Voice could not start. Allow microphone access, then press the voice button again.");
    }
  }
}

function voiceGuidance(code) {
  // Returns [status headline, actionable message] for a voice failure code.
  const guidance = {
    "not-allowed": [
      "Microphone blocked",
      "Microphone access was denied. Click the lock or info icon in the address bar, open Site settings, allow the microphone for this site, then reload the page and try again.",
    ],
    "service-not-allowed": [
      "Microphone blocked",
      "This site is not allowed to use the microphone. Allow microphone access in the browser's site settings, then reload the page and try again.",
    ],
    security: [
      "Microphone blocked",
      "The browser blocked microphone access (this can happen on insecure pages). Allow the microphone and make sure the page is served over HTTPS or localhost, then reload and try again.",
    ],
    "audio-capture": [
      "No microphone found",
      "No microphone was detected. Connect one or pick it in your system sound settings, then try again.",
    ],
    network: [
      "Voice service offline",
      "The speech recognition service could not be reached. Check your internet connection and try again.",
    ],
    "no-speech": [
      "No speech heard",
      "I did not hear anything. Speak closer to the microphone, check its volume, and try again.",
    ],
  };
  return guidance[code] || [
    "Voice input failed",
    `Voice input failed (${code}). Allow microphone access in the browser and try again.`,
  ];
}

function setVoiceError(code, persistent = true) {
  state.voiceError = persistent ? code : "";
  const [statusText, noticeText] = voiceGuidance(code);
  setVoiceStatus(statusText);
  renderVoiceNotice(noticeText);
  // A failed mic is a real interruption, not an idle moment.
  if (window.NovaCompanion) window.NovaCompanion.onRunError(statusText);
  if (window.NovaActivity) window.NovaActivity.voiceError(statusText);
}

function stopVoiceChat() {
  state.voiceChatActive = false;
  state.voiceMode = null;
  state.pendingSpeak = false;
  if (window.speechSynthesis) window.speechSynthesis.cancel();
  if (state.recognition) {
    try { state.recognition.abort(); } catch {}
  }
  if (window.NovaCompanion) window.NovaCompanion.onSpeechEnd();
  if (window.NovaActivity) window.NovaActivity.voiceEnd();
  setVoiceStatus("Voice stopped");
}

function setVoiceStatus(text) {
  const status = byId("voiceStatus");
  if (status) status.textContent = text;
}

function clearVoiceNotice() {
  const stream = byId("chatStream");
  if (!stream) return;
  stream.querySelectorAll(".voice-notice").forEach((node) => node.remove());
}

function renderVoiceNotice(text) {
  const stream = byId("chatStream");
  if (!stream) return;
  // Keep at most the latest voice notice; repeated failed attempts replace it.
  stream.querySelectorAll(".voice-notice").forEach((node) => node.remove());
  stream.classList.remove("empty-state");
  const notice = el("div", "answer-notice voice-notice");
  notice.appendChild(el("p", "", text));
  stream.appendChild(notice);
}

function speakLast() {
  if (!window.speechSynthesis) {
    renderVoiceNotice("Speech output is not available in this browser.");
    return;
  }
  const text = state.lastText || "No response yet.";
  // A notice from an earlier attempt describes that attempt; leaving it up
  // while a new utterance speaks contradicts what the reader is hearing.
  clearVoiceNotice();
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  let started = false;
  // A browser can accept the utterance and never start it (no output device, an
  // engine that never initialised). Without this check the control looks like it
  // worked while nothing is said and no error ever arrives.
  const watchdog = setTimeout(() => {
    if (started || window.speechSynthesis.speaking || window.speechSynthesis.pending) return;
    setVoiceStatus("Speech did not start");
    renderVoiceNotice(
      "Speech did not start — this browser reported a voice but never began playback. Check the device's audio output, then press Speak again."
    );
    if (window.NovaCompanion) window.NovaCompanion.onSpeechEnd();
    if (window.NovaActivity) window.NovaActivity.voiceEnd();
  }, 1600);
  const settle = () => { if (watchdog) clearTimeout(watchdog); };
  utterance.onstart = () => {
    started = true;
    settle();
    clearVoiceNotice();
    setVoiceStatus("Speaking...");
    if (window.NovaCompanion) window.NovaCompanion.onSpeechStart();
    if (window.NovaActivity) window.NovaActivity.voiceSpeaking();
  };
  utterance.onend = () => {
    settle();
    setVoiceStatus(state.voiceChatActive ? "Voice ready" : "Voice output ready");
    if (window.NovaCompanion) window.NovaCompanion.onSpeechEnd();
    if (window.NovaActivity) window.NovaActivity.voiceEnd();
  };
  // A voice can exist and still refuse to speak (no output device, the engine
  // was never started, a policy block). Silence with a "Speaking" status is
  // exactly the failure this handler exists to surface.
  utterance.onerror = (event) => {
    settle();
    const code = event && event.error ? String(event.error) : "unknown";
    // The page cancelling its own utterance is not a failure.
    if (code === "canceled" || code === "cancelled" || code === "interrupted") return;
    setVoiceStatus("Speech failed");
    renderVoiceNotice(
      `Speech output failed (${code}). The answer is still on screen — check the device's audio output, then press Speak again.`
    );
    if (window.NovaCompanion) window.NovaCompanion.onSpeechEnd();
    if (window.NovaActivity) window.NovaActivity.voiceEnd();
  };
  window.speechSynthesis.speak(utterance);
}
