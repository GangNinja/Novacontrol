/**
 * NOVA's voice adapter.
 *
 * It wraps the browser's own Web Speech APIs and nothing else: there is no
 * recorded sample, no simulated transcript and no synthetic "listening" pulse.
 * When a browser does not expose the API (or denies the microphone) the
 * capability is reported as unavailable and text interaction is unaffected.
 *
 * The functions take an explicit scope so they can be exercised with a fake
 * window in tests; the default is the real `window`.
 */

export type SpeechSupport = "available" | "unavailable" | "unsupported";

export type VoiceCapability = {
  input: SpeechSupport;
  output: SpeechSupport;
  detail: string;
};

type AnyScope = Record<string, any>;

export function voiceScope(): AnyScope | null {
  if (typeof window === "undefined") return null;
  return window as unknown as AnyScope;
}

export function detectVoiceCapability(scope: AnyScope | null = voiceScope()): VoiceCapability {
  if (!scope) {
    return {
      input: "unsupported",
      output: "unsupported",
      detail: "Voice needs a browser window; this surface has none. Text interaction is unaffected.",
    };
  }
  const Recognition = scope.SpeechRecognition || scope.webkitSpeechRecognition;
  const synth = scope.speechSynthesis;
  const Utterance = scope.SpeechSynthesisUtterance;
  const input: SpeechSupport = typeof Recognition === "function" ? "available" : "unsupported";
  const output: SpeechSupport = synth && typeof Utterance === "function" ? "available" : "unsupported";
  const detail =
    input === "available" && output === "available"
      ? "Browser speech recognition and synthesis are available."
      : input === "available"
        ? "Speech input is available; this browser has no speech output."
        : output === "available"
          ? "Speech output is available; this browser does not expose speech recognition."
          : "This browser does not expose the Web Speech APIs. Text interaction remains fully functional.";
  return { input, output, detail };
}

export function describeVoiceError(code: string): string {
  switch (code) {
    case "not-allowed":
    case "service-not-allowed":
      return "Microphone access was denied. Allow it in the browser, or type instead.";
    case "audio-capture":
      return "No microphone is available to this browser.";
    case "network":
      return "The speech service could not be reached.";
    case "no-speech":
      return "No speech was detected; nothing was transcribed.";
    case "aborted":
      return "Voice input was stopped.";
    default:
      return `Speech recognition reported ${code || "an error"}.`;
  }
}

export type VoiceInputOptions = {
  scope?: AnyScope | null;
  lang?: string;
  onStart?: () => void;
  onInterim?: (text: string) => void;
  onTranscript?: (text: string) => void;
  onError?: (code: string, detail: string) => void;
  onEnd?: () => void;
};

export type VoiceInputHandle = { stop: () => void };

/**
 * Start one real recognition session. Returns null when the API is absent or
 * refuses to start, and reports why through `onError`.
 */
export function startVoiceInput(options: VoiceInputOptions): VoiceInputHandle | null {
  const scope = options.scope === undefined ? voiceScope() : options.scope;
  const Recognition = scope && (scope.SpeechRecognition || scope.webkitSpeechRecognition);
  if (typeof Recognition !== "function") {
    options.onError?.("unsupported", detectVoiceCapability(scope).detail);
    return null;
  }
  let recognition: any;
  try {
    recognition = new Recognition();
  } catch (error: any) {
    options.onError?.("unsupported", String(error?.message || "Speech recognition could not start."));
    return null;
  }
  recognition.lang = options.lang || "en-IN";
  recognition.interimResults = true;
  recognition.continuous = false;
  recognition.maxAlternatives = 1;

  let stopped = false;
  let finalText = "";
  recognition.onstart = () => options.onStart?.();
  recognition.onresult = (event: any) => {
    let interim = "";
    const results = event?.results;
    if (!results) return;
    for (let index = event.resultIndex ?? 0; index < results.length; index += 1) {
      const result = results[index];
      const transcript = String(result?.[0]?.transcript || "");
      if (result?.isFinal) finalText += transcript;
      else interim += transcript;
    }
    if (interim.trim()) options.onInterim?.(interim.trim());
    const text = finalText.trim();
    if (text) {
      finalText = "";
      options.onTranscript?.(text);
    }
  };
  recognition.onerror = (event: any) => {
    stopped = true;
    const code = String(event?.error || "voice-error");
    options.onError?.(code, describeVoiceError(code));
  };
  recognition.onend = () => options.onEnd?.();
  try {
    recognition.start();
  } catch (error: any) {
    options.onError?.("start-failed", String(error?.message || "Speech recognition could not start."));
    return null;
  }
  return {
    stop: () => {
      stopped = true;
      try {
        recognition.stop();
      } catch {
        /* stopping an already-ended recogniser is not a failure */
      }
    },
  };
}

export type SpeakOptions = {
  scope?: AnyScope | null;
  lang?: string;
  rate?: number;
  pitch?: number;
  onStart?: () => void;
  onEnd?: (cancelled: boolean) => void;
  onError?: (detail: string) => void;
};

/**
 * Speak one real utterance. Returns false (and reports why) when synthesis is
 * unavailable, so the caller never enters SPEAKING without audio.
 */
export function speakText(text: string, options: SpeakOptions = {}): boolean {
  const scope = options.scope === undefined ? voiceScope() : options.scope;
  const synth = scope && scope.speechSynthesis;
  const Utterance = scope && scope.SpeechSynthesisUtterance;
  const value = String(text || "").trim();
  if (!value) return false;
  if (!synth || typeof Utterance !== "function") {
    options.onError?.(detectVoiceCapability(scope).detail);
    return false;
  }
  let utterance: any;
  try {
    utterance = new Utterance(value.slice(0, 600));
  } catch (error: any) {
    options.onError?.(String(error?.message || "Speech output could not start."));
    return false;
  }
  utterance.lang = options.lang || "en-IN";
  utterance.rate = options.rate ?? 1.02;
  utterance.pitch = options.pitch ?? 1;
  let cancelled = false;
  utterance.onstart = () => options.onStart?.();
  utterance.onend = () => options.onEnd?.(cancelled);
  utterance.onerror = (event: any) => {
    const detail = String(event?.error || "speech-output-error");
    options.onError?.(detail === "canceled" || detail === "interrupted" ? "Speech output was interrupted." : `Speech output failed: ${detail}`);
    options.onEnd?.(true);
  };
  try {
    synth.cancel();
    synth.speak(utterance);
  } catch (error: any) {
    options.onError?.(String(error?.message || "Speech output could not start."));
    return false;
  }
  return true;
}

export function stopSpeaking(scope: AnyScope | null = voiceScope()): void {
  try {
    scope?.speechSynthesis?.cancel();
  } catch {
    /* nothing to stop */
  }
}

/** Mark an utterance as cancelled before cancelling, so `onend` is truthful. */
export function makeCancelableSpeech(
  speak: (text: string, options?: SpeakOptions) => boolean,
  text: string,
  options: SpeakOptions = {},
) {
  let cancelled = false;
  const started = speak(text, {
    ...options,
    onEnd: (interrupted) => options.onEnd?.(interrupted || cancelled),
  });
  return {
    started,
    cancel: () => {
      cancelled = true;
      stopSpeaking(options.scope === undefined ? voiceScope() : options.scope);
    },
  };
}
