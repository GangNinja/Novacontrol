/**
 * The click gate for the roaming companion.
 *
 * A drag must not open the conversation, but the suppression belongs to that
 * one gesture. Touch releases outside the character produce no click at all,
 * so a flag cleared only by a click would swallow the next, real tap. The gate
 * resets on every new pointer-down and reports whether a click is the tail of
 * the drag that just ended.
 */

export type ClickGate = {
  pointerDown(): void;
  dragEnded(moved: boolean): void;
  consumeClick(): boolean;
};

export function createClickGate(): ClickGate {
  let suppress = false;
  return {
    pointerDown() {
      suppress = false;
    },
    dragEnded(moved: boolean) {
      suppress = Boolean(moved);
    },
    consumeClick() {
      if (!suppress) return false;
      suppress = false;
      return true;
    },
  };
}
