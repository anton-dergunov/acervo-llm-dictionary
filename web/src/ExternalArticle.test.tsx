import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ExternalArticle from "./ExternalArticle";
import type { LookupResult } from "./dictionaries";
import { externalEntryOf } from "./externalEntries";
import { runsOf } from "./selectionSpeech";
import { wordAtPoint } from "./tapWord";
import { aimAt, forgetTaps, TAP } from "./testTap";

vi.mock("./dictionaries", () => ({ lookup: vi.fn(async () => []) }));

const kaikki = (id: string, articles: NonNullable<LookupResult["entry"]>["articles"]): LookupResult => ({
  dictionaryId: id, name: id, attribution: "Wiktionary", licence: "CC BY-SA 4.0", origin: "device",
  sourceLang: "fr", targetLang: "en", entry: { dictionaryId: id, word: "livre", tier: "fields", articles }
});

describe("an external article's gender", () => {
  it("is said once in the masthead, and again only where a source says otherwise", () => {
    const entry = externalEntryOf("livre", [
      kaikki("kaikki-fr-en", [{ headword: "livre", posLabel: "noun", genders: ["masculine", "feminine"],
                                senses: [{ definition: "book" }] }]),
      kaikki("kaikki-fr-fr", [{ headword: "livre", posLabel: "noun", genders: ["masculine"],
                                senses: [{ definition: "Assemblage de feuilles." }] }])
    ]);
    const { container } = render(<ExternalArticle entry={entry} onAdd={() => undefined} />);
    const lines = [...container.querySelectorAll("p.gram")].map((line) => line.textContent);
    expect(lines[0]).toBe("noun·masculine / feminine·French·external dictionary");
    expect(lines.slice(1)).toEqual(["masculine"]);
  });
});

describe("a section with several articles", () => {
  const shown = (word: string, articles: Parameters<typeof kaikki>[1]) => {
    const { container } = render(<ExternalArticle entry={externalEntryOf(word, [kaikki("d", articles)])} />);
    return {
      masthead: container.querySelector(".masthead .gram")?.textContent,
      headwords: [...container.querySelectorAll(".ext-headword")].map((line) => line.textContent),
      grammar: [...container.querySelectorAll(".ext-entry .gram")].map((line) => line.textContent),
      transcriptions: [...container.querySelectorAll(".ext-entry .ipa")].map((line) => line.textContent)
    };
  };

  it("says each part of speech, and the headword and a shared transcription only once", () => {
    expect(shown("record", [
      { headword: "record", posLabel: "noun", ipa: "/ˈɹɛkɔːd/", senses: [{ definition: "a disc" }] },
      { headword: "record", posLabel: "name", ipa: "/ˈɹɛkɔːd/", senses: [{ definition: "a town" }] },
      { headword: "record", posLabel: "verb", ipa: "/ɹɪˈkɔːd/", senses: [{ definition: "to write down" }] }
    ])).toEqual({
      masthead: "noun / name / verb·French·external dictionary",
      headwords: [], grammar: ["noun", "name", "verb"], transcriptions: ["/ɹɪˈkɔːd/"]
    });
  });

  it("says the gender with its own part of speech", () => {
    expect(shown("livre", [
      { headword: "livre", posLabel: "noun", genders: ["masculine"], senses: [{ definition: "book" }] },
      { headword: "livre", posLabel: "verb", senses: [{ definition: "inflection of livrer" }] }
    ]).grammar).toEqual(["noun·masculine", "verb"]);
  });

  it("names its articles when a reading tells them apart", () => {
    expect(shown("行", [
      { headword: "行", reading: "hang2", senses: [{ definition: "row" }] },
      { headword: "行", reading: "xing2", senses: [{ definition: "to walk" }] }
    ]).headwords).toEqual(["行háng", "行xíng"]);
  });

  it("says the reading of a source that gives no meaning, and draws no empty list", () => {
    const { headwords } = shown("學生", [{ headword: "學生", language: "yue", reading: "hok6 saang1", senses: [] }]);
    expect(headwords).toEqual(["學生hok6 saang1"]);
    expect(document.querySelector(".ext-senses")).toBeNull();
  });

  it("keeps a Cantonese reading's tone numbers, which are not Pinyin's", () => {
    expect(shown("行", [
      { headword: "行", language: "yue", reading: "hang4", senses: [] },
      { headword: "行", language: "yue", reading: "hong4", senses: [{ definition: "row" }] }
    ]).headwords).toEqual(["行hang4", "行hong4"]);
  });

  it("shows a source's own reading as written, and works one out where it has none", () => {
    const reading = (word: string, article: Record<string, unknown>) => {
      cleanup();
      shown(word, [{ headword: word, senses: [{ definition: "a meaning" }], ...article }]);
      return document.querySelector(".masthead .reading")?.textContent;
    };
    expect(reading("كتاب", { language: "ar", reading: "kitāb, kuttāb" })).toBe("kitāb, kuttāb");
    expect(reading("같이", { language: "ko", reading: "가치" })).toBe("[가치]");
    expect(reading("국물", { language: "ko" })).toBe("[궁물]");
    expect(reading("งาน", { language: "th", ipa: "/ŋaːn˧/" })).toBe("ngaan");
  });
});

