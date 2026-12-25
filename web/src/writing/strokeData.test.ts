import { describe, expect, it } from "vitest";
import { LINE, outlineOf, writableCharacters } from "./strokeData";
import { fixture, japanese } from "./testStrokes";
import { numberPlaces } from "./WritingPad";

describe("a stroke known only by its centre line", () => {
  const line = [{ x: 100, y: 500 }, { x: 400, y: 500 }, { x: 900, y: 500 }];
  /** The half-width at the end of the last piece: the radius of the arc there. */
  const tip = (outline: string) => Number(outline.slice(outline.lastIndexOf("M")).match(/A ([\d.]+)/)![1]);

  it("is as wide at its end when it stops, and thin when it leaves the paper", () => {
    expect(tip(outlineOf(line, "."))).toBe(LINE / 2);
    expect(tip(outlineOf(line, "s"))).toBeLessThan(LINE / 4);
    expect(tip(outlineOf(line, "h"))).toBeLessThan(LINE / 4);
  });

  it("is drawn for a Japanese character, and a Chinese one keeps the shape its data gives", () => {
    expect(japanese("あ").strokes.every((stroke) => stroke.outline.startsWith("M ") && stroke.line === LINE)).toBe(true);
    expect(fixture("人").strokes.every((stroke) => stroke.line === null)).toBe(true);
  });
});

describe("the characters of a word that can be written", () => {
  it.each([
    ["食べる", "ja-JP", ["食", "べ", "る"]], ["コーヒー", "ja", ["コ", "ー", "ヒ", "ー"]], ["人々", "ja", ["人", "々"]],
    ["Tシャツ", "ja", ["シ", "ャ", "ツ"]], ["か\u3099", "ja", ["が"]], ["卡拉OK", "zh-Hans", ["卡", "拉"]],
    ["水", "yue-Hant-HK", []], ["水", "ko-KR", []]
  ])("%s in %s", (word, language, expected) => {
    expect(writableCharacters(word, language)).toEqual(expected);
  });
});

it("stands the numbers of strokes that start together apart", () => {
  const places = numberPlaces(japanese("食").strokes);
  places.forEach((one, index) => places.slice(0, index).forEach((other) =>
    expect(Math.hypot(one!.x - other!.x, one!.y - other!.y)).toBeGreaterThan(68)));
});
