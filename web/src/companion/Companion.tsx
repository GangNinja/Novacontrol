import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type KeyboardEvent as ReactKeyboardEvent,
} from "react";
import { createPortal } from "react-dom";
import { NovaAvatar } from "./avatar/NovaAvatar";
import {
  patchPresencePrefs,
  readPresencePrefs,
  subscribePresencePrefs,
  type PresencePrefs,
} from "./avatar/presencePrefs";
import {
  Activity,
  ArrowUpRight,
  Check,
  ChevronDown,
  CircleAlert,
  Clock3,
  Command,
  CornerDownLeft,
  LoaderCircle,
  Mic,
  MicOff,
  Pause,
  Play,
  Radio,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { apiPost, hasLocalSession } from "../api";
import { useApi, useRoute, navigate } from "../hooks";
import { useMarketOverview } from "../marketOverview";
import { titleForRoute } from "../nav";
import {
  COMPANION_STAGE_LABELS,
  COMPANION_STAGE_ORDER,
  COMPANION_STATES,
  COMPANION_STATE_ORDER,
  type CompanionState,
} from "./model";
import {
  attentionBriefing,
  briefingForContext,
  buildCompanionContext,
  contextFacts,
  displayValue,
  NOVA_PROMPTS,
  scopeForPage,
  type CompanionContext,
  type NovaAction,
} from "./conversation";
import {
  askNova,
  cancelCompanionWork,
  clearConversation,
  companionActivity,
  dismissCompanionApproval,
  dismissCompanionError,
  getCompanionSnapshot,
  noteLinkFailure,
  noteOperatorFocus,
  noteOverview,
  noteSpeechEnd,
  noteSpeechStart,
  noteVoiceError,
  noteVoiceListening,
  runCompanionDiscovery,
  setVoiceReplies,
  startCompanionSources,
  subscribeCompanion,
  type CompanionSnapshot,
  type ConversationMessage,
} from "./store";
import { OPERATION_STATUS_LABELS, isActiveStatus } from "./activity";
import { detectVoiceCapability, speakText, startVoiceInput, stopSpeaking } from "./voice";

function useCompanion() {
  return useSyncExternalStore(subscribeCompanion, getCompanionSnapshot, getCompanionSnapshot);
}

function mouthPath(kind: string, openness = 2.6): string {
  const y = 112;
  switch (kind) {
    case "small":
      return `M91 ${y} Q100 ${y + 2} 109 ${y}`;
    case "flat":
      return `M90 ${y} L110 ${y}`;
    case "focus":
      return `M89 ${y} Q100 ${y + 3.4} 111 ${y - 0.6}`;
    case "sad":
      return `M90 ${y + 3} Q100 ${y - 2.2} 110 ${y + 3}`;
    case "talk":
      return `M89 ${y - 0.5} Q100 ${y + Math.max(1, openness)} 111 ${y - 0.5}`;
    default:
      return `M90 ${y} Q100 ${y + 2.8} 110 ${y}`;
  }
}

/**
 * NOVA's original character. It is inline SVG with CSS motion only:
 *
 * - a crest, two signal antennae and a shoulder mantle give a recognisable
 *   silhouette rather than a circular emoji;
 * - the visor, eyes, brows, mouth and head tilt are derived from the state
 *   table, not from a random blink;
 * - the orbit, core and scan layers are ambient motion and stop completely
 *   under `prefers-reduced-motion`.
 */
/**
 * The desk's character: the avatar exported from Bible Strong Avatar Lab, drawn
 * by the official `@bible-strong/avatar-react` renderer. This component keeps
 * its old name and props so every existing call site renders the official
 * character instead of the hand-drawn face it replaced.
 */
function NovaCharacter({
  state,
  size = 64,
  label,
}: {
  state: CompanionState;
  size?: number;
  label?: string;
}) {
  return <NovaAvatar companionState={state} size={size} label={label} />;
}

function StateSignal({ snapshot }: { snapshot: CompanionSnapshot }) {
  const spec = COMPANION_STATES[snapshot.state];
  return (
    <span className={`nova-signal tone-${spec.tone}`}>
      <i aria-hidden="true" />
      <span>{spec.label}</span>
    </span>
  );
}

function SourceLine({ context }: { context: CompanionContext }) {
  return (
    <span className={`nova-source ${context.live === "offline" ? "is-muted" : ""}`}>
      <Radio size={11} aria-hidden="true" />
      {context.live === "offline" ? "No live overview" : context.live === "loading" ? "Reading live overview…" : "Live overview"}
    </span>
  );
}

function ContextBand({ context, overview }: { context: CompanionContext; overview: ReturnType<typeof useMarketOverview> }) {
  const facts = contextFacts(context).slice(0, 3);
  return (
    <section className="nova-context-card" aria-label={`${context.scope.label} context`}>
      <div className="nova-context-card__head">
        <div>
          <span className="nova-kicker">Workspace context</span>
          <strong>{context.scope.label}</strong>
        </div>
        <SourceLine context={context} />
      </div>
      <p>{context.scope.description}</p>
      <div className="nova-context-facts">
        {facts.map((fact) => (
          <span key={fact.label} data-missing={fact.missing ? "true" : "false"}>
            <small>{fact.label}</small>
            <b>{fact.value}</b>
          </span>
        ))}
      </div>
      <div className="nova-context-foot">
        <span>{context.liveDetail}</span>
        <button type="button" onClick={() => overview.refresh()} disabled={overview.refreshing}>
          <RefreshCw size={12} className={overview.refreshing ? "spin" : undefined} />
          {overview.refreshing ? "Refreshing" : "Refresh live state"}
        </button>
      </div>
    </section>
  );
}

function StageRail({ stage }: { stage: CompanionSnapshot["stage"] }) {
  return (
    <ol className="nova-stage-rail" aria-label="Real task stage">
      {COMPANION_STAGE_ORDER.map((item) => (
        <li key={item} aria-current={item === stage ? "step" : undefined} data-active={item === stage ? "true" : "false"}>
          <i aria-hidden="true" />
          <span>{COMPANION_STAGE_LABELS[item]}</span>
        </li>
      ))}
    </ol>
  );
}

function MessageCard({ message, onAction }: { message: ConversationMessage; onAction: (action: NovaAction) => void }) {
  if (message.role === "operator") {
    return (
      <article className="nova-message nova-message--operator">
        <span className="nova-message-role">You</span>
        <p>{message.text}</p>
      </article>
    );
  }
  return (
    <article className={`nova-message nova-message--nova tone-${message.tone || "info"}`}>
      <span className="nova-message-role">
        <Sparkles size={11} aria-hidden="true" /> NOVA
      </span>
      <p>{message.text}</p>
      {message.pending && (
        <span className="nova-message-pending">
          <LoaderCircle size={10} className="spin" /> waiting for the backend
        </span>
      )}
      {message.facts && message.facts.length > 0 && (
        <div className="nova-answer-facts">
          {message.facts.map((fact) => (
            <span key={`${message.id}-${fact.label}`} data-missing={fact.missing ? "true" : "false"}>
              <small>{fact.label}</small>
              <b>{fact.value}</b>
            </span>
          ))}
        </div>
      )}
      <div className="nova-message-meta">
        {message.source && <span>{message.source}</span>}
        {message.action && (
          <button type="button" onClick={() => onAction(message.action!)}>
            {message.action.label} <ArrowUpRight size={12} />
          </button>
        )}
      </div>
    </article>
  );
}

function RoamingCompanionControls() {
  const [prefs, setPrefs] = useState<PresencePrefs>(() => readPresencePrefs());
  useEffect(() => subscribePresencePrefs(() => setPrefs(readPresencePrefs())), []);

  const update = (patch: Partial<PresencePrefs>) => setPrefs(patchPresencePrefs(patch));
  const status = !prefs.visible
    ? "hidden"
    : prefs.autoPosition
      ? "visible · auto position"
      : "visible · manual position";

  return (
    <section className="nova-roaming" aria-label="Roaming companion">
      <div className="nova-roaming-head">
        <div>
          <span className="nova-kicker">Workspace companion</span>
          <h3>Roaming companion</h3>
        </div>
        <span className="nova-roaming-state">{status}</span>
      </div>
      <div className="nova-roaming-actions">
        <button
          type="button"
          className="nova-button"
          aria-pressed={prefs.visible}
          onClick={() => update({ visible: !prefs.visible })}
        >
          {prefs.visible ? "Hide companion" : "Show companion"}
        </button>
        <button
          type="button"
          className="nova-button nova-button--quiet"
          aria-pressed={prefs.autoPosition}
          onClick={() => update({ autoPosition: !prefs.autoPosition })}
        >
          Auto position
        </button>
        <button
          type="button"
          className="nova-button nova-button--quiet"
          aria-pressed={prefs.autoExplore}
          onClick={() => update({ autoExplore: !prefs.autoExplore, paused: false })}
        >
          Auto explore
        </button>
        <button
          type="button"
          className="nova-button nova-button--quiet"
          onClick={() => update({ pos: null, manual: false, autoPosition: true })}
        >
          Reset position
        </button>
      </div>
      <p className="nova-muted">
        The roaming character is separate from this workspace. Hiding or moving it never changes this conversation, and
        with auto position on it only moves when its spot would cover real desk content.
      </p>
    </section>
  );
}

function AutonomyControls() {
  const autonomy = useApi<any>("/market/autonomy/status", { refreshMs: 30_000, observe: false });
  const [operatorToken, setOperatorToken] = useState("");
  const [busy, setBusy] = useState("");
  const [confirmStop, setConfirmStop] = useState(false);

  const authorized = Boolean(autonomy.data?.operator_authorized && autonomy.data?.operator_authorization_configured);
  // The local cookie is an admin-equivalent operator credential; the token
  // field is only needed for a remote or explicitly authenticated session.
  const operatorReady = Boolean(operatorToken) || hasLocalSession();
  const paused = autonomy.data?.paused === true || String(autonomy.data?.mode || "") === "paused";

  const control = async (action: "pause" | "resume" | "stop") => {
    setBusy(action);
    try {
      await apiPost(`/market/autonomy/${action}`, {}, undefined, { operatorToken });
      autonomy.refresh();
    } catch {
      /* The API client's real failure is surfaced by the companion error state. */
    } finally {
      setBusy("");
      setConfirmStop(false);
    }
  };

  return (
    <section className="nova-runtime" aria-label="Autonomy runtime controls">
      <div className="nova-runtime-head">
        <h3>Runtime controls</h3>
        <span className="nova-runtime-state">{autonomy.data?.runtime_state || autonomy.data?.mode || "reading…"}</span>
      </div>
      {autonomy.error && <p className="nova-muted">Autonomy state unavailable. Controls fail closed.</p>}
      {!autonomy.data && !autonomy.error && <p className="nova-muted">Reading the autonomy gate…</p>}
      {autonomy.data && !authorized && (
        <p className="nova-muted">
          Controls are disabled. The backend requires <code>NOVACONTROL_AUTONOMY_OPERATOR_TOKEN</code> and an operator-authorized session.
        </p>
      )}
      {autonomy.data && authorized && (
        <>
          <label className="nova-token-field">
            <span>Operator token</span>
            <input
              type="password"
              value={operatorToken}
              onChange={(event) => setOperatorToken(event.target.value)}
              placeholder={hasLocalSession() ? "Local session active" : "Required for every autonomy control"}
              autoComplete="off"
            />
          </label>
          <div className="nova-runtime-actions">
            {!paused ? (
              <button type="button" className="nova-button" disabled={!operatorReady || busy === "pause"} onClick={() => control("pause")}>
                {busy === "pause" ? <LoaderCircle size={13} className="spin" /> : <Pause size={13} />} Pause
              </button>
            ) : (
              <button type="button" className="nova-button" disabled={!operatorReady || busy === "resume"} onClick={() => control("resume")}>
                {busy === "resume" ? <LoaderCircle size={13} className="spin" /> : <Play size={13} />} Resume
              </button>
            )}
            {!confirmStop ? (
              <button type="button" className="nova-button nova-button--quiet" disabled={!operatorReady} onClick={() => setConfirmStop(true)}>
                <Square size={12} /> Stop…
              </button>
            ) : (
              <span className="nova-confirm">
                Stop the loop? Protective exits stop with it.
                <button type="button" className="nova-button nova-button--danger" disabled={busy === "stop"} onClick={() => control("stop")}>
                  Confirm stop
                </button>
                <button type="button" className="nova-button nova-button--quiet" onClick={() => setConfirmStop(false)}>
                  Cancel
                </button>
              </span>
            )}
          </div>
          <p className="nova-muted">Pause blocks new decision runs. Protective exits and reconciliation keep running. NOVA has no order-entry path.</p>
        </>
      )}
    </section>
  );
}

function CompanionWorkspace({ onClose }: { onClose: () => void }) {
  const snapshot = useCompanion();
  const overview = useMarketOverview();
  const route = useRoute();
  const [input, setInput] = useState("");
  const [now, setNow] = useState(() => Date.now());
  const [runtimeOpen, setRuntimeOpen] = useState(false);
  const [safeTaskRunning, setSafeTaskRunning] = useState(false);
  const [safeTaskNote, setSafeTaskNote] = useState("");
  const [confirmClear, setConfirmClear] = useState(false);
  const [voiceReplies, setVoiceRepliesState] = useState(() => snapshot.voice.repliesEnabled);
  const [voiceNote, setVoiceNote] = useState("");
  const voice = useMemo(() => detectVoiceCapability(), []);
  const recognitionRef = useRef<{ stop: () => void } | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const transcriptRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLElement>(null);
  const previousFocus = useRef<HTMLElement | null>(null);
  const title = titleForRoute(route.page, route.section);
  const context = useMemo(
    () =>
      buildCompanionContext(
        { page: route.page, section: route.section, path: route.path, title },
        overview.data,
        {
          loading: overview.loading,
          failed: Boolean(overview.error),
          error: overview.error?.detail || null,
          activity: companionActivity(snapshot),
        },
      ),
    [route.page, route.section, route.path, title, overview.data, overview.loading, overview.error, snapshot],
  );
  const briefing = useMemo(() => briefingForContext(context), [context]);
  const attention = useMemo(() => attentionBriefing(context), [context]);
  const agents = useApi<any>("/market/multiagent/status", { refreshMs: 30_000, observe: false });
  const agentRows = useMemo(() => {
    const body = agents.data || {};
    const rows = Array.isArray(body.agents) ? body.agents : Array.isArray(body.active_agents) ? body.active_agents : [];
    return rows.slice(0, 4);
  }, [agents.data]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(
    () => () => {
      recognitionRef.current?.stop();
      recognitionRef.current = null;
      noteVoiceListening(false);
      stopSpeaking();
      noteSpeechEnd();
    },
    [],
  );

  // A pending answer grows in place when its result and facts arrive. Keying
  // only on the message count left the newest answer clipped below the fold.
  const transcriptSignature = snapshot.conversation
    .map((message) => `${message.id}:${message.pending ? 1 : 0}:${message.text.length}:${message.facts?.length ?? 0}`)
    .join("|");

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const transcript = transcriptRef.current;
      if (!transcript) return;
      transcript.scrollTop = snapshot.conversation.length === 0 ? 0 : transcript.scrollHeight;
    });
    return () => window.cancelAnimationFrame(frame);
  }, [transcriptSignature]);

  useEffect(() => {
    previousFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const focusTimer = window.setTimeout(() => inputRef.current?.focus(), 20);

    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key !== "Tab" || !panelRef.current) return;
      const focusable = Array.from(
        panelRef.current.querySelectorAll<HTMLElement>(
          'button:not([disabled]), [href], input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ).filter((element) => element.offsetParent !== null);
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(focusTimer);
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
      noteOperatorFocus(false);
      previousFocus.current?.focus();
    };
  }, [onClose]);

  /** Read a grounded answer aloud through the browser voice, only when enabled. */
  const speak = (text: string) => {
    if (!voiceReplies) return;
    const started = speakText(text, {
      onStart: () => noteSpeechStart(text),
      onEnd: () => noteSpeechEnd(),
      onError: (detail) => {
        noteVoiceError(detail);
        setVoiceNote(detail);
      },
    });
    if (!started) setVoiceNote(voice.detail);
  };

  const ask = (question: string) => {
    const reply = askNova(question, context);
    setInput("");
    window.setTimeout(() => inputRef.current?.focus(), 0);
    if (!reply) return;
    if (reply.run?.kind === "discovery") {
      void runCompanionDiscovery().then((result) => {
        if (result.ok) speak(result.note);
        else if (!result.cancelled) setVoiceNote(result.note);
      });
      return;
    }
    speak(reply.text);
  };

  /**
   * Run one existing NM-05 discovery cycle through the store, which records the
   * real operation, its timeline steps and its cancellation. This has no order,
   * risk or autonomy-control path.
   */
  const runSafeAnalysis = async () => {
    setSafeTaskRunning(true);
    setSafeTaskNote("");
    const result = await runCompanionDiscovery();
    setSafeTaskNote(result.note);
    setSafeTaskRunning(false);
    if (result.ok) speak(result.note);
    else if (!result.cancelled) setVoiceNote(result.note);
  };

  const toggleListening = () => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      recognitionRef.current = null;
      return;
    }
    if (voice.input !== "available") {
      setVoiceNote(voice.detail);
      return;
    }
    setVoiceNote("");
    const handle = startVoiceInput({
      onStart: () => noteVoiceListening(true),
      onInterim: (text) => setInput(text),
      onTranscript: (text) => {
        recognitionRef.current = null;
        noteVoiceListening(false);
        setInput(text);
        ask(text);
      },
      onError: (_code, detail) => {
        recognitionRef.current = null;
        noteVoiceError(detail);
        setVoiceNote(detail);
      },
      onEnd: () => {
        recognitionRef.current = null;
        noteVoiceListening(false);
      },
    });
    recognitionRef.current = handle;
    if (!handle) setVoiceNote(voice.detail);
  };

  const toggleVoiceReplies = () => {
    const next = !voiceReplies;
    setVoiceRepliesState(next);
    setVoiceReplies(next);
    if (!next) {
      stopSpeaking();
      noteSpeechEnd();
    }
  };

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!input.trim()) return;
    ask(input);
  };

  const handleComposerKey = (event: ReactKeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (input.trim()) ask(input);
    }
  };

  const handleAction = (action: NovaAction) => {
    onClose();
    navigate(action.route);
  };

  const elapsed = snapshot.at ? Math.max(0, Math.round((now - snapshot.at) / 1000)) : 0;
  const hasConversation = snapshot.conversation.length > 0;
  const totalFacts = contextFacts(context);

  return createPortal(
    <div className="nova-scrim" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section
        className="nova-workspace"
        id="nova-workspace"
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="nova-workspace-title"
        aria-describedby="nova-workspace-desc"
        data-state={snapshot.state}
      >
        <header className="nova-workspace-head">
          <div className="nova-portrait nova-portrait--hero">
            <NovaCharacter state={snapshot.state} size={112} />
          </div>
          <div className="nova-workspace-identity">
            <div className="nova-eyebrow">NOVA · companion workspace</div>
            <h2 id="nova-workspace-title">
              NOVA
              <StateSignal snapshot={snapshot} />
            </h2>
            <p id="nova-workspace-desc">{snapshot.detail || briefing.text}</p>
            <div className="nova-head-meta">
              <span>{context.scope.label}</span>
              <span>{snapshot.liveChannel === "open" ? "Event stream open" : snapshot.liveChannel === "connecting" ? "Connecting event stream" : "Event stream unavailable"}</span>
              <span>{snapshot.inFlight} observed request{snapshot.inFlight === 1 ? "" : "s"} in flight</span>
            </div>
          </div>
          <div className="nova-head-actions">
            <span className="nova-shortcut" aria-hidden="true"><kbd>Alt</kbd><kbd>N</kbd></span>
            <button type="button" className="nova-icon-button" aria-label="Close NOVA workspace" onClick={onClose}>
              <X size={18} />
            </button>
          </div>
        </header>

        <div className="nova-sr-only" aria-live="polite">
          {snapshot.label}. {snapshot.detail || "No current operation."}
        </div>

        <ContextBand context={context} overview={overview} />

        <RoamingCompanionControls />

        <div className="nova-workspace-grid">
          <section className="nova-conversation" aria-label="Conversation with NOVA">
            <div className="nova-section-head">
              <div>
                <span className="nova-kicker">Grounded console</span>
                <h3>Ask from the live desk</h3>
              </div>
              {hasConversation &&
                (confirmClear ? (
                  <span className="nova-clear-confirm" role="status">
                    Clear this conversation?
                    <button
                      type="button"
                      className="nova-text-button"
                      onClick={() => {
                        clearConversation();
                        setConfirmClear(false);
                      }}
                    >
                      Clear
                    </button>
                    <button type="button" className="nova-text-button" onClick={() => setConfirmClear(false)}>
                      Keep
                    </button>
                  </span>
                ) : (
                  <button type="button" className="nova-text-button" onClick={() => setConfirmClear(true)}>
                    <Trash2 size={12} /> Clear
                  </button>
                ))}
            </div>

            <div className="nova-conversation-body" role="log" aria-live="polite" aria-relevant="additions" ref={transcriptRef}>
              <article className={`nova-briefing tone-${briefing.tone}`}>
                <span className="nova-message-role"><Radio size={11} aria-hidden="true" /> Live briefing</span>
                <p>{briefing.text}</p>
                {briefing.facts.length > 0 && (
                  <div className="nova-answer-facts">
                    {briefing.facts.slice(0, 4).map((fact) => (
                      <span key={`brief-${fact.label}`} data-missing={fact.missing ? "true" : "false"}>
                        <small>{fact.label}</small>
                        <b>{fact.value}</b>
                      </span>
                    ))}
                  </div>
                )}
                <div className="nova-message-meta"><span>{briefing.source}</span></div>
              </article>

              {!hasConversation && context.live !== "offline" && context.live !== "loading" && (
                <article className={`nova-briefing nova-briefing--attention tone-${attention.tone}`}>
                  <span className="nova-message-role"><CircleAlert size={11} aria-hidden="true" /> Attention check</span>
                  <p>{attention.text}</p>
                  <div className="nova-message-meta"><span>{attention.source}</span></div>
                </article>
              )}

              {snapshot.conversation.map((message) => (
                <MessageCard key={message.id} message={message} onAction={handleAction} />
              ))}
            </div>

            <div className="nova-prompts" aria-label="Suggested questions">
              {NOVA_PROMPTS.map((prompt) => (
                <button key={prompt.label} type="button" onClick={() => ask(prompt.question)} disabled={context.live === "loading"}>
                  {prompt.label}
                </button>
              ))}
            </div>

            <form className="nova-composer" onSubmit={submit}>
              <label htmlFor="nova-command" className="nova-sr-only">Ask NOVA about the live NovaMarket desk</label>
              <textarea
                id="nova-command"
                ref={inputRef}
                value={input}
                rows={2}
                placeholder="Ask about this workspace, risk, autonomy, forecasts…"
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={handleComposerKey}
                onFocus={() => noteOperatorFocus(true)}
                onBlur={() => noteOperatorFocus(false)}
                maxLength={800}
              />
              <div className="nova-composer-foot">
                <div className="nova-composer-tools">
                  <button
                    type="button"
                    className={`nova-icon-button nova-mic ${snapshot.voice.listening ? "is-live" : ""}`}
                    onClick={toggleListening}
                    disabled={voice.input !== "available"}
                    aria-pressed={snapshot.voice.listening}
                    aria-label={snapshot.voice.listening ? "Stop voice input" : "Start voice input"}
                    title={voice.detail}
                  >
                    {snapshot.voice.listening ? <MicOff size={15} /> : <Mic size={15} />}
                  </button>
                  <button
                    type="button"
                    className={`nova-icon-button ${voiceReplies ? "is-live" : ""}`}
                    onClick={toggleVoiceReplies}
                    disabled={voice.output !== "available"}
                    aria-pressed={voiceReplies}
                    aria-label={voiceReplies ? "Turn spoken replies off" : "Turn spoken replies on"}
                    title={voice.detail}
                  >
                    {voiceReplies ? <Volume2 size={15} /> : <VolumeX size={15} />}
                  </button>
                </div>
                <span className="nova-composer-hint"><CornerDownLeft size={11} /> Enter to send · Shift+Enter for a line</span>
                <button type="submit" className="nova-send" disabled={!input.trim() || context.live === "loading"}>
                  <Send size={14} /> Send
                </button>
              </div>
            </form>
            <p className="nova-voice-note" role="status">
              {voiceNote || snapshot.voice.detail}
            </p>
          </section>

          <aside className="nova-telemetry" aria-label="Current operation and activity">
            <section className="nova-operation">
              <div className="nova-section-head">
                <div>
                  <span className="nova-kicker">Current operation</span>
                  <h3>{snapshot.cancellable ? "Working" : snapshot.state === "idle" ? "Desk idle" : snapshot.label}</h3>
                </div>
                <span className="nova-operation-clock"><Clock3 size={11} /> {snapshot.state === "idle" ? "—" : `${elapsed}s`}</span>
              </div>
              {snapshot.cancellable && (
                <button type="button" className="nova-button nova-button--quiet nova-cancel" onClick={() => cancelCompanionWork()}>
                  <Square size={11} /> Cancel this request
                </button>
              )}
              <p>
                {snapshot.detail ||
                  (snapshot.cancellable
                    ? "A companion request is in flight. Its status is recorded in the timeline until the backend answers or it is cancelled."
                    : "No observed operation is in flight. NOVA is following real desk activity, not a timer.")}
              </p>
              <StageRail stage={snapshot.stage} />
              <dl className="nova-operation-facts">
                <div><dt>Live channel</dt><dd>{snapshot.liveChannel}</dd></div>
                <div><dt>Observed in flight</dt><dd>{snapshot.inFlight}</dd></div>
                <div><dt>Voice</dt><dd>{snapshot.voice.listening ? "listening" : snapshot.voice.speaking ? "speaking" : snapshot.voice.input === "available" ? "input ready" : "input unavailable"}</dd></div>
                <div><dt>Last verified</dt><dd>{snapshot.lastVerified ? `${snapshot.lastVerified.detail} · ${new Date(snapshot.lastVerified.at).toLocaleTimeString()}` : "none this session"}</dd></div>
              </dl>
              <div className="nova-safe-task">
                <div className="nova-safe-task-copy">
                  <span className="nova-kicker">Safe analysis</span>
                  <strong>NM-05 discovery</strong>
                  <span>Runs the real discovery cycle. It cannot place an order, change risk or alter autonomy.</span>
                </div>
                <button
                  type="button"
                  className="nova-button nova-button--quiet"
                  onClick={runSafeAnalysis}
                  disabled={safeTaskRunning || snapshot.cancellable}
                  aria-busy={safeTaskRunning || snapshot.cancellable}
                  aria-label="Run the NM-05 discovery cycle"
                >
                  {safeTaskRunning ? <LoaderCircle size={12} className="spin" /> : <Sparkles size={12} />}
                  {safeTaskRunning ? "Running…" : "Run discovery"}
                </button>
                {safeTaskNote && <p className="nova-safe-task-note" role="status">{safeTaskNote}</p>}
              </div>
            </section>

            {snapshot.pendingApproval && (
              <section className="nova-approval" aria-label="Waiting for approval" role="status">
                <div className="nova-section-head">
                  <div>
                    <span className="nova-kicker">Waiting for approval</span>
                    <h3>Operator authorization needed</h3>
                  </div>
                  <ShieldCheck size={15} />
                </div>
                <p>{snapshot.pendingApproval.detail}</p>
                <div className="nova-failure-foot">
                  <span>{new Date(snapshot.pendingApproval.at).toLocaleTimeString()} · nothing was executed</span>
                  <button type="button" className="nova-text-button" onClick={dismissCompanionApproval}>
                    <Check size={12} /> Dismiss
                  </button>
                </div>
              </section>
            )}

            {snapshot.lastError && (
              <section className="nova-failure" aria-label="Last failure">
                <div className="nova-section-head">
                  <div>
                    <span className="nova-kicker">Held failure</span>
                    <h3>Needs attention</h3>
                  </div>
                  <CircleAlert size={15} />
                </div>
                <p>{snapshot.lastError.detail}</p>
                <div className="nova-failure-foot">
                  <span>{new Date(snapshot.lastError.at).toLocaleTimeString()} · not cleared by a healthy poll</span>
                  <button type="button" className="nova-text-button" onClick={dismissCompanionError}><Check size={12} /> Dismiss</button>
                </div>
              </section>
            )}

            <section className="nova-activity">
              <div className="nova-section-head">
                <div>
                  <span className="nova-kicker">Observed activity</span>
                  <h3>Session timeline</h3>
                </div>
                <span className="nova-count">{snapshot.entries.length}</span>
              </div>
              {snapshot.operations.length ? (
                <ol className="nova-timeline nova-timeline--grouped">
                  {snapshot.operations.slice(0, 6).map((group) => (
                    <li
                      key={group.id}
                      className={`nova-timeline-group status-${group.status}`}
                      data-active={isActiveStatus(group.status) ? "true" : "false"}
                    >
                      <div className="nova-timeline-group__head">
                        <strong>{group.label}</strong>
                        <span className={`nova-status-chip status-${group.status}`}>
                          {OPERATION_STATUS_LABELS[group.status]}
                        </span>
                      </div>
                      <ol>
                        {group.steps.slice(0, 4).map((step) => (
                          <li key={step.id} className={`timeline-tone-${step.tone}`}>
                            <time dateTime={new Date(step.at).toISOString()}>
                              {new Date(step.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
                            </time>
                            <div><span>{step.detail}</span></div>
                          </li>
                        ))}
                      </ol>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="nova-muted">No observed request or event in this session yet. NOVA does not invent activity.</p>
              )}
            </section>

            <section className="nova-agents">
              <div className="nova-section-head">
                <div><span className="nova-kicker">Coordinator</span><h3>Active agents</h3></div>
                <span className="nova-count">{agentRows.length}</span>
              </div>
              {agents.error && <p className="nova-muted">The multi-agent coordinator did not answer.</p>}
              {!agents.data && !agents.error && <p className="nova-muted">Reading coordinator state…</p>}
              {agents.data && !agentRows.length && <p className="nova-muted">No agent cycle is active.</p>}
              {agentRows.length > 0 && (
                <ul className="nova-agent-list">
                  {agentRows.map((agent: any, index: number) => (
                    <li key={agent.agent_id || agent.id || index}>
                      <span className="nova-agent-dot" aria-hidden="true" />
                      <strong>{agent.name || agent.agent_id || `Agent ${index + 1}`}</strong>
                      <span>{agent.role || agent.state || "reported"}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="nova-runtime-section">
              <button type="button" className="nova-runtime-toggle" aria-expanded={runtimeOpen} onClick={() => setRuntimeOpen((value) => !value)}>
                <span><ShieldCheck size={13} /> Autonomy controls</span>
                <ChevronDown size={14} className={runtimeOpen ? "is-open" : undefined} />
              </button>
              {runtimeOpen && <AutonomyControls />}
              <p className="nova-muted">Cancellation stops this client's own request and is recorded as cancelled; it never claims the backend stopped. Pause, resume and stop belong to the real autonomy loop only.</p>
            </section>

            <section className="nova-model">
              <button type="button" className="nova-runtime-toggle" aria-expanded={false} disabled>
                <span><Activity size={13} /> Signal model · {COMPANION_STATE_ORDER.length} states</span>
                <span className="nova-count">{COMPANION_STATE_ORDER.length}</span>
              </button>
              <ul className="nova-state-list">
                {COMPANION_STATE_ORDER.map((item) => (
                  <li key={item} className={item === snapshot.state ? "is-current" : ""} aria-current={item === snapshot.state ? "true" : undefined}>
                    <span className={`nova-state-dot tone-${COMPANION_STATES[item].tone}`} aria-hidden="true" />
                    <strong>{COMPANION_STATES[item].label}</strong>
                    <span>{COMPANION_STATES[item].behavior.entry}</span>
                  </li>
                ))}
              </ul>
            </section>
          </aside>
        </div>

        <footer className="nova-workspace-foot">
          <div className="nova-foot-context">
            <span className="nova-kicker">Context</span>
            <strong>{context.scope.label}</strong>
            <span>{totalFacts.slice(0, 2).map((fact) => `${fact.label}: ${fact.value}`).join(" · ")}</span>
          </div>
          <div className="nova-foot-actions">
            <button type="button" className="nova-button nova-button--quiet" onClick={() => handleAction({ label: "Open activity", route: "activity" })}>
              <Activity size={13} /> Audit trail
            </button>
            <button type="button" className="nova-button nova-button--quiet" onClick={() => handleAction({ label: `Open ${context.scope.label}`, route: context.scope.target })}>
              <ArrowUpRight size={13} /> Open workspace
            </button>
          </div>
        </footer>
      </section>
    </div>,
    document.body,
  );
}

/**
 * The sidebar dock. Mounting it starts the companion's sources and unmounting
 * stops them: one stream, one listener set, no background work after the shell
 * is gone.
 */
export function CompanionDock() {
  const snapshot = useCompanion();
  const overview = useMarketOverview();
  const route = useRoute();
  const [open, setOpen] = useState(false);
  const scope = scopeForPage(route.page);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => startCompanionSources(), []);

  useEffect(() => {
    if (overview.data) noteOverview(overview.data);
    else if (overview.error) noteLinkFailure(overview.error.detail);
  }, [overview.data, overview.error]);

  useEffect(() => {
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.altKey && (event.key === "n" || event.key === "N")) {
        event.preventDefault();
        setOpen((value) => !value);
      }
    };
    window.addEventListener("keydown", onKey);
    const onOpen = () => setOpen(true);
    window.addEventListener("novamarket:nova-open", onOpen);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("novamarket:nova-open", onOpen);
    };
  }, []);

  const close = useCallback(() => {
    setOpen(false);
    window.setTimeout(() => triggerRef.current?.focus(), 0);
  }, []);

  const detail =
    snapshot.state === "error"
      ? snapshot.lastError?.detail || snapshot.detail
      : snapshot.state === "idle"
        ? overview.error
          ? "Live link unavailable — measurements are not guessed."
          : "Following real desk activity"
        : snapshot.detail;

  return (
    <div className="nova-dock" data-state={snapshot.state} data-tone={COMPANION_STATES[snapshot.state].tone}>
      <button
        ref={triggerRef}
        type="button"
        className="nova-dock-identity"
        onClick={() => setOpen(true)}
        aria-label={`NOVA companion. ${COMPANION_STATES[snapshot.state].label}. ${detail}. Open the companion workspace.`}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls="nova-workspace"
      >
        <span className="nova-portrait">
          <NovaCharacter state={snapshot.state} size={62} />
        </span>
        <span className="nova-dock-copy">
          <span className="nova-dock-brand">NOVA <i>companion</i></span>
          <span className="nova-dock-status">
            <StateSignal snapshot={snapshot} />
            <span className="nova-dock-context">{scope.label}</span>
          </span>
          <span className="nova-dock-detail" title={detail}>{detail || "Following real desk activity"}</span>
        </span>
        <span className="nova-dock-open" aria-hidden="true">
          <Command size={14} />
        </span>
      </button>
      <span className="nova-dock-shortcut" aria-hidden="true"><kbd>Alt</kbd><kbd>N</kbd></span>
      {open && <CompanionWorkspace onClose={close} />}
    </div>
  );
}

export { NovaCharacter as CompanionFace };