describe("what a source says beside the meanings", () => {
  const article = {
    headword: "Haus", posLabel: "noun", language: "de",
    senses: [{ definition: "house" }, { definition: "home", synonyms: ["Zuhause", "Heimat"], antonyms: ["Fremde"] }],
    synonyms: ["Bude (colloquial)"], etymology: ["From Old High German hūs.\nDoublet of House."],
    forms: [{ title: "Cases", columns: ["singular", "plural"], rows: [["nominative", "Haus", "Häuser"], ["dative", "Haus", ""]] }]
  };
  const page = (articles: Parameters<typeof kaikki>[1]) =>
    render(<ExternalArticle entry={externalEntryOf("Haus", [kaikki("d", articles)])} />).container;

  it("puts synonyms and antonyms under their own meaning, and the others under the article", () => {
    const container = page([article]);
    const [first, second] = [...container.querySelectorAll(".ext-senses > li")];
    expect(first.querySelector(".ext-rel")).toBeNull();
    expect([...second.querySelectorAll(".ext-rel")].map((line) => line.textContent))
      .toEqual(["Synonyms Zuhause, Heimat", "Antonyms Fremde"]);
    expect(container.querySelector(".ext-entry > .ext-rel")?.textContent).toBe("Synonyms Bude (colloquial)");
  });

  it("folds the forms and the etymology", () => {
    const folds = [...page([article]).querySelectorAll("details.ext-fold")] as HTMLDetailsElement[];
    expect(folds.map((fold) => [fold.querySelector("summary")?.textContent, fold.open]))
      .toEqual([["Forms", false], ["Etymology", false]]);
    expect([...folds[0].querySelectorAll("tr")].map((line) => [...line.children].map((cell) => cell.textContent)))
      .toEqual([["", "singular", "plural"], ["nominative", "Haus", "Häuser"], ["dative", "Haus", ""]]);
    expect(folds[1].querySelectorAll("p")).toHaveLength(2);
  });

  it("says an origin two articles share once", () => {
    const container = page([article, { ...article, posLabel: "name", forms: undefined }]);
    expect([...container.querySelectorAll("summary")].map((line) => line.textContent)).toEqual(["Forms", "Etymology"]);
  });
});

describe("the language of an entry's text", () => {
  afterEach(forgetTaps);

  const naosu = () => {
    const { container } = render(<ExternalArticle entry={externalEntryOf("直す", [{
      ...kaikki("kaikki-ja-en", [{
        headword: "直す", language: "ja", definitionLang: "en", posLabel: "verb",
        etymology: ["From 直(なお) + す. Compare Mandarin 直 (zhí)."],
        senses: [
          { definition: "to redo; compare 治す", examples: [{ text: "書き直す", textLang: "ja", translation: "to rewrite", translationLang: "en" }] },
          { definition: "to put back", synonyms: ["片付ける", "しまう"] }
        ]
      }]), sourceLang: "ja"
    }])} />);
    return container;
  };

  it("is on every block, and on the words its prose quotes", () => {
    const said = (selector: string) => [...naosu().querySelectorAll(selector)].map((node) => [node.getAttribute("lang"), node.textContent]);
    expect(said("h1, .t, .tr, .ext-rel [lang]")).toEqual([
      ["ja", "直す"], ["ja", "書き直す"], ["en", "to rewrite"], ["ja", "片付ける"], ["ja", "しまう"]
    ]);
    expect(said(".sense-def")).toEqual([["en", "to redo; compare 治す"], ["en", "to put back"]]);
    expect(said("[data-quoted]")).toEqual([["ja", "治す"], ["ja", "直"], ["ja", "なお"], ["ja", "す"], ["zh", "直"]]);
  });

  it("comes from the catalogue where a source does not say it", () => {
    const { container } = render(<ExternalArticle entry={externalEntryOf("casa", [{
      dictionaryId: "o", name: "o", attribution: "a", licence: "l", origin: "online", sourceLang: "*", targetLang: "en",
      articles: [{ headword: "casa", language: "es", senses: [{ definition: "house", examples: [{ text: "mi casa" }] }] }]
    }])} />);
    expect(container.querySelector(".sense-def")).toHaveAttribute("lang", "en");
    expect(container.querySelector(".t")).toHaveAttribute("lang", "es");
  });

  it("lets a tap look up an example or a synonym, and nothing in an English definition", () => {
    const root = naosu();
    const tap = (selector: string, word: string) => {
      aimAt(root.querySelector(selector)!, word);
      return wordAtPoint(TAP, root, "ja")?.sentence.text ?? null;
    };
    expect(tap(".t", "書き直す")).toBe("書き直す");
    expect(tap(".ext-rel", "片付ける")).toBe("片付ける");
    expect(tap(".sense-def", "redo")).toBeNull();
    expect(tap(".sense-def", "治す")).toBeNull();
  });

  it("has a selection read each part in its own language, and nothing of a closed fold", () => {
    const root = naosu();
    const range = document.createRange();
    range.selectNodeContents(root.querySelector(".ext-entry")!);
    const read = () => runsOf(range, root, new Map(), "ja").map((run) => [run.lang, run.text]);
    const shown = [["en", "to redo; compare 治す"], ["ja", "書き直す"], ["en", "to rewrite"], ["en", "to put back"], ["ja", "片付ける"], ["ja", "しまう"]];
    expect(read()).toEqual(shown);
    root.querySelector("details")!.open = true;
    expect(read()).toEqual([...shown, ["en", "From 直(なお) + す. Compare Mandarin 直 (zhí)."]]);
  });
});
