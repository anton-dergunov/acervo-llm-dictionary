import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { dictionaryRuns, Quoted, quotedLanguage, quotedRuns } from "./quoted";

const marks = (text: string, language: string | null) => {
  const { container } = render(<p><Quoted text={text} language={language} /></p>);
  expect(container.textContent).toBe(text);
  return [...container.querySelectorAll("[data-quoted]")].map((one) => [one.getAttribute("lang"), one.textContent]);
};

describe("words quoted in a note", () => {
  it("say the word's language, and the note around them does not", () => {
    expect(marks("For a dark room, use 暗い (kurai), not 黒.", "ja")).toEqual([["ja", "暗い"], ["ja", "黒"]]);
    expect(marks("'벽' is the wall of a room; '담' stands outside.", "ko")).toEqual([["ko", "벽"], ["ko", "담"]]);
  });

  it("keep what stands inside a phrase, and leave the note's own marks", () => {
    expect(marks("As in コーヒー、お茶。 · 骨・角", "ja").map(([, text]) => text)).toEqual(["コーヒー、お茶", "骨・角"]);
  });

  it("are cut without losing a letter", () => {
    for (const text of ["", "plain", "直", "直す and 治す", "𠮟る is rare"]) expect(quotedRuns(text).join("")).toBe(text);
    expect(quotedRuns("𠮟る is rare")[1]).toBe("𠮟る");
  });

  it("are marked only for the three languages that share letters, in prose of another", () => {
    expect(quotedLanguage("ja", "en")).toBe("ja");
    expect(quotedLanguage("ko-KR", "ru")).toBe("ko-KR");
    expect(quotedLanguage("zh-Hant", "en")).toBe("zh-Hant");
    expect(quotedLanguage("yue", "en")).toBe("yue");
    expect(quotedLanguage("es", "en")).toBeNull();
    expect(quotedLanguage("ar", "en")).toBeNull();
    // A Japanese note on a Chinese word: the letters do not say whose they are.
    expect(quotedLanguage("zh", "ja")).toBeNull();
    expect(quotedLanguage("ja", "ja")).toBeNull();
    expect(quotedLanguage("", "en")).toBeNull();
    expect(marks("use 暗い", null)).toEqual([]);
  });
});

describe("words quoted in a dictionary", () => {
  const said = (text: string, language: string, history = true, prose = "en") => {
    const runs = dictionaryRuns(text, { prose, language, history });
    expect(runs.map((run) => run.text).join("")).toBe(text);
    return runs.filter((run) => run.language).map((run) => [run.language, run.text]);
  };

  it("are in the language an etymology named last before them", () => {
    expect(said("First attested in 718 CE. Ultimately from Middle Chinese 角 (MC kaewk).", "ja")).toEqual([["zh", "角"]]);
    expect(said("From Middle Chinese 異 (MC yiH). Compare modern Mandarin 異, Cantonese 異.", "ja").map(([one]) => one))
      .toEqual(["zh", "zh", "zh"]);
    expect(said("Sino-Korean word from 連濁, an orthographic borrowing from Japanese 連濁 (rendaku).", "ko"))
      .toEqual([["ko", "連濁"], ["ja", "連濁"]]);
    expect(said("Borrowed from Japanese 三賞.", "en")).toEqual([["ja", "三賞"]]);
  });

  it("are the entry's own again in the next sentence, and where no language is named", () => {
    expect(said("From Middle Chinese 角 (MC kaewk). Compound of 隅 and 石.", "ja")).toEqual([["zh", "角"], ["ja", "隅"], ["ja", "石"]]);
    expect(said("From 漢 (“Han Chinese”) + 字 (“character”).", "ko")).toEqual([["ko", "漢"], ["ko", "字"]]);
    expect(said("Phono-semantic compound: 目 and 丨.", "zh-Hans").map(([one]) => one)).toEqual(["zh-Hans", "zh-Hans"]);
    // An English entry has no such letters of its own, so nothing says whose these are.
    expect(said("The title of the novel (黑暗森林).", "en")).toEqual([]);
  });

  it("are told by their letters, whatever was named", () => {
    expect(said("From Chinese, by way of 韓(かん) (Kan) + 国(こく).", "ja").map(([one]) => one)).toEqual(["ja", "ja", "ja", "ja"]);
    expect(said("Calque of Chinese, compare 북조선(北朝鮮) (Bukjoseon).", "ja")).toEqual([["ko", "북조선"], ["ko", "北朝鮮"]]);
    expect(said("a kind of すし", "en", false)).toEqual([["ja", "すし"]]);
  });

  it("are the entry's own in a definition, which names a language for another reason", () => {
    expect(said("Chinese equivalent of 中納言, a middle counselor", "ja", false)).toEqual([["ja", "中納言"]]);
  });

  it("are left alone in Chinese, Japanese or Korean prose", () => {
    expect(said("なおすの漢字表記。", "ja", false, "ja")).toEqual([]);
  });
});
