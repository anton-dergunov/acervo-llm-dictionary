import { describe, expect, it } from "vitest";
import measuresText from "./measureWords.json?raw";
import partsText from "./parts.json?raw";
import { indexMeasures, measuresIn, partsIn, type MeasuresTable, type PartsTable } from "./tables";

const parts = JSON.parse(partsText) as PartsTable;
const measures = indexMeasures(JSON.parse(measuresText) as MeasuresTable);
const noun = (headword: string, reading: string | null, language = "zh-Hans", pos = "noun") =>
  measuresIn(measures, { headword, reading, language, pos } as Parameters<typeof measuresIn>[1])
    .map((word) => `${word.character} ${word.reading}`);

describe("a character's parts", () => {
  it("name each part's role, meaning and strokes", () => {
    const [woman, horse] = partsIn(parts, "妈")!.parts;
    expect(woman).toMatchObject({ character: "女", role: "meaning", reading: "nǚ", strokes: [0, 1, 2] });
    expect(horse).toMatchObject({ character: "马", role: "sound", reading: "mǎ", strokes: [3, 4, 5] });
  });

  it("says a repeated part once", () => {
    expect(partsIn(parts, "林")!.parts).toEqual([expect.objectContaining({ character: "木", times: 2, strokes: [0, 1, 2, 3, 4, 5, 6, 7] })]);
  });

  it("knows nothing of what is not in the table", () => {
    expect(partsIn(parts, "A")).toBeNull();
    expect(partsIn(parts, "constructor")).toBeNull();
  });
});

describe("a noun's measure words", () => {
  it("are looked up by word and reading, three at most", () => {
    expect(noun("书", "shū")).toEqual(["本 běn", "册 cè", "部 bù"]);
    expect(noun("书", "shu1")).toEqual(noun("书", "shū"));
    expect(noun("书", "shù")).toEqual([]);
  });

  it("take a neutral tone for any", () => {
    expect(noun("朋友", "péng you")).toEqual(noun("朋友", "péngyǒu"));
    expect(noun("朋友", "péng you")).not.toEqual([]);
  });

  it("are written in the word's own script", () => {
    expect(noun("椅子", "yǐzi")[0]).toBe("把 bǎ");
    expect(noun("狗", "gǒu", "zh-Hans")[0]).toBe("只 zhī");
    expect(noun("狗", "gǒu", "zh-Hant")[0]).toBe("隻 zhī");
    expect(noun("書", "shū", "zh-Hant")[1]).toBe("冊 cè");
  });

  it("belong to Mandarin nouns alone", () => {
    expect(noun("带", "dài", "zh-Hans", "verb")).toEqual([]);
    expect(noun("狗", "gau2", "yue-Hant")).toEqual([]);
    expect(noun("自由泳课", "zìyóuyǒngkè")).toEqual([]);
  });
});
