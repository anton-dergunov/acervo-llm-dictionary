import { IDBFactory } from "fake-indexeddb";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { backendSession } from "./api";
import {
  ANY_LANGUAGE,
  catalogue,
  groupedByLanguage,
  hydrateGlosses,
  install,
  installed,
  forgetCachedLookups,
  fetchForms,
  findForms,
  isEnabled,
  lookup,
  offeredFor,
  primaryLanguage,
  searchDictionaries,
  serverIsHere,
  setEnabled,
  uninstall
} from "./dictionaries";
import { mergeHits } from "./externalEntries";
import { createDictionaryStore, storageReport } from "./dictionaryStore";
import sample from "./testFixtures/sampleDictionary.json";
import starters from "../../vocabularies/catalogue.json";

const bytes = (name: "dict" | "idx") =>
  Uint8Array.from(atob(sample[name]), (character) => character.charCodeAt(0));

/**
 * Answers artifact requests out of the committed fixture, so an install exercises the real download
 * path — streamed body, three files, one store write — without a server.
 */
function serveArtifacts(options: { missing?: string[]; formsFor?: string[] } = {}) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((async (url: string) => {
    const name = String(url).split("/").pop()!;
    const [id, extension] = [name.replace(/\.[a-z]+$/, ""), name.split(".").pop()!];
    if (options.missing?.includes(id)) return { ok: false, status: 404 } as Response;
    const body = extension === "json"
      ? new TextEncoder().encode(JSON.stringify({ ...sample.metadata, id, formsFor: options.formsFor }))
      : bytes(extension as "dict" | "idx");
    return {
      ok: true,
      status: 200,
      headers: new Headers({ "Content-Length": String(body.length) }),
      blob: async () => new Blob([body]),
      text: async () => new TextDecoder().decode(body),
      body: {
        getReader: () => {
          let done = false;
          return {
            read: async () => (done ? { done: true, value: undefined }
                                    : ((done = true), { done: false, value: body }))
          };
        }
      }
    } as unknown as Response;
  }) as typeof fetch);
}

describe("the shipped catalogue", () => {
  it("carries real breadth rather than a token few rows", () => {
    expect(catalogue.length).toBeGreaterThan(40);
    const languages = new Set(catalogue.map((entry) => primaryLanguage(entry.sourceLang)));
    expect(languages.size).toBeGreaterThan(8);
  });

  it("says who wrote every dictionary and under what licence", () => {
    // The obligation attaches to displaying the content, so it has to travel with every row.
    for (const entry of catalogue) {
      expect(entry.licence, entry.id).toBeTruthy();
      expect(entry.attribution, entry.id).toBeTruthy();
      expect(entry.url, entry.id).toMatch(/^https:\/\//);
    }
  });

  it("has no duplicate ids", () => {
    expect(new Set(catalogue.map((entry) => entry.id)).size).toBe(catalogue.length);
  });

  it("groups a language's scripts together and sorts the any-language sources last", () => {
    const groups = groupedByLanguage(catalogue);
    const chinese = groups.find(([code]) => code === "zh");
    // zh, zh-Hans and zh-Hant are one language to a reader, not three headings.
    expect(new Set(chinese?.[1].map((entry) => entry.sourceLang)).size).toBeGreaterThan(1);
    expect(groups[groups.length - 1][0]).toBe(ANY_LANGUAGE);
  });
});

describe("which dictionaries are switched on here", () => {
  beforeEach(() => localStorage.clear());

  it("has everything on until someone switches it off", () => {
    // The other way round was a bug with a long fuse: an online source can never be "installed",
    // so nothing ever added it to a set of switched-on ids, and pressing ⏎ quietly found nothing
    // to ask after the interface had just offered to look the word up online.
    expect(isEnabled("cc-cedict")).toBe(true);
    expect(isEnabled("freedictionaryapi")).toBe(true);
    setEnabled("cc-cedict", false);
    expect(isEnabled("cc-cedict")).toBe(false);
    expect(isEnabled("freedictionaryapi")).toBe(true);
    setEnabled("cc-cedict", true);
    expect(isEnabled("cc-cedict")).toBe(true);
  });

  it("survives storage that refuses to answer", () => {
    const getItem = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("denied"); });
    try {
      // Storage that will not answer must not silently switch every dictionary off.
      expect(isEnabled("cc-cedict")).toBe(true);
    } finally {
      getItem.mockRestore();
    }
  });
});

