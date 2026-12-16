/**
 * The Bible Strong avatar for NovaMarket.
 *
 * `nova.avatar.json` is the file Bible Strong Avatar Lab exports for the Nova
 * character — the very same file NovaControl serves. It is drawn by the
 * official `@bible-strong/avatar-react` renderer (MIT); this component only
 * chooses the catalogue state and forwards the runtime's own options.
 */

import { useMemo } from "react";
import { createAvatar } from "@bible-strong/avatar-react";
import { avatarFor, NOVA_MARKET_STATE, type AvatarLook } from "./presence";
import type { CompanionSnapshot } from "../store";
import novaAvatarJson from "./nova.avatar.json";

type Character = ReturnType<typeof createAvatar>;

/* Created once, at import: `createAvatar` checks the exported file a single
 * time and returns a component. A bad file fails here, loudly, instead of
 * silently drawing nothing. */
let NovaCharacter: Character | null = null;
let loadError = "";
try {
  NovaCharacter = createAvatar(novaAvatarJson);
} catch (error) {
  loadError = `The exported avatar file was refused: ${error instanceof Error ? error.message : String(error)}`;
}

export type NovaAvatarProps = {
  /** A real companion snapshot, or a look worked out by the caller. */
  snapshot?: CompanionSnapshot;
  look?: AvatarLook;
  /** One of NovaMarket's own companion states (mapped through the table). */
  companionState?: string;
  state?: string;
  face?: string;
  size?: number;
  label?: string;
  lookAt?: [number, number] | null;
  paused?: boolean;
  className?: string;
};

/** The same identity everywhere, at any size. */
export function NovaAvatar({
  snapshot,
  look,
  companionState,
  state,
  face,
  size = 64,
  label,
  lookAt = null,
  paused = false,
  className = "nova-character",
}: NovaAvatarProps) {
  const resolved = useMemo<AvatarLook>(() => {
    if (look) return look;
    if (snapshot) return avatarFor(snapshot);
    if (companionState) return NOVA_MARKET_STATE[companionState] || NOVA_MARKET_STATE.idle;
    return { state: state || "idle", face };
  }, [look, snapshot, companionState, state, face]);

  if (!NovaCharacter) {
    return (
      <span className="nova-avatar-missing" role="status">
        {loadError || "Nova's exported avatar is not installed."}
      </span>
    );
  }

  const Character = NovaCharacter;
  return (
    <Character
      state={resolved.state}
      face={resolved.face}
      size={size}
      lookAt={lookAt}
      paused={paused}
      className={className}
      ariaLabel={label || "Nova, the Bible Strong avatar companion"}
    />
  );
}

export const novaAvatarDetails = {
  file: "src/companion/avatar/nova.avatar.json",
  runtime: "@bible-strong/avatar-react@1.3.0",
  exported: true,
  error: loadError,
};
