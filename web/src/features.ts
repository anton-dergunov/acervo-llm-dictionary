import { useSyncExternalStore } from "react";

/**
 * What this server has, of the parts a server may lack (`docs/architecture/server.md`, "What a server
 * has"). **A part it lacks is not shown**: no button, no tab and no Settings page, rather than a
 * control that answers that it is not configured.
 *
 * `/health` says so (`App.tsx` asks once a session), and the last answer is kept on this device, so
 * the interface opens as it was and is right with the server out of reach. Until a server has
 * answered at all, everything is shown: unknown never hides a feature the owner has.
 */
export interface Features {
  /** The spoken-usage corpus: finding a clip, and Settings ▸ Clips. */
  clips: boolean;
  /** The loop generator: making a loop and changing its music. Loops already made still play. */
  loops: boolean;
  /** Anki: strength bars, the hardest words, and Settings ▸ Anki. */
  anki: boolean;
  /** The meaning map. */
  map: boolean;
  /** Reading a photo. */
  photo: boolean;
  /** A place for compiled dictionaries, stored on this device from there. Those looked up on the web
      need none. */
  dictionaries: boolean;
  /** The nightly git backup. */
  backup: boolean;
}

const KEY = "acervo-features";
const ALL: Features = { clips: true, loops: true, anki: true, map: true, photo: true, dictionaries: true, backup: true };

const listeners = new Set<() => void>();
let current: Features | null = null;

function read(): Features {
  try {
    const stored = JSON.parse(localStorage.getItem(KEY) || "{}") as Partial<Features>;
    return Object.fromEntries(Object.keys(ALL).map((name) => [name, stored[name as keyof Features] !== false])) as unknown as Features;
  } catch { return ALL; }
}

export function features(): Features {
  return current ??= read();
}

/** What a server just said. The same answer again changes nothing, so nothing is drawn again. */
export function learnFeatures(told: Features): void {
  const known = features();
  if ((Object.keys(ALL) as (keyof Features)[]).every((name) => known[name] === told[name])) return;
  current = { ...told };
  try { localStorage.setItem(KEY, JSON.stringify(current)); } catch { /* asked again next time */ }
  listeners.forEach((listener) => listener());
}

/** On signing out: the next server is another one. */
export function forgetFeatures(): void {
  current = null;
  try { localStorage.removeItem(KEY); } catch { /* nothing was kept */ }
  listeners.forEach((listener) => listener());
}

export function useFeatures(): Features {
  return useSyncExternalStore((listener) => {
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  }, features);
}
