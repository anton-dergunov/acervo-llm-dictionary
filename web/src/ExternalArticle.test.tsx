import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import ExternalArticle from "./ExternalArticle";
import type { LookupResult } from "./dictionaries";
import { externalEntryOf } from "./externalEntries";

vi.mock("./dictionaries", () => ({ lookup: vi.fn(async () => []) }));

const kaikki = (id: string, articles: NonNullable<LookupResult["entry"]>["articles"]): LookupResult => ({
  dictionaryId: id, name: id, attribution: "Wiktionary", licence: "CC BY-SA 4.0", origin: "device",
  sourceLang: "fr", entry: { dictionaryId: id, word: "livre", tier: "fields", articles }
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
});
