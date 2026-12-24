import { describe, expect, it } from "vitest";
import { alignJyutping, isCantonese, jyutpingSearchForms, jyutpingSyllables } from "./jyutping";

describe("isCantonese", () => {
  it("is Cantonese's own tag, and no other Chinese one", () => {
    expect(["yue", "yue-Hant", "zh-yue"].every(isCantonese)).toBe(true);
    expect(["zh", "zh-Hant-TW", "cmn", "es"].some(isCantonese)).toBe(false);
  });
});

describe("jyutpingSyllables", () => {
  it("takes the tone number off each syllable", () => {
    expect(jyutpingSyllables("hok6 saang1")).toEqual([{ letters: "hok", tone: "6" }, { letters: "saang", tone: "1" }]);
  });

  it("leaves alone what is not Jyutping throughout", () => {
    expect(["hok saang", "xué shēng", "hok6 saang7", ""].map(jyutpingSyllables)).toEqual([null, null, null, null]);
  });
});

describe("alignJyutping", () => {
  const pairs = (headword: string, reading: string) =>
    alignJyutping(headword, jyutpingSyllables(reading)!)?.map((one) => one.character + one.syllable.letters) ?? null;

  it("gives each character its syllable, and nothing where they do not pair", () => {
    expect(pairs("學生", "hok6 saang1")).toEqual(["學hok", "生saang"]);
    expect(pairs("學生", "hok6")).toBeNull();
    expect(pairs("T恤", "ti1 seot1")).toBeNull();
  });
});

describe("jyutpingSearchForms", () => {
  it("is the reading without its tones and without its spaces", () => {
    expect(jyutpingSearchForms("hok6 saang1")).toEqual(["hok saang", "hoksaang", "hok6saang1"]);
    expect(jyutpingSearchForms("hohk sāang")).toEqual([]);
  });
});
