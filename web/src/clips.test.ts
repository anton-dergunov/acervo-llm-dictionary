/** Which language a search is sent in: the corpus's own tag for the vocabulary's. */

import { afterEach, describe, expect, it, vi } from "vitest";

const search = vi.fn(async (..._args: unknown[]) => ({ results: [] }));
const status = vi.fn(async (..._args: unknown[]) => ({ indexed_languages: ["es", "zh"] }));

vi.mock("./api", async () => ({
  ...await vi.importActual<object>("./api"),
  backendSession: { speechHeaders: () => ({}), speechBaseUrl: () => "https://acervo.test/speech" }
}));
vi.mock("@spoken-usage-retrieval/react/client", async () => ({
  ...await vi.importActual<object>("@spoken-usage-retrieval/react/client"),
  createSpeechRetrievalClient: () => ({ search, status })
}));

const { searchClips } = await import("./clips");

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
