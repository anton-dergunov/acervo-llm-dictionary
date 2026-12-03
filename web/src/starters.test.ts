import { describe, expect, it } from "vitest";
import catalogue from "../../vocabularies/catalogue.json";
import { starterUrl, startersFor, type Starter } from "./starters";

const starters: Starter[] = catalogue.starters;
const ids = (list: Starter[]) => list.map((starter) => starter.id);

describe("the starters listed in Import", () => {
  it("lists all of them, in the catalogue's order, for someone who keeps no vocabulary", () => {
    const { yours, others } = startersFor(starters, []);
    expect(yours).toEqual([]);
    expect(ids(others)).toEqual(ids(starters));
  });

  it("puts the variety of the vocabulary kept before the language's other starters", () => {
    expect(ids(startersFor(starters, [{ language: "es", region: "ES" }]).yours)).toEqual(["es-ES", "es-MX"]);
    expect(ids(startersFor(starters, [{ language: "es", region: "AR" }]).yours)).toEqual(["es-MX", "es-ES"]);
    expect(ids(startersFor(starters, [{ language: "es", region: null }]).yours)).toEqual(["es-MX", "es-ES"]);
  });

  it("follows the order of the vocabularies kept, each starter once, and leaves the rest after", () => {
    const { yours, others } = startersFor(starters, [
      { language: "zh", region: null }, { language: "es", region: "MX" }, { language: "es", region: "ES" }, { language: "xx", region: null }
    ]);
    expect(ids(yours)).toEqual(["zh-CN", "es-MX", "es-ES"]);
    expect(others).toHaveLength(starters.length - 3);
    expect(others.some((starter) => yours.includes(starter))).toBe(false);
  });

  it("links each to its own asset on the release", () => {
    expect(starterUrl(catalogue.repository, catalogue.tag, "acervo-starter-es-MX.zip"))
      .toBe(`${catalogue.repository}/releases/download/${catalogue.tag}/acervo-starter-es-MX.zip`);
    expect(new Set(starters.map((starter) => starter.file)).size).toBe(starters.length);
  });
});
