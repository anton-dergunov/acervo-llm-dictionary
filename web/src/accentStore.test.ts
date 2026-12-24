import { IDBFactory } from "fake-indexeddb";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ACCENT_DATASET, AccentStore, accentWord, BATCH, createShelf } from "./accentStore";
import type { AccentAnswer, AccentWord } from "./api";

const ACCENTS: Record<string, number> = { 箸: 1, 橋: 2 };
const server = (dataset = ACCENT_DATASET) => vi.fn(async (words: AccentWord[]): Promise<AccentAnswer> =>
  ({ dataset, accents: words.map((word) => ACCENTS[word.headword] ?? null) }));
const word = (headword: string, reading: string | null = null) => ({ headword, reading, pos: "noun" });

describe("pitch accents on the device", () => {
  beforeEach(() => {
    Object.defineProperty(globalThis, "indexedDB", { configurable: true, value: new IDBFactory() });
  });
  afterEach(() => {
    Object.defineProperty(globalThis, "indexedDB", { configurable: true, value: undefined });
  });

  it("asks for what it lacks once, and remembers a word that has none", async () => {
    const fetcher = server();
    await new AccentStore(createShelf(), fetcher).keep([word("箸", "はし"), word("女の人", "おんなのひと")]);
    const again = new AccentStore(createShelf(), fetcher);
    expect(again.peek(word("箸", "はし"))).toBeUndefined();
    await again.keep([word("箸", "はし"), word("女の人", "おんなのひと")]);
    expect(again.peek(word("箸", "はし"))).toBe(1);
    expect(again.peek(word("女の人", "おんなのひと"))).toBeNull();
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("asks in batches the server accepts", async () => {
    const fetcher = server();
    await new AccentStore(createShelf(), fetcher).keep(Array.from({ length: BATCH + 5 }, (_, index) => word(`${index}`)));
    expect(fetcher.mock.calls.map(([asked]) => asked.length)).toEqual([BATCH, 5]);
  });

  it("stays quiet offline and asks again later", async () => {
    let online = false;
    const answering = server();
    const store = new AccentStore(createShelf(), vi.fn(async (words) => {
      if (!online) throw new Error("offline");
      return answering(words);
    }));
    await store.keep([word("橋", "はし")]);
    expect(store.peek(word("橋", "はし"))).toBeUndefined();
    online = true;
    await store.keep([word("橋", "はし")]);
    expect(store.peek(word("橋", "はし"))).toBe(2);
  });

  it("keeps nothing from a server with another dataset", async () => {
    const store = new AccentStore(createShelf(), server("kanjium@other"));
    await store.keep([word("箸", "はし")]);
    expect(store.peek(word("箸", "はし"))).toBeUndefined();
  });

  it("asks only about Japanese words read in kana, with no accent of their own", () => {
    expect(accentWord({ language: "ja", headword: "箸", reading: "はし", pos: "noun" })).toEqual(word("箸", "はし"));
    expect(accentWord({ language: "ja-JP", headword: "りんご", reading: "りんご", pos: "noun" })).toEqual(word("りんご"));
    expect(accentWord({ language: "ja", headword: "箸", reading: "はし[2]" })).toBeNull();
    expect(accentWord({ language: "ja", headword: "箸" })).toBeNull();
    expect(accentWord({ language: "zh", headword: "橋", reading: "qiáo" })).toBeNull();
  });
});
