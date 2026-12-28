/** Which language a search is sent in, and what is kept of its answer. */

import { afterEach, describe, expect, it, vi } from "vitest";

const search = vi.fn(async (..._args: unknown[]) => ({ results: [] as unknown[] }));
const clip = vi.fn();
const clipAt = vi.fn();
const status = vi.fn(async (..._args: unknown[]) => ({ indexed_languages: ["es", "zh"] }));

vi.mock("./api", async () => ({
  ...await vi.importActual<object>("./api"),
  backendSession: { speechHeaders: () => ({}), speechBaseUrl: () => "https://acervo.test/speech" }
}));
vi.mock("@spoken-usage-retrieval/react/client", async () => ({
  ...await vi.importActual<object>("@spoken-usage-retrieval/react/client"),
  createSpeechRetrievalClient: () => ({ search, status, clip, clipAt })
}));

const { clipFor, matchIn, searchClips, speechLabels, SpeechRetrievalApiError } = await import("./clips");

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

const stored = {
  videoRef: "https://www.youtube.com/watch?v=one", videoTitle: null, videoChannel: null, videoStart: 15, videoEnd: 20,
  clipRef: "seg_old", text: "Pica la cebolla, y luego pica el ajo.", translation: null, translationLang: null, matchedForm: "pica"
};
const refused = (status: number) => new SpeechRetrievalApiError(new Response(null, { status }), {});

describe("opening a stored clip", () => {
  it("is asked for by its id, and by nothing else while the corpus knows it", async () => {
    clip.mockResolvedValueOnce({ segment_id: "seg_old" });
    expect((await clipFor(stored)).clip).toEqual({ segment_id: "seg_old" });
    expect(clipAt).not.toHaveBeenCalled();
  });

  it("is found by its place and its sentence when the corpus cuts it differently now", async () => {
    clip.mockRejectedValueOnce(refused(404));
    clipAt.mockResolvedValueOnce({ segment_id: "cut_one" });
    expect(await clipFor(stored)).toEqual({ clip: { segment_id: "cut_one" }, stored, unreachable: false });
    expect(clipAt.mock.lastCall![0]).toMatchObject({ videoUrl: stored.videoRef, start: 15, end: 20, text: stored.text });
  });

  it("is gone when neither finds it, and unreachable when the corpus does not answer", async () => {
    clip.mockRejectedValueOnce(refused(404));
    clipAt.mockRejectedValueOnce(refused(404));
    expect(await clipFor(stored)).toMatchObject({ clip: null, unreachable: false });
    clip.mockRejectedValueOnce(refused(404));
    clipAt.mockRejectedValueOnce(refused(503));
    expect(await clipFor(stored)).toMatchObject({ clip: null, unreachable: true });
    clip.mockRejectedValueOnce(new TypeError("offline"));
    expect(await clipFor(stored)).toMatchObject({ clip: null, unreachable: true });
  });
});

describe("the word marked in a clip", () => {
  const marked = (shown?: string) => { const span = matchIn(stored, shown); return span && [span.text, span.char_start]; };

  it("is where the stored sentence has it", () => {
    expect(marked()).toEqual(["pica", 25]);
  });

  it("is the nearest one in a text worded a little differently, whatever its case", () => {
    expect(marked("Bueno, pica la cebolla y luego pica el ajo.")).toEqual(["pica", 31]);
    expect(marked("Y luego PICA el ajo.")).toEqual(["PICA", 8]);
  });

  it("is nowhere when the text no longer says it", () => {
    expect(marked("Corta la cebolla.")).toBeUndefined();
  });
});
