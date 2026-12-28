import { describe, expect, it } from "vitest";
import type { ClipGrowth, GrowthDay } from "../api";
import { growthWords, lastTrouble, lastWords, nightWords } from "./clipGrowth";

const night = (over: Partial<GrowthDay> = {}): GrowthDay => ({
  day: "2026-12-28", added: 200, total: 772, byLanguage: {}, refused: false, failed: [], exhausted: [], error: null, ...over
});
const growth = (over: Partial<ClipGrowth> = {}): ClipGrowth => ({
  nightlyVideos: 200, videosPerLanguage: 1500, today: "2026-12-28", days: [night()],
  last: { at: new Date(2026, 11, 28, 2, 25).toISOString(), added: 200, refused: false, failed: false }, ...over
});

describe("how long it still grows", () => {
  /* The corpus on 28 December 2026: 572 videos in six of nineteen languages. */
  const real = [["es", 325], ["en", 142], ["zh", 88], ["ar", 11], ["de", 3], ["ru", 3]].map(
    ([language, videos]) => ({ language: String(language), videos: Number(videos) }));
  const nineteen = [...real, ...Array.from({ length: 13 }, (_, index) => ({ language: `x${index}`, videos: 0 }))];

  it("shares a night between the languages below their number", () => {
    expect(growthWords(nineteen, 200, 1500)).toBe("About 11 per language each night; 1,500 in about 140 nights.");
    // Spanish has its 300, so eighteen share.
    expect(growthWords(nineteen, 90, 300)).toBe("About 5 per language each night; 300 in about 60 nights.");
    expect(growthWords(nineteen, 10, 1500)).toContain("Less than 1 per language");
  });

  it("says when there is nothing left to add, and counts one night as one", () => {
    expect(growthWords([{ language: "es", videos: 500 }], 200, 500)).toBe("Every language has its 500 videos, so nothing more is added.");
    expect(growthWords([{ language: "es", videos: 499 }], 200, 500)).toMatch(/about 1 night\.$/);
  });
});

describe("the last update in words", () => {
  it.each([
    [growth(), "Last night: 200 new videos"],
    [growth({ last: { at: new Date(2026, 11, 28, 17).toISOString(), added: 1, refused: false, failed: false } }), "Today: 1 new video"],
    [growth({ today: "2026-12-29", days: [night(), night({ day: "2026-12-29", added: null })] }), "Yesterday: 200 new videos"],
    [growth({ today: "2026-12-31" }), "28 Dec: 200 new videos"],
    [growth({ last: null, days: [night({ added: null })] }), "No update yet"]
  ])("%#", (given, words) => { expect(lastWords(given)).toBe(words); });

  it("adds nothing when all went well", () => { expect(lastTrouble(growth())).toBeUndefined(); });
});

it("says of a night everything that stopped it", () => {
  expect(nightWords(night({ added: 0, total: null, failed: ["es", "ar"], exhausted: ["nl"], error: "The new videos could not be indexed." }))).toEqual({
    head: "Monday 28 December: 0 new videos",
    body: "Nothing could be fetched for Arabic, Spanish. No more videos in the channels of Dutch. The new videos could not be indexed."
  });
});