describe("storing a dictionary on this device", () => {
  beforeEach(async () => {
    Object.defineProperty(globalThis, "indexedDB", { configurable: true, value: new IDBFactory() });
    localStorage.clear();
    forgetCachedLookups();
    for (const record of await installed()) await uninstall(record.id);
    await backendSession.logout();
    await backendSession.restore();
    vi.spyOn(backendSession, "dictionaryFileUrl").mockImplementation(
      (id, extension) => `https://acervo.example.com/api/acervo/dictionaries/${id}.${extension}`);
    vi.spyOn(backendSession, "dictionaryHeaders").mockReturnValue({ Authorization: "Bearer t" });
  });

  afterEach(() => vi.restoreAllMocks());

  it("downloads the three files and reports progress while it does", async () => {
    serveArtifacts();
    const stages: string[] = [];
    const record = await install("sample", (progress) => stages.push(progress.stage));
    expect(record.metadata.id).toBe("sample");
    expect(record.bytes).toBe(bytes("dict").length + bytes("idx").length);
    expect(stages).toContain("index");
    expect(stages).toContain("payloads");
    expect(stages).toContain("saving");
  });

  it("switches the dictionary on once it is stored", async () => {
    serveArtifacts();
    await install("sample");
    expect(isEnabled("sample")).toBe(true);
  });

  it("says plainly when the server does not have it", async () => {
    serveArtifacts({ missing: ["sample"] });
    await expect(install("sample")).rejects.toThrow(/is not on your server/);
    expect(await installed()).toHaveLength(0);
  });

  it("leaves every other dictionary alone when one cannot be stored", async () => {
    serveArtifacts();
    await install("sample");
    serveArtifacts({ missing: ["other"] });
    await expect(install("other")).rejects.toThrow();
    expect((await installed()).map((row) => row.id)).toEqual(["sample"]);
  });

  it("frees the space when a dictionary is removed, and touches nothing else", async () => {
    serveArtifacts();
    await install("sample");
    expect(await installed()).toHaveLength(1);
    await uninstall("sample");
    expect(await installed()).toHaveLength(0);
  });
});

