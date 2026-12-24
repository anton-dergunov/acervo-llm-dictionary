import { describe, expect, it } from "vitest";
import { STRESS_MARK, stressedVowels } from "./stress";

/** The headword with its marks written in, which the interface never does to the text itself. */
const marked = (headword: string, ipa: string | string[] | null, language = "ru") => {
  const at = new Set(stressedVowels(headword, Array.isArray(ipa) ? ipa : [ipa], language));
  return [...headword].map((letter, index) => letter + (at.has(index) ? STRESS_MARK : "")).join("");
};

describe("stressedVowels", () => {
  it("marks the vowel the transcription stresses", () => {
    expect(marked("молоко", "/məɫɐˈko/")).toBe("молоко́");
    expect(marked("билет", "[bʲiˈlʲet]")).toBe("биле́т");
    expect(marked("Англия", "/ˈanɡlʲɪjə/")).toBe("А́нглия");
  });

  it("tells one spelling's two words apart, and marks neither where both are meant", () => {
    expect(marked("замок", "/ˈzamək/")).toBe("за́мок");
    expect(marked("замок", "/zɐˈmok/")).toBe("замо́к");
    expect(marked("замок", ["[ˈzamək]", "[zɐˈmok]"])).toBe("замок");
    expect(marked("молоко", ["[məɫɐˈko]", "[mɐɫɐˈkɔ]"])).toBe("молоко́");
  });

  it("goes word by word through a phrase, and leaves a word of one vowel alone", () => {
    expect(marked("домашнее задание", "/dɐˈmaʂnʲɪjə zɐˈdanʲɪjə/")).toBe("дома́шнее зада́ние");
    expect(marked("двоюродный брат", "/dvɐˈjurədnɨj ˈbrat/")).toBe("двою́родный брат");
    expect(marked("за границей", "/zə ɡrɐˈnʲit͡sɨj/")).toBe("за грани́цей");
  });

  it("does not count a vowel letter that is a glide", () => {
    expect(marked("маленький", "/ˈmalʲɪnʲkʲɪɪ̯/")).toBe("ма́ленький");
  });

  it("draws nothing it cannot be sure of", () => {
    // ё says it itself; no stress, two stresses, another count of vowels or words; no transcription.
    expect(marked("жёлтый", "/ˈʐoɫtɨj/")).toBe("жёлтый");
    expect(marked("молоко", "/məɫɐko/")).toBe("молоко");
    expect(marked("молоко", "/ˈməɫɐˈko/")).toBe("молоко");
    expect(marked("молоко", "/mɫɐˈko/")).toBe("молоко");
    expect(marked("потому что", "/pətɐˈmuʂtə/")).toBe("потому что");
    expect(marked("молоко", null)).toBe("молоко");
    expect(marked("молоко́", "/məɫɐˈko/")).toBe("молоко́");
  });

  it("serves Ukrainian, and no language whose spelling is not being completed", () => {
    expect(marked("українська", "/ʊkrɐˈjinʲsʲkɐ/", "uk")).toBe("украї́нська");
    expect(marked("дякую", "/ˈdʲakʊjʊ/", "uk")).toBe("дя́кую");
    expect(marked("вчора", "/ˈu̯t͡ʃɔrɐ/", "uk")).toBe("вчо́ра");
    expect(marked("мляко", "/ˈmlʲakɔ/", "bg")).toBe("мляко");
  });
});
