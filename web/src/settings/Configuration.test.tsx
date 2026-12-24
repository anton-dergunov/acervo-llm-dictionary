/**
 * Settings ▸ Vocabularies: a language is found by its name and shown by its name and flag, and a
 * vocabulary's variety, level and note are saved with it, through the repository like every other
 * edit of the vocabulary.
 */

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { backendSession, type LanguageEntry } from "../api";
import { repository } from "../repository";
import { testGraph } from "../testGraph";
import { VocabularyEditor } from "./Configuration";
import { search } from "./LanguageSearch";
import { SubPages } from "./testVoices";
import catalogue from "../../../vocabularies/catalogue.json";

const LANGUAGES: LanguageEntry[] = [
  { tag: "en", name: "English", autonym: "English", region: "US", varieties: ["US", "GB"] },
  { tag: "zh-Hans", name: "Chinese (Simplified)", autonym: "中文 (简体)", region: "CN", varieties: ["CN", "SG"] },
  { tag: "zh-Hant", name: "Chinese (Traditional)", autonym: "中文 (繁體)", region: "TW", varieties: ["TW", "HK"] },
  { tag: "es", name: "Spanish", autonym: "español", region: "ES", varieties: ["MX", "AR", "ES", "419"] },
  { tag: "fr", name: "French", autonym: "français", region: "FR", varieties: ["FR", "CA", "BE"] },
  { tag: "ru", name: "Russian", autonym: "русский", region: "RU", varieties: ["RU"] }
];

let saved: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  vi.spyOn(backendSession, "languages").mockResolvedValue({ languages: LANGUAGES });
  vi.spyOn(backendSession, "pronunciationSettings").mockResolvedValue({ orders: { plain: [], expressive: [] } } as never);
  saved = vi.spyOn(repository, "saveVocabulary").mockResolvedValue(undefined as never);
});
afterEach(() => vi.restoreAllMocks());

function editor(snapshot = testGraph(), onImport = () => undefined) {
  render(<SubPages><VocabularyEditor
    snapshot={snapshot as never} onNotify={() => undefined} onChanged={() => undefined} onImport={onImport}
  /></SubPages>);
}

function withSpanish(changes: object) {
  const graph = testGraph();
  return { ...graph, vocabularies: graph.vocabularies.map((entry) => entry.language === "es" ? { ...entry, ...changes } : entry) };
}

