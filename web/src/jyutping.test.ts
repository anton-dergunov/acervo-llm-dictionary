import { describe, expect, it } from "vitest";
import { isCantonese, jyutpingSyllables } from "./jyutping";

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
