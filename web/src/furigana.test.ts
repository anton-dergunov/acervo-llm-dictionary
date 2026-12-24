import { describe, expect, it } from "vitest";
import { furigana } from "./furigana";

const cut = (headword: string, reading: string) =>
  furigana(headword, reading)?.map((run) => run.reading ? `${run.text}(${run.reading})` : run.text).join(" ") ?? null;

describe("furigana", () => {
  it("puts the hiragana over the kanji and leaves the word's own kana bare", () => {
    expect(cut("食べ物", "たべもの")).toBe("食(た) べ 物(もの)");
    expect(cut("お母さん", "おかあさん")).toBe("お 母(かあ) さん");
    expect(cut("時々", "ときどき")).toBe("時々(ときどき)");
  });

  it("reads a run of kanji as one piece", () => {
    expect(cut("学生", "がくせい")).toBe("学生(がくせい)");
    expect(cut("今日", "きょう")).toBe("今日(きょう)");
    expect(cut("一ヶ月", "いっかげつ")).toBe("一ヶ月(いっかげつ)");
  });

  it("finds katakana in a hiragana reading, and a reading typed with spaces", () => {
    expect(cut("消しゴム", "けしごむ")).toBe("消(け) しゴム");
    expect(cut("食べ物", "たべ もの")).toBe("食(た) べ 物(もの)");
  });

  it("is null where there is more than one cut, or none", () => {
    // は may end the first kanji's reading or be the particle between them.
    expect(cut("母は母", "はははは")).toBeNull();
    expect(cut("食べ物", "のみもの")).toBeNull();
    expect(cut("Tシャツ屋", "てぃーしゃつや")).toBeNull();
    expect(cut("聞く", "kiku")).toBeNull();
    expect(cut("すし", "すし")).toBeNull();
  });
});