describe("Settings ▸ Vocabularies", () => {
  it("shows each vocabulary by name and flag, and its languages by name", () => {
    const graph = testGraph();
    editor({ ...graph, vocabularies: graph.vocabularies.map((entry) =>
      entry.language === "en" ? { ...entry, region: "GB", level: "C1" } : entry) } as never);
    const english = screen.getByRole("button", { name: /🇬🇧\s+English/ });
    expect(english).toHaveTextContent("🇬🇧 English");
    expect(english).toHaveTextContent("United Kingdom · C1 · translated into Russian");
    expect(screen.getByRole("button", { name: /🇪🇸\s+Spanish/ })).toHaveTextContent("translated into English");
  });

  it("offers the language's varieties with their flags, and the flag follows the one chosen", async () => {
    editor();
    fireEvent.click(screen.getByRole("button", { name: /Spanish/ }));
    const variety = await screen.findByRole("combobox", { name: "Variety" });
    // What the server derived from CLDR, in its order: nothing about Spanish is written here.
    await waitFor(() => expect([...variety.querySelectorAll("option")].map((option) => option.textContent))
      .toEqual(["None", "🇲🇽 Mexico", "🇦🇷 Argentina", "🇪🇸 Spain", "🌐 Latin America"]));
    expect(screen.getByRole("textbox", { name: "Flag" })).toHaveAttribute("placeholder", "🇪🇸");
    fireEvent.change(variety, { target: { value: "AR" } });
    expect(screen.getByRole("textbox", { name: "Flag" })).toHaveAttribute("placeholder", "🇦🇷");
    // Names, never tags, for the languages it is written in.
    expect(screen.getByRole("button", { name: /Senses defined in/ })).toHaveTextContent("🇦🇷 Spanish");
    expect(screen.getByRole("button", { name: /Translated into/ })).toHaveTextContent("🇺🇸 English");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saved).toHaveBeenCalledWith(
      expect.objectContaining({ language: "es", region: "AR", flag: null }), "vocabes00000001"));
  });

  it("keeps a flag pasted over the automatic one, until the variety changes", async () => {
    editor(withSpanish({ flag: "🏴" }) as never);
    fireEvent.click(screen.getByRole("button", { name: /Spanish/ }));
    const flag = await screen.findByRole("textbox", { name: "Flag" });
    expect(flag).toHaveValue("🏴");
    fireEvent.change(flag, { target: { value: "🇨🇴" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saved).toHaveBeenLastCalledWith(expect.objectContaining({ flag: "🇨🇴", region: null }), expect.any(String)));

    fireEvent.click(screen.getByRole("button", { name: /Spanish/ }));
    fireEvent.change(await screen.findByRole("combobox", { name: "Variety" }), { target: { value: "MX" } });
    expect(screen.getByRole("textbox", { name: "Flag" })).toHaveValue("");
  });

  it("saves a level and what the learner says about themselves", async () => {
    editor();
    fireEvent.click(screen.getByRole("button", { name: /Spanish/ }));
    fireEvent.change(await screen.findByRole("combobox", { name: "Level" }), { target: { value: "B1" } });
    fireEvent.change(screen.getByRole("textbox", { name: "About you" }), { target: { value: "  Off to Argentina in March.  " } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saved).toHaveBeenCalledWith(
      expect.objectContaining({ level: "B1", learnerNote: "Off to Argentina in March." }), "vocabes00000001"));
  });

  it("chooses the gloss languages by name, in order, never leaving none", async () => {
    editor();
    fireEvent.click(screen.getByRole("button", { name: /Spanish/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Translated into/ }));
    expect(screen.getByRole("button", { name: "Remove English" })).toBeDisabled();
    fireEvent.change(screen.getByRole("searchbox", { name: /Add a language/ }), { target: { value: "русс" } });
    fireEvent.click(await screen.findByRole("button", { name: /Russian/ }));
    fireEvent.click(screen.getByRole("button", { name: "Move Russian up" }));
    expect(screen.getByRole("button", { name: "Remove English" })).toBeEnabled();
  });

  it("adds a language found by its name, opening it filled in rather than saving it at once", async () => {
    editor();
    fireEvent.click(screen.getByRole("button", { name: "Add a vocabulary…" }));
    const box = await screen.findByRole("searchbox", { name: "Find a language" });
    fireEvent.change(box, { target: { value: "fran" } });
    fireEvent.click(await screen.findByRole("button", { name: /French/ }));
    expect(await screen.findByRole("heading", { name: "New vocabulary" })).toBeInTheDocument();
    expect(screen.getByText("🇫🇷 French · français")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Flag" })).toHaveAttribute("placeholder", "🇫🇷");
    expect(screen.getByRole("textbox", { name: "Name" })).toHaveValue("French");
    expect(saved).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Add vocabulary" }));
    // Translated into English whatever the owner's others are, and defined in the language itself.
    await waitFor(() => expect(saved).toHaveBeenCalledWith(expect.objectContaining({
      language: "fr", definitionLang: "fr", glossLangs: ["en"], notesLang: "en", flag: null,
      region: null, level: null, learnerNote: null, displayName: "French", order: 2
    }), undefined));
  });

  it("translates a new English vocabulary into the browser's language", async () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["en-GB", "fr-FR"]);
    editor();
    fireEvent.click(screen.getByRole("button", { name: "Add a vocabulary…" }));
    fireEvent.change(await screen.findByRole("searchbox"), { target: { value: "engl" } });
    fireEvent.click(await screen.findByRole("button", { name: /English/ }));
    // Its own name for itself is the same word, so it is said once.
    expect((await screen.findByText("Language")).closest(".pref-row")).toHaveTextContent(/^Language🇺🇸 English$/);
    expect(screen.getByRole("button", { name: /Translated into/ })).toHaveTextContent("🇫🇷 French");
    expect(screen.getByRole("button", { name: /Notes written in/ })).toHaveTextContent("🇫🇷 French");
  });

  it("names the language apart from the name, under the flag of the vocabulary being edited", async () => {
    // The one already kept is Argentina's, which says nothing about a Mexican one beside it.
    editor(withSpanish({ region: "AR" }) as never);
    fireEvent.click(screen.getByRole("button", { name: "Add a vocabulary…" }));
    fireEvent.change(await screen.findByRole("searchbox"), { target: { value: "span" } });
    fireEvent.click(await screen.findByRole("button", { name: /Spanish/ }));
    const defined = () => screen.getByRole("button", { name: /Senses defined in/ });
    expect(await screen.findByText("🇪🇸 Spanish · español")).toBeInTheDocument();
    expect(defined()).toHaveTextContent("🇪🇸 Spanish");
    fireEvent.change(screen.getByRole("combobox", { name: "Variety" }), { target: { value: "MX" } });
    expect(screen.getByText("🇲🇽 Spanish · español")).toBeInTheDocument();
    expect(defined()).toHaveTextContent("🇲🇽 Spanish");
    fireEvent.change(screen.getByRole("textbox", { name: "Name" }), { target: { value: "Class words" } });
    expect(screen.getByText("🇲🇽 Spanish · español")).toBeInTheDocument();
  });

  it("offers a variety only a voice is declared for, whichever variety's list the voice is in", async () => {
    const voice = { name: "es-PR-Neural", label: null, gender: null, note: null, locale: "es-PR", match: "near" };
    vi.spyOn(backendSession, "pronunciationSettings").mockResolvedValue({
      orders: { plain: [{ voices: { "es-AR": [voice], "en-GB": [{ ...voice, locale: "en-ZA" }] } }], expressive: [] }
    } as never);
    editor(withSpanish({ region: "AR" }) as never);
    fireEvent.click(screen.getByRole("button", { name: /Spanish/ }));
    const variety = await screen.findByRole("combobox", { name: "Variety" });
    await waitFor(() => expect(variety).toHaveTextContent("Puerto Rico"));
    expect(variety).not.toHaveTextContent("South Africa");
  });

  it("names the language on a kept vocabulary's page too", async () => {
    editor(withSpanish({ displayName: "Class words", region: "AR" }) as never);
    fireEvent.click(screen.getByRole("button", { name: /Class words/ }));
    expect(await screen.findByRole("heading", { name: "Class words" })).toBeInTheDocument();
    expect(await screen.findByText("🇦🇷 Spanish · español")).toBeInTheDocument();
  });

  it("finds a language by a word of either of its names, and takes a tag it does not list", () => {
    expect(search(LANGUAGES, "trad")[0].tag).toBe("zh-Hant");
    expect(search(LANGUAGES, "Espa")[0].tag).toBe("es");
    expect(search(LANGUAGES, "fr")[0].tag).toBe("fr");
    expect(search(LANGUAGES, "gsw")[0]).toEqual(expect.objectContaining({ tag: "gsw", name: "Swiss German" }));
    expect(search(LANGUAGES, "xx-nothing")).toEqual([]);
  });

  it("finds a language once by its three-letter code, and only where a word of its name begins", () => {
    expect(search(LANGUAGES, "eng").map((entry) => entry.tag)).toEqual(["en"]);
    expect(search(LANGUAGES, "rus").map((entry) => entry.tag)).toEqual(["ru"]);
    expect(search(LANGUAGES, "zho").map((entry) => entry.tag)).toEqual(["zh-Hans", "zh-Hant"]);
    expect(search(LANGUAGES, "GSW")[0].tag).toBe("gsw");
    // Inside a word is not a match: "eng" is in "Tiếng Việt", "anc" in "français".
    expect(search([...LANGUAGES, { tag: "vi", name: "Vietnamese", autonym: "Tiếng Việt", region: "VN", varieties: [] }], "eng")
      .map((entry) => entry.tag)).toEqual(["en"]);
    expect(search(LANGUAGES, "anc")).toEqual([]);
  });

  it("offers a language already kept again, and wants a name of its own for the second vocabulary", async () => {
    editor();
    fireEvent.click(screen.getByRole("button", { name: "Add a vocabulary…" }));
    fireEvent.change(await screen.findByRole("searchbox", { name: "Find a language" }), { target: { value: "span" } });
    const spanish = await screen.findByRole("button", { name: /Spanish/ });
    expect(spanish).toBeEnabled();
    expect(spanish).toHaveTextContent("You have 1");
    fireEvent.click(spanish);

    // Named like the one already kept, which nothing else would tell apart from it.
    const name = await screen.findByRole("textbox", { name: "Name" });
    expect(name).toHaveValue("Spanish");
    expect(name).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("status")).toHaveTextContent("You already have a vocabulary called Spanish. Give this one a name of its own.");
    expect(screen.getByRole("button", { name: "Add vocabulary" })).toBeDisabled();

    fireEvent.change(name, { target: { value: "Spanish · Everyday words" } });
    expect(screen.queryByRole("status")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Add vocabulary" }));
    await waitFor(() => expect(saved).toHaveBeenCalledWith(expect.objectContaining({
      language: "es", displayName: "Spanish · Everyday words"
    }), undefined));
  });

  it("finds one language for the start of its name", async () => {
    editor();
    fireEvent.click(screen.getByRole("button", { name: "Add a vocabulary…" }));
    fireEvent.change(await screen.findByRole("searchbox"), { target: { value: "russ" } });
    const list = (await screen.findByRole("button", { name: /Russian/ })).closest("section")!;
    expect(within(list).getAllByRole("button")).toHaveLength(1);
  });
});