describe("looking a word up", () => {
  beforeEach(async () => {
    Object.defineProperty(globalThis, "indexedDB", { configurable: true, value: new IDBFactory() });
    localStorage.clear();
    forgetCachedLookups();
    for (const record of await installed()) await uninstall(record.id);
    vi.spyOn(backendSession, "dictionaryFileUrl").mockImplementation(
      (id, extension) => `https://acervo.example.com/api/acervo/dictionaries/${id}.${extension}`);
    vi.spyOn(backendSession, "dictionaryHeaders").mockReturnValue({});
  });

  afterEach(() => vi.restoreAllMocks());

  it("answers from this device, and says that is where the answer came from", async () => {
    serveArtifacts();
    await install("sample");
    vi.spyOn(backendSession, "listDictionaries").mockRejectedValue(new Error("offline"));

    const results = await lookup("picar", "es");
    expect(results).toHaveLength(1);
    expect(results[0].origin).toBe("device");
    expect(results[0].entry?.articles?.[0].ipa).toBe("/piˈkaɾ/");
    // The obligation follows the entry, not just the settings row.
    expect(results[0].licence).toBeTruthy();
  });

  it("keeps working with the server unreachable", async () => {
    serveArtifacts();
    await install("sample");
    vi.spyOn(backendSession, "listDictionaries").mockRejectedValue(new Error("offline"));
    setEnabled("cc-cedict", true);   // enabled, not stored here, server down: silently unavailable

    const results = await lookup("picar", "es");
    expect(results.map((result) => result.dictionaryId)).toEqual(["sample"]);
  });

  it("returns nothing at all for a word no enabled dictionary holds", async () => {
    serveArtifacts();
    await install("sample");
    vi.spyOn(backendSession, "listDictionaries").mockRejectedValue(new Error("offline"));
    expect(await lookup("zzzznotaword", "es")).toEqual([]);
  });

  it("ignores dictionaries that are switched off", async () => {
    serveArtifacts();
    await install("sample");
    setEnabled("sample", false);
    vi.spyOn(backendSession, "listDictionaries").mockRejectedValue(new Error("offline"));
    expect(await lookup("picar", "es")).toEqual([]);
  });

  it("asks an online source through the server, never the browser", async () => {
    setEnabled("freedictionaryapi", true);
    const online = vi.spyOn(backendSession, "lookupOnlineDictionary").mockResolvedValue({
      source: "freedictionaryapi", word: "picar",
      entries: [{ headword: "picar", posLabel: "verb", senses: [{ definition: "to itch" }] }]
    });
    const results = await lookup("picar", "es");
    expect(online).toHaveBeenCalledWith("freedictionaryapi", "picar", "es");
    expect(results[0].origin).toBe("online");
    expect(results[0].articles?.[0].senses[0].definition).toBe("to itch");
  });

  it("gives a search row's meaning the language it is written in", async () => {
    serveArtifacts();
    await install("sample");
    vi.spyOn(backendSession, "listDictionaries").mockRejectedValue(new Error("offline"));
    const { hits } = await searchDictionaries("picar", { language: "es", tiers: ["device"] });
    const [row] = await hydrateGlosses(mergeHits("picar", hits), "es");
    expect(row.gloss).not.toBe("");
    // The entry says it itself, and is asked before the catalogue: `sample` is catalogued as written in English.
    expect(row.glossLang).toBe("es");
  });

  it("gives an online row the language of its source, which the answer does not say", async () => {
    setEnabled("freedictionaryapi", true);
    vi.spyOn(backendSession, "lookupOnlineDictionary").mockImplementation(async (source, word) => ({ source, word,
      entries: source === "freedictionaryapi" ? [{ headword: word, posLabel: "noun", senses: [{ definition: "a corner" }] }] : [] }));
    const { hits } = await searchDictionaries("角", { language: "ja", tiers: ["online"] });
    expect(hits).toEqual([expect.objectContaining({ gloss: "a corner", glossLang: "en" })]);
  });

  it("asks an online source for the unvowelled spelling only once the written one answers nothing", async () => {
    setEnabled("freedictionaryapi", true);
    const online = vi.spyOn(backendSession, "lookupOnlineDictionary").mockImplementation(
      async (source, word) => ({ source, word,
        entries: word === "كتاب" ? [{ headword: word, posLabel: "noun", senses: [{ definition: "book" }] }] : [] }));
    const results = await lookup("كِتَاب", "ar");
    const asked = online.mock.calls.filter(([source]) => source === "freedictionaryapi");
    expect(asked.map(([, word]) => word)).toEqual(["كِتَاب", "كتاب"]);
    expect(results[0].articles?.[0].senses[0].definition).toBe("book");
  });

  it("does not let one failing dictionary silence the others", async () => {
    serveArtifacts();
    await install("sample");
    setEnabled("freedictionaryapi", true);
    vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [] });
    vi.spyOn(backendSession, "lookupOnlineDictionary").mockRejectedValue(new Error("upstream down"));

    const results = await lookup("picar", "es");
    expect(results.map((result) => result.dictionaryId)).toEqual(["sample"]);
  });

  it("uses a dictionary the shipped catalogue does not name", async () => {
    // The catalogue is a starting list, not an allow-list: a server can compile something nobody
    // wrote a row for, and an installed artifact describes itself.
    serveArtifacts();
    await install("sample");
    vi.spyOn(backendSession, "listDictionaries").mockRejectedValue(new Error("offline"));
    expect(catalogue.some((entry) => entry.id === "sample")).toBe(false);
    expect((await lookup("picar", "es")).map((result) => result.dictionaryId)).toEqual(["sample"]);
  });

  it("only consults dictionaries for the language being read", async () => {
    serveArtifacts();
    await install("sample");
    vi.spyOn(backendSession, "listDictionaries").mockRejectedValue(new Error("offline"));
    expect(await lookup("picar", "ja")).toEqual([]);
  });
});

