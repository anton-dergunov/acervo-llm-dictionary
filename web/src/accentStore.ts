/**
 * Where Japanese words' pitch falls, kept on this device so the line over a word is there offline.
 *
 * Reference data, not the vocabulary, for the reasons `writing/strokeStore.ts` gives for the stroke
 * data: read from the server's pinned dataset (`deploy/acervo/accents/pin.json`), in an IndexedDB
 * database of its own, keyed by the dataset and the word, so it needs no invalidation. A word with no
 * accent is kept as null, so it is not asked for after every pull.
 *
 * Nothing here can fail a page: a word that cannot be asked about is drawn without its accent.
 */

import { useEffect, useState } from "react";
import { isKana, splitAccent } from "./accent";
import { backendSession, type AccentAnswer, type AccentWord } from "./api";
import { isJapanese } from "./furigana";

/** The dataset this interface keeps. Held equal to the pin by `tests/unit/server/test_accents.py`. */
export const ACCENT_DATASET = "kanjium@9ebca4589565";
/** What one request asks for: the server's bound. */
export const BATCH = 200;

const DATABASE_NAME = "acervo-accents";
const STORE = "words";

interface Stored { key: string; dataset: string; accent: number | null }

export interface AccentShelf {
  read(keys: string[]): Promise<Map<string, number | null>>;
  save(records: Map<string, number | null>): Promise<void>;
}

const keyOf = ({ headword, reading, pos }: AccentWord) => [ACCENT_DATASET, headword, reading ?? "", pos ?? ""].join("\t");

function request<T>(value: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    value.onsuccess = () => resolve(value.result);
    value.onerror = () => reject(value.error);
  });
}

function settled(transaction: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(transaction.error);
    transaction.onabort = () => reject(transaction.error);
  });
}

class IndexedShelf implements AccentShelf {
  private opened: Promise<IDBDatabase> | null = null;

  private open(): Promise<IDBDatabase> {
    this.opened ??= new Promise<IDBDatabase>((resolve, reject) => {
      const opening = indexedDB.open(DATABASE_NAME, 1);
      opening.onupgradeneeded = () => { opening.result.createObjectStore(STORE, { keyPath: "key" }); };
      opening.onsuccess = () => resolve(opening.result);
      opening.onerror = () => { this.opened = null; reject(opening.error); };
    }).then(async (database) => {
      await this.forgetOtherDatasets(database);
      return database;
    });
    return this.opened;
  }

  /** What an earlier pin left behind. */
  private async forgetOtherDatasets(database: IDBDatabase): Promise<void> {
    const transaction = database.transaction(STORE, "readwrite");
    const cursor = transaction.objectStore(STORE).openCursor();
    cursor.onsuccess = () => {
      const at = cursor.result;
      if (!at) return;
      if ((at.value as Stored).dataset !== ACCENT_DATASET) at.delete();
      at.continue();
    };
    await settled(transaction);
  }

  async read(keys: string[]): Promise<Map<string, number | null>> {
    const store = (await this.open()).transaction(STORE, "readonly").objectStore(STORE);
    const found = new Map<string, number | null>();
    await Promise.all(keys.map(async (key) => {
      const record = await request(store.get(key)) as Stored | undefined;
      if (record) found.set(key, record.accent);
    }));
    return found;
  }

  async save(records: Map<string, number | null>): Promise<void> {
    const transaction = (await this.open()).transaction(STORE, "readwrite");
    for (const [key, accent] of records) {
      transaction.objectStore(STORE).put({ key, dataset: ACCENT_DATASET, accent } satisfies Stored);
    }
    await settled(transaction);
  }
}

/** Where there is no IndexedDB — a test, a private window that refuses it. The store's memory is enough. */
const noShelf: AccentShelf = { read: async () => new Map(), save: async () => undefined };

export function createShelf(): AccentShelf {
  return typeof indexedDB !== "undefined" ? new IndexedShelf() : noShelf;
}

/** What the server is asked about a word, or null for one it is not asked about: not Japanese, not all
 *  read in kana, or with an accent of its own. */
export function accentWord(word: { language: string; headword: string; reading?: string | null; pos?: string | null }): AccentWord | null {
  if (!isJapanese(word.language)) return null;
  const headword = word.headword.trim();
  const { kana, accent } = splitAccent(word.reading ?? "");
  if (accent !== null || !isKana((kana || headword).replace(/\s+/g, ""))) return null;
  return { headword, reading: kana && kana !== headword ? kana : null, pos: word.pos ?? null };
}

export type Fetcher = (words: AccentWord[]) => Promise<AccentAnswer>;

export class AccentStore {
  private held = new Map<string, number | null>();

  constructor(private shelf: AccentShelf = createShelf(), private fetcher: Fetcher = (words) => backendSession.accents(words)) {}

  /** The accent if this page has already met the word, and undefined until it has. */
  peek(word: AccentWord): number | null | undefined {
    return this.held.get(keyOf(word));
  }

  /** Bring these words' accents here: from this device, and from the server for the rest. */
  async keep(words: AccentWord[]): Promise<void> {
    const wanted = new Map(words.map((word) => [keyOf(word), word] as const).filter(([key]) => !this.held.has(key)));
    if (!wanted.size) return;
    for (const [key, accent] of await this.shelf.read([...wanted.keys()]).catch(() => new Map<string, number | null>())) {
      this.held.set(key, accent);
      wanted.delete(key);
    }
    const missing = [...wanted];
    for (let start = 0; start < missing.length; start += BATCH) {
      const batch = missing.slice(start, start + BATCH);
      let answer: AccentAnswer;
      try {
        answer = await this.fetcher(batch.map(([, word]) => word));
      } catch {
        return; // Offline, or a server without them, which says so in its own log. The next pull asks again.
      }
      // A page older than its server: what it answers belongs to another dataset's name.
      if (answer.dataset !== ACCENT_DATASET) return;
      const fetched = new Map(batch.map(([key], index) => [key, answer.accents[index] ?? null] as const));
      for (const [key, accent] of fetched) this.held.set(key, accent);
      await this.shelf.save(fetched).catch(() => undefined);
    }
  }
}

let shared: AccentStore | null = null;
export function accentStore(): AccentStore {
  shared ??= new AccentStore();
  return shared;
}

/** What a conversation about the word is told: the accent looked up, null for none, nothing for a word that
 *  is not looked up or not met yet. A typed one is in the document already. */
export function lookedUpAccent(word: Parameters<typeof accentWord>[0], store: AccentStore = accentStore()): { pitchAccent?: number | null } {
  const asked = accentWord(word);
  const accent = asked ? store.peek(asked) : undefined;
  return accent === undefined ? {} : { pitchAccent: accent };
}

/** The accent a word is drawn with: the one its reading carries, else the one looked up, else null. */
export function useAccent(word: { language: string; headword: string; reading?: string | null; pos?: string | null },
                          store: AccentStore = accentStore()): number | null {
  const typed = isJapanese(word.language) ? splitAccent(word.reading ?? "").accent : null;
  const asked = accentWord(word);
  const key = asked && keyOf(asked);
  const [, arrived] = useState(0);
  useEffect(() => {
    if (!asked || store.peek(asked) !== undefined) return;
    let gone = false;
    void store.keep([asked]).then(() => { if (!gone && store.peek(asked) != null) arrived((count) => count + 1); });
    return () => { gone = true; };
    // `asked` is a new object every time; its key is what it says.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, store]);
  return typed ?? (asked ? store.peek(asked) ?? null : null);
}
