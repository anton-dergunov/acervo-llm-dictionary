import { describe, expect, it } from "vitest";
import type { LookupResult } from "./dictionaries";
import {
  EXTERNAL_ROW_LIMIT, externalEntryOf, glossOf, mergeHits, referenceTextOf, type RawHit
} from "./externalEntries";
import fixtures from "./testFixtures/dictionaryHtml.json";

const hit = (word: string, dictionaryId: string, origin: RawHit["origin"], gloss?: string, glossLang?: string): RawHit =>
  ({ word, dictionaryId, name: dictionaryId, origin, gloss, glossLang });

describe("mergeHits", () => {
  it("collapses one word held by several dictionaries into one row", () => {
    const rows = mergeHits("casa", [
      hit("casa", "kaikki-es-es", "device"),
      hit("casa", "wikdict-es-en", "device"),
      hit("casa", "freedictionaryapi", "online")
    ]);
    expect(rows).toHaveLength(1);
    expect(rows[0].sources.map((source) => source.dictionaryId))
      .toEqual(["kaikki-es-es", "wikdict-es-en", "freedictionaryapi"]);
  });

  it("puts the word actually typed first, however it sorts", () => {
    const rows = mergeHits("casa", [
      hit("casaca", "a", "device"), hit("casal", "a", "device"), hit("casa", "a", "device")
    ]);
    expect(rows.map((row) => row.word)).toEqual(["casa", "casal", "casaca"]);
  });

  it("counts the unvowelled spelling of an Arabic word as the word typed", () => {
    const rows = mergeHits("كِتَاب", [hit("كتا", "a", "device"), hit("كتاب", "a", "device")]);
    expect(rows.map((row) => row.word)).toEqual(["كتاب", "كتا"]);
  });

  it("prefers the nearest source for the plate and lists sources nearest first", () => {
    const rows = mergeHits("casa", [
      hit("casa", "online-one", "online"),
      hit("casa", "server-one", "server"),
      hit("casa", "device-one", "device")
    ]);
    expect(rows[0].origin).toBe("device");
    expect(rows[0].sources.map((source) => source.origin)).toEqual(["device", "server", "online"]);
  });

  it("treats a difference of case or accent as one word", () => {
    const rows = mergeHits("casa", [hit("Casa", "a", "device"), hit("casa", "b", "device")]);
    expect(rows).toHaveLength(1);
    expect(rows[0].sources).toHaveLength(2);
  });

  it("keeps the first gloss offered, so the list does not flicker as slower sources land", () => {
    const rows = mergeHits("casa", [
      hit("casa", "a", "device", "house"), hit("casa", "b", "online", "dwelling")
    ]);
    expect(rows[0].gloss).toBe("house");
  });

  it("takes a gloss and its language from one source", () => {
    const later = mergeHits("casa", [hit("casa", "a", "device"), hit("casa", "b", "online", "dwelling", "en")]);
    expect(later[0]).toMatchObject({ gloss: "dwelling", glossLang: "en" });
    const unsaid = mergeHits("casa", [hit("casa", "a", "device", "house"), hit("casa", "b", "online", "dwelling", "en")]);
    expect(unsaid[0]).toMatchObject({ gloss: "house", glossLang: null });
  });

  it("sorts by UTF-8 bytes, the order the index is built in", () => {
    // JavaScript's own string comparison is over UTF-16 code units, which disagrees above the BMP.
    const rows = mergeHits("", [hit("\u{20000}", "a", "device"), hit("Ａ", "a", "device")]);
    expect(rows.map((row) => row.word)).toEqual(["Ａ", "\u{20000}"]);
  });
});