describe("a word's forms", () => {
  const picar = { headword: "picar", lemma: "picar", language: "es-AR", pos: "verb" };
  const onServer = (overrides = {}) => vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [{
    ...sample.metadata, id: "kaikki-es-en", tier: "fields", formsFor: ["verb"],
    blobBytes: bytes("dict").length, indexBytes: bytes("idx").length, ...overrides
  }] });
  const onDevice = async (formsFor?: string[]) => {
    serveArtifacts({ formsFor });
    await install("sample");
  };
  /** Byte ranges of the fixture, as the server answers them. */
  const serveRanges = () => vi.spyOn(globalThis, "fetch").mockImplementation((async (url: string, init: RequestInit) => {
    const [from, to] = /bytes=(\d+)-(\d+)/.exec((init.headers as Record<string, string>).Range)!.slice(1).map(Number);
    const part = bytes(url.endsWith(".idx") ? "idx" : "dict").slice(from, to + 1);
    return { ok: true, status: 206, arrayBuffer: async () => part.buffer };
  }) as unknown as typeof fetch);

  beforeEach(async () => {
    Object.defineProperty(globalThis, "indexedDB", { configurable: true, value: new IDBFactory() });
    localStorage.clear();
    forgetCachedLookups();
    for (const record of await installed()) await uninstall(record.id);
    vi.spyOn(backendSession, "dictionaryFileUrl").mockImplementation((id, extension) => `https://x.example.com/${id}.${extension}`);
    vi.spyOn(backendSession, "dictionaryHeaders").mockReturnValue({});
    vi.spyOn(backendSession, "listDictionaries").mockRejectedValue(new Error("offline"));
  });
  afterEach(() => vi.restoreAllMocks());

  it("come from this device without the server, for the word's own part of speech", async () => {
    await onDevice(["verb"]);
    const answer = await findForms({ ...picar, headword: "picar algo" });
    expect(answer.state === "found" && answer.forms.tables.map((table) => table.title)).toEqual(["Key forms", "Indicative"]);
    expect(await findForms({ ...picar, pos: "noun" })).toEqual({ state: "none" });
    expect(await findForms({ ...picar, headword: "sobre", lemma: "sobre" })).toEqual({ state: "none" });
  });

  it("are not looked for in a dictionary compiled before it had any", async () => {
    await onDevice();
    expect(await findForms(picar)).toEqual({ state: "none" });
  });

  it("are read from the server only when asked for", async () => {
    onServer();
    const read = serveRanges();
    expect(await findForms(picar)).toEqual({ state: "ask" });
    expect(read).not.toHaveBeenCalled();
    expect((await fetchForms(picar))?.tables[1].rows[1]).toEqual(["tú", "picas", "pica"]);
    expect(await fetchForms({ ...picar, headword: "nada", lemma: "nada" })).toBeNull();
  });

  it("tell a dictionary that cannot be read from one with nothing to say", async () => {
    onServer();
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("offline"));
    await expect(fetchForms(picar)).rejects.toThrow();
    onServer({ formsFor: ["noun"] });
    forgetCachedLookups();
    expect(await findForms(picar)).toEqual({ state: "none" });
  });

  it("ask the server for its list once for many words", async () => {
    const asked = onServer();
    await findForms(picar);
    await findForms({ ...picar, language: "es" });
    expect(asked).toHaveBeenCalledTimes(1);
  });
});

describe("reporting storage", () => {
  afterEach(() => vi.restoreAllMocks());

  it("says what it does not know rather than guessing", async () => {
    const report = await storageReport();
    expect(report.usedBytes === null || typeof report.usedBytes === "number").toBe(true);
    expect(typeof report.persisted).toBe("boolean");
  });

  it("falls back to a memory store where IndexedDB is unavailable", async () => {
    Object.defineProperty(globalThis, "indexedDB", { configurable: true, value: undefined });
    const store = createDictionaryStore();
    await store.save({ id: "x", metadata: sample.metadata as never,
                       blob: new Blob([bytes("dict")]), index: new Blob([bytes("idx")]) });
    expect((await store.list()).map((row) => row.id)).toEqual(["x"]);
    await store.clear();
    expect(await store.list()).toEqual([]);
  });
});

describe("what is offered for a vocabulary's language", () => {
  const kept = (language: string, definitionLang: string, ...glossLangs: string[]) => ({ language, definitionLang, glossLangs });
  const held = (sourceLang: string, tier: "fields" | "html" = "fields") => ({ id: "one", sourceLang, tier }) as never;
  const ids = (...given: Parameters<typeof offeredFor>) => offeredFor(...given).map((entry) => entry.id);

  it("is those written in a language the person reads, the fullest first", () => {
    expect(ids([kept("es", "es", "en")], [])).toEqual(["kaikki-es-en", "kaikki-es-es"]);
    expect(ids([kept("es", "en", "ru")], [])).toEqual(["kaikki-es-en", "kaikki-es-ru"]);
    expect(ids([kept("en", "es", "es")], [])).toEqual(["kaikki-en-en"]);
    expect(ids([kept("yue", "en", "en")], [])).toEqual(["cc-canto", "cc-canto-readings"]);
  });

  it("covers every language a starter comes in", () => {
    for (const { language, definitionLang } of starters.starters) {
      expect(ids([kept(language, definitionLang, definitionLang)], []), language).not.toHaveLength(0);
    }
  });

  it("is nothing once the server has one that can check a word, and an html one cannot", () => {
    expect(ids([kept("es", "es", "en")], [held("es")])).toEqual([]);
    expect(ids([kept("es", "es", "en")], [held("es", "html")])).not.toHaveLength(0);
  });
});

describe("whether the server is on this computer", () => {
  afterEach(() => vi.restoreAllMocks());

  it.each([["http://127.0.0.1:27704", true], ["https://acervo.example.com", false], [undefined, false]])("%s: %s", (baseUrl, here) => {
    vi.spyOn(backendSession, "current").mockReturnValue(baseUrl ? { baseUrl } as never : null);
    expect(serverIsHere()).toBe(here);
  });
});
