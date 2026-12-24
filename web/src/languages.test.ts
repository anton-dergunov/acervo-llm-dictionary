import { describe, expect, it } from "vitest";
import { speechVariety, automaticFlag, defaultGlossLanguage, flagFor, flagOf, glossLanguagesFor, languageName, mainRegion, newGlossLanguage, varietyOptions } from "./languages";

describe("languages", () => {
  it("draws a region's flag, and a globe for a region wider than a country", () => {
    expect(flagOf("AR")).toBe("🇦🇷");
    expect(flagOf("gb")).toBe("🇬🇧");
    expect(flagOf("419")).toBe("🌐");
    expect(flagOf(null)).toBe("🌐");
  });

  it("knows where a language is most likely spoken, offline", () => {
    expect(mainRegion("es")).toBe("ES");
    expect(mainRegion("zh-Hant")).toBe("TW");
    expect(languageName("zh-Hans")).toBe("Chinese (Simplified)");
  });

  it("shows the owner's own flag, else the variety's, else the language's", () => {
    expect(flagFor({ language: "es", flag: "🏴", region: "AR" })).toBe("🏴");
    expect(flagFor({ language: "es", flag: null, region: "AR" })).toBe("🇦🇷");
    expect(flagFor({ language: "es", flag: null, region: null })).toBe("🇪🇸");
    expect(automaticFlag("fr", null)).toBe("🇫🇷");
  });

  it("translates into English by default, and English into Spanish, for any language", () => {
    expect(["es", "fr", "ru", "zh-Hans", "gsw"].map(defaultGlossLanguage)).toEqual(["en", "en", "en", "en", "en"]);
    expect(["en", "en-GB"].map(defaultGlossLanguage)).toEqual(["es", "es"]);
    expect(glossLanguagesFor(null, "fr")).toEqual(["en"]);
  });

  it("lets a new English vocabulary follow the browser, and no other", () => {
    expect(newGlossLanguage("en", ["en-GB", "pt-BR", "en"])).toBe("pt");
    expect(newGlossLanguage("en", ["en-US", "en"])).toBe("es");
    expect(newGlossLanguage("fr", ["de-DE"])).toBe("en");
  });

  it("names a country's speakers for a clip search, and nobody for a wider variety", () => {
    expect(speechVariety({ region: "MX" }, "es")).toBe("es-MX");
    expect(speechVariety({ region: "TW" }, "zh-Hant")).toBe("zh-Hant-TW");
    expect(speechVariety({ region: "BR" }, "pt-BR")).toBe("pt-BR");
    expect(speechVariety({ region: "419" }, "es")).toBeNull();
    expect(speechVariety({ region: null }, "es")).toBeNull();
    expect(speechVariety(null, "es")).toBeNull();
  });

  it("offers the server's varieties first, then a voice's, then the one already chosen", () => {
    expect(varietyOptions(["MX", "AR"], ["es-US"], "CL").map((option) => option.label))
      .toEqual(["🇲🇽 Mexico", "🇦🇷 Argentina", "🇺🇸 United States", "🇨🇱 Chile"]);
  });
});