describe("glossOf", () => {
  const ES = { word: "es", prose: "en" };
  const YUE = { word: "yue", prose: "en" };

  it("says the reading of a word whose dictionary gives no meaning", () => {
    expect(glossOf({
      dictionaryId: "cc-canto-readings", word: "學生", tier: "fields",
      articles: [{ headword: "學生", language: "yue", reading: "hok6 saang1", senses: [] }]
    }, YUE)).toEqual({ gloss: "hok6 saang1", glossLang: null });
  });

  it("joins the first few definitions of a mapped entry", () => {
    expect(glossOf({
      dictionaryId: "a", word: "picar", tier: "fields",
      articles: [{ headword: "picar", senses: [
        { definition: "to itch" }, { definition: "to chop" }, { definition: "to sting" },
        { definition: "to pique" }] }]
    }, ES).gloss).toBe("to itch; to chop; to sting");
  });

  it("reads an html entry's blocks as separate meanings, not as one run-on", () => {
    // `textContent` gave `nounbrothelwhorehouselupanar`: the structure is the only thing separating
    // one meaning from the next, so a gloss has to be built block by block.
    expect(glossOf({
      dictionaryId: "a", word: "casa de lenocinio", tier: "html",
      html: "<h1>casa de lenocinio</h1><ol><li><div><div>noun</div><ol>"
          + "<li><div>brothel</div></li><li><div>whorehouse</div></li></ol></div></li></ol>"
    }, ES).gloss).toBe("brothel; whorehouse");
  });

  it("leaves out what is said about the word rather than what it means", () => {
    const { gloss } = glossOf({
      dictionaryId: "a", word: "casadero", tier: "html",
      html: "<h1>casadero</h1><ol><li><div><div>adjective</div>"
          + "<ol><li>Que tiene edad de casarse.<div>at marriageable age</div></li></ol></div></li></ol>"
    }, ES);
    expect(gloss).not.toContain("adjective");
    expect(gloss).toContain("Que tiene edad de casarse.");
    expect(gloss).toContain("at marriageable age");
  });

  const real = (dictionaryId: string, word: string, languages: Parameters<typeof glossOf>[1]) => {
    const { html } = fixtures.entries.find((entry) => entry.dictionaryId === dictionaryId && entry.word === word)!;
    return glossOf({ dictionaryId, word, tier: "html", html }, languages);
  };

  it("says what a mapped entry's definitions are in, by the closest source that says it", () => {
    const lang = (senses: { definition: string; definitionLang?: string }[], definitionLang?: string) => glossOf({
      dictionaryId: "a", word: "角", tier: "fields", articles: [{ headword: "角", definitionLang, senses }]
    }, { word: "ja", prose: "en" }).glossLang;
    expect(lang([{ definition: "a corner" }])).toBe("en");
    expect(lang([{ definition: "かど" }], "ja")).toBe("ja");
    expect(lang([{ definition: "угол", definitionLang: "ru" }], "ja")).toBe("ru");
    expect(lang([{ definition: "угол", definitionLang: "ru" }, { definition: "a corner" }])).toBeNull();
    // Only the definitions on the line count.
    expect(lang([{ definition: "one" }, { definition: "two" }, { definition: "three" }, { definition: "угол", definitionLang: "ru" }]))
      .toBe("en");
  });

  it("says what a rendered entry's line is in, and nothing for a line in two languages", () => {
    expect(real("ecdict-en-zh", "house", { word: "en", prose: "zh-Hans" }).glossLang).toBe("zh-Hans");
    expect(glossOf({ dictionaryId: "a", word: "casa", tier: "html",
      html: "<h1>casa</h1><ol><li><div><div>noun</div><ol><li><div>house</div></li><li><div>home</div></li></ol></div></li></ol>"
    }, ES)).toEqual({ gloss: "house; home", glossLang: "en" });
    expect(real("wikdict-es-en", "picar", ES).glossLang).toBeNull();
    expect(real("wikdict-de-en", "bärenstark", { word: "de", prose: "en" })).toEqual({
      gloss: "von großer körperlicher Stärke; husky", glossLang: null
    });
  });

  it("leaves out the transcriptions an entry opens with, and keeps a meaning in brackets", () => {
    const EN = { word: "en", prose: "es" };
    expect(real("wikdict-en-es", "corner", EN).gloss).toMatch(/^baseball: first or third base; esquina; /);
    expect(real("wikdict-en-es", "in fact", EN)).toEqual({ gloss: "de hecho", glossLang: "es" });
    expect(glossOf({ dictionaryId: "a", word: "x", tier: "html", html: "<ol><li><div>[anticuado]<div>old</div></div></li></ol>" }, ES).gloss)
      .toBe("[anticuado]; old");
  });

  it("leaves out folds, and the sentences that only use the word", () => {
    const { gloss, glossLang } = real("wty-es-en", "picar", ES);
    expect(gloss).toContain("to sting");
    expect(gloss).not.toContain("mucho");
    expect(glossLang).toBe("en");
  });
});