describe("Settings ▸ Vocabularies ▸ Starter vocabularies", () => {
  it("lists every starter, each a link to its zip, to someone who keeps no vocabulary", () => {
    editor({ ...testGraph(), vocabularies: [] } as never);
    const list = within(screen.getByRole("region", { name: "Starter vocabularies" }));
    const links = list.getAllByRole("link");
    expect(links).toHaveLength(catalogue.starters.length);
    expect(links[0]).toHaveAttribute("href",
      `${catalogue.repository}/releases/download/${catalogue.tag}/${catalogue.starters[0].file}`);
    expect(list.queryByRole("button", { name: /More languages/ })).toBeNull();
  });

  it("puts the starters of the languages kept first and the rest behind More languages", () => {
    // The test graph keeps Spanish, then English, neither naming a variety.
    editor();
    const list = within(screen.getByRole("region", { name: "Starter vocabularies" }));
    expect(list.getAllByRole("link").map((link) => link.textContent)).toEqual([
      expect.stringContaining("Spanish (Mexico)"), expect.stringContaining("Spanish (Spain)"), expect.stringContaining("English (US)")
    ]);
    fireEvent.click(list.getByRole("button", { name: /More languages/ }));
    expect(list.getAllByRole("link")).toHaveLength(catalogue.starters.length);
  });

  it("sends a downloaded starter to the import", () => {
    const onImport = vi.fn();
    editor(testGraph(), onImport);
    fireEvent.click(screen.getByRole("button", { name: "Import a downloaded starter…" }));
    expect(onImport).toHaveBeenCalledOnce();
  });
});
