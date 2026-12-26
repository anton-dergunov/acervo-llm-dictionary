/** Which language a search is sent in, and what is kept of its answer. */

import { afterEach, describe, expect, it, vi } from "vitest";

const search = vi.fn(async (..._args: unknown[]) => ({ results: [] as unknown[] }));
const status = vi.fn(async (..._args: unknown[]) => ({ indexed_languages: ["es", "zh"] }));

vi.mock("./api", async () => ({
  ...await vi.importActual<object>("./api"),
  backendSession: { speechHeaders: () => ({}), speechBaseUrl: () => "https://acervo.test/speech" }
}));
vi.mock("@spoken-usage-retrieval/react/client", async () => ({
  ...await vi.importActual<object>("@spoken-usage-retrieval/react/client"),
  createSpeechRetrievalClient: () => ({ search, status })
}));

const { searchClips, speechLabels } = await import("./clips");

afterEach(() => { vi.clearAllMocks(); });

describe("the language a search is sent in", () => {
  it.each([["zh-Hans", "zh"], ["es-MX", "es"], ["zh-Hant", "zh-Hant"], ["pt-BR", "pt-BR"]])(
    "sends %s as %s", async (vocabulary, sent) => {
      await searchClips(vocabulary, "word", null);
      expect(search.mock.lastCall![0]).toMatchObject({ language: sent });
    });

  it("asks nothing first when the tag is only a language", async () => {
    await searchClips("es", "picar", null);
    expect(status).not.toHaveBeenCalled();
    expect(search.mock.lastCall![0]).toMatchObject({ language: "es" });
  });
});

describe("what kind of speech a clip is", () => {
  it("names the variety, then the kind of speech, and whichever there is where one is missing", () => {
    expect(speechLabels({ varieties: ["Mainland China"], speech_style: ["vlog", "slow speech"] })).toBe("Mainland China · vlog, slow speech");
    expect(speechLabels({ varieties: ["Mainland China"], speech_style: [] })).toBe("Mainland China");
    expect(speechLabels({ varieties: null, speech_style: ["vlog"] })).toBe("vlog");
    expect(speechLabels({ varieties: null, speech_style: null })).toBe("");
    expect(speechLabels({})).toBe("");
  });

  it("cuts the kinds of speech where there is little room, and never the varieties", () => {
    const labels = { varieties: ["Spain", "Mexico", "Latin America"], speech_style: ["street interviews", "conversation", "language learning"] };
    expect(speechLabels(labels, 2)).toBe("Spain, Mexico, Latin America · street interviews, conversation");
  });

  it("is carried over from the search", async () => {
    const labels = { varieties: ["Argentina"], speech_style: ["streaming"] };
    search.mockResolvedValueOnce({ results: [{
      segment_id: "seg_one", sentence: "Quiero picar algo.", clip_start: 1.5, clip_end: 3.2, match: { text: "picar" },
      video: { url: "https://www.youtube.com/watch?v=one", title: "Un programa", channel: "LUZU TV", ...labels }
    }] });
    expect(await searchClips("es", "picar", null)).toMatchObject([{ clipRef: "seg_one", videoChannel: "LUZU TV", ...labels }]);
  });
});
