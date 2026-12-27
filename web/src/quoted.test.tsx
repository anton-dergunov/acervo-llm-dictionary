import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Quoted, quotedLanguage, quotedRuns } from "./quoted";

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
