import { describe, expect, it } from "vitest";
import { pitchOf, shareMorae, splitAccent } from "./accent";
import { readingOf } from "./computedReading";
import { parseArticle } from "./yaml";

/** High morae in capitals would need another script: `¯` before a high one, `ꜜ` where the pitch falls. */
const drawn = (kana: string, accent: number) =>
  pitchOf(kana, accent)?.map((one) => `${one.high ? "¯" : ""}${one.kana}${one.fall ? "ꜜ" : ""}`).join("") ?? null;

describe("pitch accent", () => {
  it("is high up to the fall, from the second mora unless the first is the one", () => {
    expect(drawn("はし", 1)).toBe("¯はꜜし");
    expect(drawn("はし", 2)).toBe("は¯しꜜ");
    expect(drawn("はし", 0)).toBe("は¯し");
    expect(drawn("たべる", 2)).toBe("た¯べꜜる");
  });

  it("counts っ, ん and ー as morae, and a small kana with the one before it", () => {
    expect(drawn("がっこう", 0)).toBe("が¯っ¯こ¯う");
    expect(drawn("じてんしゃ", 2)).toBe("じ¯てꜜんしゃ");
    expect(drawn("ノート", 1)).toBe("¯ノꜜート");
    expect(pitchOf("きょう", 1)?.map((one) => one.kana)).toEqual(["きょ", "う"]);
    expect(drawn("き", 0)).toBe("き");
  });

  it("is nothing for a fall after a mora the word has not, or for what is not kana", () => {
    expect(pitchOf("はし", 3)).toBeNull();
    expect(pitchOf("hashi", 1)).toBeNull();
    expect(pitchOf("", 0)).toBeNull();
  });

  it("is shared out to the pieces of a word, never cutting a mora", () => {
    const morae = pitchOf("がくせいさん", 3)!;
    expect(shareMorae(morae, ["がくせい", "さん"])?.map((share) => share.length)).toEqual([4, 2]);
    expect(shareMorae(pitchOf("きょう", 1)!, ["き", "ょう"])).toBeNull();
    expect(shareMorae(morae, ["がくせい"])).toBeNull();
  });
});

describe("an accent typed after a reading", () => {
  it("is read however it is typed", () => {
    for (const typed of ["はし[1]", "はし [1]", "はし［１］", "はし1", "はし①"]) {
      expect(splitAccent(typed)).toEqual({ kana: "はし", accent: 1 });
    }
    expect(splitAccent("さくら[0]")).toEqual({ kana: "さくら", accent: 0 });
    expect(splitAccent("はし")).toEqual({ kana: "はし", accent: null });
    expect(splitAccent("")).toEqual({ kana: "", accent: null });
  });

  it("is not part of the reading that is shown", () => {
    expect(readingOf({ language: "ja", headword: "箸", reading: "はし[1]" })).toBe("はし");
    expect(readingOf({ language: "ja", headword: "りんご", reading: "りんご[0]" })).toBeNull();
    expect(readingOf({ language: "zh", headword: "图书", reading: "tu2 shu1" })).toBe("tu2 shu1");
  });

  it("comes through the YAML editor as written", () => {
    const draft = parseArticle(["language: ja", "headword: 箸", "reading: はし[1]", "senses:", "  - definition: chopsticks"].join("\n"));
    expect(draft.reading).toBe("はし[1]");
  });
});
