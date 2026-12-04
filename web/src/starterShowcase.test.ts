import { describe, expect, it } from "vitest";
import { bundleFiles, readBundle } from "./transfer";
import type { BundleLoop, BundleStory } from "./transfer";
import { carryShowcase, starterWord, type Showcase } from "./starterShowcase";
import type { ArticleDraft } from "./yaml";

const story = (words: Array<string | null>): BundleStory => ({
  title: "El perro", titleTranslation: "The dog", emoji: null, typeId: "funny", styleId: "pixar-3d", guidance: null,
  modelId: null, starred: false, archived: false,
  words: words.map((word) => ({ word, sourceText: "perro", forms: [], translationForms: [] })),
  parts: [{
    heading: null, headingTranslation: null, text: "Un perro.", translation: "A dog.", imagePrompt: null,
    picture: "part-1.webp", imageModelId: "m", audioProviderId: null, audioModelId: null, audioVoice: null,
    passages: [{ text: "Un perro.", direction: "", file: "part-1-1.ogg", durationSeconds: 1 }]
  }]
});

const loop = (words: Array<string | null>): BundleLoop => ({
  format: "classic", switches: {}, fallbackFrom: null, styleId: null, seed: 1, engineVersion: null, bedFingerprint: null,
  track: "pan-agua.mp3", durationSeconds: 10, starred: false, archived: false,
  items: words.map((word) => ({
    word, sourceText: "pan", targetText: "bread", emotion: null, startSeconds: 0, sourceRevealSeconds: null,
    targetRevealSeconds: null, endSeconds: 1
  })),
  cues: [], script: null
});

const showcase = (words: Array<string | null>): Showcase => ({
  at: "2026-12-05T00:00:00.000Z",
  stories: [{ name: "el-perro", story: story(words) }],
  loops: [{ name: "pan-agua", loop: loop(words) }]
});

const media = ["stories/el-perro/part-1.webp", "stories/el-perro/part-1-1.ogg", "loops/pan-agua.mp3"];
// The scratch account numbered the two words that share a slug the other way round from the starter.
const account = {
  "scratch/llegar.yaml": { lemma: "llegar", pos: "verb" },
  "scratch/yemek-2.yaml": { lemma: "yemek", pos: "verb" },
  "scratch/yemek.yaml": { lemma: "yemek", pos: "noun" }
};
const starter = [
  starterWord("es", "llegar", { lemma: "llegar", pos: "verb" }),
  starterWord("es", "yemek", { lemma: "yemek", pos: "verb" }),
  starterWord("es", "yemek-2", { lemma: "yemek", pos: "noun" })
];

describe("carrying a showcase into a starter", () => {
  it("finds each word again by what it is, whatever its file was numbered", () => {
    const carried = carryShowcase(showcase(["scratch/yemek-2.yaml", "scratch/yemek.yaml"]), account, starter, "es", media);
    expect(carried.stories[0].story.words.map((word) => word.word)).toEqual(["es/yemek.yaml", "es/yemek-2.yaml"]);
    expect(carried.loops[0].loop.items.map((item) => item.word)).toEqual(["es/yemek.yaml", "es/yemek-2.yaml"]);
  });

  it("puts each file under the starter's directory, in the bundle's own layout", () => {
    const carried = carryShowcase(showcase(["scratch/llegar.yaml"]), account, starter, "es", media);
    expect(carried.stories[0].directory).toBe("es");
    expect(carried.media).toEqual([
      { path: "loops/es/pan-agua.mp3", from: "loops/pan-agua.mp3" },
      { path: "stories/es/el-perro/part-1-1.ogg", from: "stories/el-perro/part-1-1.ogg" },
      { path: "stories/es/el-perro/part-1.webp", from: "stories/el-perro/part-1.webp" }
    ]);
  });

  it("refuses a word the starter does not have, one it has twice, and a file nobody fetched", () => {
    const missing = { ...account, "scratch/zzz.yaml": { lemma: "zzz", pos: "noun" } };
    expect(() => carryShowcase(showcase(["scratch/zzz.yaml"]), missing, starter, "es", media)).toThrow(/0 starter words are zzz/);
    const twice = [...starter, starterWord("es", "llegar-2", { lemma: "llegar", pos: "verb" })];
    expect(() => carryShowcase(showcase(["scratch/llegar.yaml"]), account, twice, "es", media)).toThrow(/2 starter words are llegar/);
    expect(() => carryShowcase(showcase(["scratch/llegar.yaml"]), account, starter, "es", media.filter((file) => !file.startsWith("loops"))))
      .toThrow(/loops\/pan-agua.mp3 was not collected/);
    expect(() => carryShowcase(showcase([null]), account, starter, "es", media)).toThrow(/a word has no file/);
    expect(() => carryShowcase(showcase(["scratch/llegar.yaml"]), account, starter, "es", [...media, "stories/x/part-9.webp"]))
      .toThrow(/belong to no story or loop/);
  });

  it("makes a bundle that reads back with its stories and loops", () => {
    const carried = carryShowcase(showcase(["scratch/llegar.yaml"]), account, starter, "es", media);
    const draft = { id: null, language: "es", headword: "llegar", lemma: "llegar", reading: null, ipa: null, pos: "verb",
      gender: null, register: null, dialect: null, emoji: null, topics: [], status: "active", shortGloss: null,
      primaryGloss: "arrive", emotion: null, notes: [], attestations: [], images: [],
      senses: [{ id: null, order: 0, definition: "to arrive", definitionLang: "en", glosses: [], domain: null, emoji: null,
        examples: [], images: [] }] } as unknown as ArticleDraft;
    const files = bundleFiles({
      exportedAt: "2026-12-05T00:00:00.000Z",
      vocabularies: [{ language: "es", directory: "es", definitionLang: "en", glossLangs: ["en"], notesLang: "en",
        displayName: "Spanish · Everyday words", flag: null, region: null, level: null, learnerNote: null, order: 0 }],
      topics: [], words: [{ directory: "es", name: "llegar", draft }],
      stories: carried.stories, loops: carried.loops
    });
    const plan = readBundle(files);
    expect(plan.problems).toEqual([]);
    expect(plan.stories).toHaveLength(1);
    expect(plan.loops).toHaveLength(1);
    expect(plan.stories[0].story.words[0].word).toBe("es/llegar.yaml");
  });
});