describe("EXTERNAL_ROW_LIMIT", () => {
  it("is small enough that every row shown can be given a meaning", () => {
    // Each row costs a lookup in the dictionary holding it — several range requests when that
    // dictionary is on the server. `casa` across seven dictionaries merges to thirty-four rows, and
    // rows that cannot be described render as em-dashes, which reads as a search that found nothing.
    expect(EXTERNAL_ROW_LIMIT).toBeLessThanOrEqual(15);
    expect(EXTERNAL_ROW_LIMIT).toBeGreaterThanOrEqual(8);
  });
});

describe("externalEntryOf", () => {
  const fields: LookupResult = {
    dictionaryId: "kaikki-es-es", name: "Wiktionary (es→es)", attribution: "Wiktionary. CC BY-SA 4.0.",
    licence: "CC BY-SA 4.0", origin: "device", sourceLang: "es", targetLang: "en",
    entry: { dictionaryId: "kaikki-es-es", word: "picar", tier: "fields", articles: [{
      headword: "picar", ipa: "[piˈkaɾ]", posLabel: "verb", language: "es",
      senses: [{ definition: "Cortar en pedazos muy pequeños.",
                 examples: [{ text: "Picar cebollas.", translation: "To chop onions." }] }]
    }] }
  };
  const online: LookupResult = {
    dictionaryId: "freedictionaryapi", name: "Free Dictionary API", attribution: "freedictionaryapi.com",
    licence: "CC BY-SA 4.0", origin: "online", sourceLang: "es", targetLang: "en",
    articles: [{ headword: "picar", posLabel: "verb", senses: [{ definition: "to itch" }] }]
  };

  it("orders sections by how near the source is", () => {
    const entry = externalEntryOf("picar", [online, fields]);
    expect(entry.sections.map((section) => section.origin)).toEqual(["device", "online"]);
  });

  it("leads with a mapped section over a restyled one from the same place", () => {
    const markup: LookupResult = {
      dictionaryId: "wikdict-es-en", name: "WikDict (es→en)", attribution: "WikDict",
      licence: "CC BY-SA 4.0", origin: "device", sourceLang: "es", targetLang: "en",
      entry: { dictionaryId: "wikdict-es-en", word: "picar", tier: "html", html: "<p>puncture</p>" }
    };
    // Alphabetically WikDict would come first; the mapped entry is the one that reads like an
    // Acervo article, so it leads regardless.
    const entry = externalEntryOf("picar", [markup, fields]);
    expect(entry.sections.map((section) => section.tier)).toEqual(["fields", "html"]);
  });

  it("takes each masthead fact from the first source that knows it", () => {
    const entry = externalEntryOf("picar", [fields, online]);
    expect(entry.ipa).toBe("[piˈkaɾ]");
    expect(entry.posLabel).toBe("verb");
    expect(entry.language).toBe("es");
  });

  it("names every part of speech of the first source that has any", () => {
    const article = (posLabel: string) => ({ headword: "ask", posLabel, senses: [{ definition: posLabel }] });
    const held = (id: string, poses: string[]): LookupResult => ({
      ...fields, dictionaryId: id, name: id,
      entry: { dictionaryId: id, word: "ask", tier: "fields", articles: poses.map(article) }
    });
    expect(externalEntryOf("ask", [held("a", ["verb", "noun", "verb"]), held("b", ["name"])]).posLabel)
      .toBe("verb / noun");
    expect(externalEntryOf("ask", [online, held("a", [])]).posLabel).toBe("verb");
  });

  it("renders an online answer through the same shape as a stored one", () => {
    const entry = externalEntryOf("picar", [online]);
    expect(entry.sections[0].articles[0].senses[0].definition).toBe("to itch");
    expect(entry.sections[0].tier).toBe("fields");
  });

  it("sanitises an html section on the way in, not at the point of rendering", () => {
    const entry = externalEntryOf("casa", [{
      dictionaryId: "wikdict-es-en", name: "WikDict", attribution: "WikDict", licence: "CC BY-SA 4.0",
      origin: "device", sourceLang: "es", targetLang: "en",
      entry: { dictionaryId: "wikdict-es-en", word: "casa", tier: "html",
               html: '<h1>casa</h1><script>steal()</script><ol><li>Vivienda.</li></ol>' }
    }]);
    expect(entry.sections[0].html).not.toContain("script");
    expect(entry.sections[0].html).toContain("Vivienda");
  });
});

describe("synonyms", () => {
  const entry = (articles: NonNullable<Parameters<typeof externalEntryOf>[1][number]["entry"]>["articles"]) =>
    externalEntryOf("malo", [{ dictionaryId: "d", name: "D", origin: "device", attribution: "a", licence: "l", sourceLang: "es", targetLang: "en",
                               entry: { dictionaryId: "d", word: "malo", tier: "fields", articles } }]);

  it("are kept from both copies of a meaning given twice", () => {
    const [article] = entry([{ headword: "malo", senses: [
      { definition: "bad", synonyms: ["[[ruin]]"] }, { definition: "bad", synonyms: ["ruin", "vil"], antonyms: ["bueno"] }] }])
      .sections[0].articles;
    expect(article.senses).toHaveLength(1);
    expect(article.senses[0]).toMatchObject({ synonyms: ["ruin", "vil"], antonyms: ["bueno"] });
  });

  it("leave an etymology its letters and not the tone dots no font has", () => {
    const [article] = entry([{ headword: "먹다", senses: [], etymology: ["As Middle Korean 먹다\u302E."] }]).sections[0].articles;
    expect(article.etymology).toEqual(["As Middle Korean 먹다."]);
  });

  it("go to a conversation, and what is folded does not", () => {
    const text = referenceTextOf(entry([{ headword: "malo", senses: [{ definition: "bad", synonyms: ["vil"] }], antonyms: ["bueno"],
      etymology: ["From Latin malus."], forms: [{ title: "Key forms", rows: [["plural", "malos"]] }] }]));
    expect(text).toContain("   Synonyms: vil\nAntonyms: bueno");
    expect(text).not.toMatch(/Latin|malos/);
  });
});

describe("referenceTextOf", () => {
  it("carries what was on screen, not a richer thing the reader never saw", () => {
    const text = referenceTextOf(externalEntryOf("picar", [{
      dictionaryId: "kaikki-es-es", name: "Wiktionary (es→es)", attribution: "Wiktionary",
      licence: "CC BY-SA 4.0", origin: "device", sourceLang: "es", targetLang: "en",
      entry: { dictionaryId: "kaikki-es-es", word: "picar", tier: "fields", articles: [{
        headword: "picar", posLabel: "verb",
        senses: [{ definition: "Cortar en pedazos muy pequeños.",
                   examples: [{ text: "Picar cebollas.", translation: "To chop onions." }] }]
      }] }
    }]));
    expect(text).toContain("## Wiktionary (es→es)");
    expect(text).toContain("1. Cortar en pedazos muy pequeños.");
    expect(text).toContain("Picar cebollas. — To chop onions.");
    expect(text).not.toContain("<");
  });

  it("names a noun's genders, so a grounded article is told them", () => {
    const text = referenceTextOf(externalEntryOf("livre", [{
      dictionaryId: "kaikki-fr-en", name: "Wiktionary (fr→en)", attribution: "Wiktionary",
      licence: "CC BY-SA 4.0", origin: "device", sourceLang: "fr", targetLang: "en",
      entry: { dictionaryId: "kaikki-fr-en", word: "livre", tier: "fields", articles: [{
        headword: "livre", posLabel: "noun", genders: ["masculine", "feminine"],
        senses: [{ definition: "book" }, { definition: "pound" }]
      }] }
    }]));
    expect(text).toContain("livre · noun · masculine / feminine");
  });
});

describe("the masthead's gender", () => {
  it("comes from the first source that gives one", () => {
    const entry = externalEntryOf("asco", [{
      dictionaryId: "kaikki-es-en", name: "Wiktionary", attribution: "Wiktionary",
      licence: "CC BY-SA 4.0", origin: "device", sourceLang: "es", targetLang: "en",
      entry: { dictionaryId: "kaikki-es-en", word: "asco", tier: "fields", articles: [{
        headword: "asco", posLabel: "noun", genders: ["masculine"], senses: [{ definition: "disgust" }]
      }] }
    }]);
    expect(entry.gender).toBe("masculine");
  });
});
