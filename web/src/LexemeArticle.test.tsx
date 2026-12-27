import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import LexemeArticle, { hiddenGender, looseAttestations, quietTitle, type MarkSlot, type PictureSlot } from "./LexemeArticle";
import measuresText from "./characters/measureWords.json?raw";
import kanjiText from "./characters/kanji.json?raw";
import partsText from "./characters/parts.json?raw";
import { accentStore } from "./accentStore";
import { backendSession } from "./api";
import { fetchForms, findForms } from "./dictionaries";
import { play } from "./pronunciation";
import { loadMeasureWords } from "./characters/tables";
import { LookUpContext, type LookUpServices } from "./LookUpSheet";
import { articleFor, wordsWithCharacter } from "./selectors";
import { testGraph } from "./testGraph";
import { aimAt, forgetTaps, TAP } from "./testTap";

/* The bytes come from an authenticated route; what the article does with them is what is tested. */
vi.mock("./media", () => ({
  acquire: vi.fn(async () => "blob:picture"),
  release: vi.fn()
}));
vi.mock("./dictionaries", () => ({
  lookup: vi.fn(async () => []), findForms: vi.fn(async () => ({ state: "none" })), fetchForms: vi.fn(async () => null)
}));
/* What a press does with the audio is `pronunciation.test.ts`'s business; here, what it asks for. */
vi.mock("./pronunciation", async (importOriginal) => ({
  ...await importOriginal<typeof import("./pronunciation")>(),
  play: vi.fn(async () => ({ voice: "es-ES-Wavenet-F", stored: true })),
  playRuns: vi.fn(async () => undefined)
}));

const picar = () => articleFor(testGraph(), "lexemepicar0001")!;
const pictures = (): PictureSlot => ({ open: vi.fn(), retry: vi.fn(), busy: () => false });
/** Whether some paragraph reads exactly this, however emphasis has split it across elements. */
const reads = (text: string, root: ParentNode = document) =>
  [...root.querySelectorAll("p")].some((paragraph) => paragraph.textContent === text);

afterEach(() => { vi.clearAllMocks(); forgetTaps(); });

describe("Japanese words quoted in English", () => {
  const naosu = () => {
    const graph = structuredClone(testGraph());
    const article = structuredClone(articleFor(graph, "lexemepicar0001")!);
    article.lexeme.language = "ja";
    article.lexeme.notes = ["Not 治す, which is for illnesses."];
    article.notesLang = "en";
    article.senses[0].sense.definition = "To mend; as 直して in a request.";
    article.senses[0].sense.definitionLang = "en";
    return article;
  };
  const quoted = (root: ParentNode, selector: string) =>
    [...root.querySelectorAll(`${selector} [data-quoted]`)].map((one) => [one.getAttribute("lang"), one.textContent]);

  it("say they are Japanese in a note and in a definition, on the page and on the cards", () => {
    const page = render(<LexemeArticle article={naosu()} onNotify={() => undefined} />);
    expect(quoted(page.container, ".notes")).toEqual([["ja", "治す"]]);
    expect(quoted(page.container, ".sense-def")).toEqual([["ja", "直して"]]);
    page.unmount();
    const cards = render(<LexemeArticle article={naosu()} view="cards" onNotify={() => undefined} />);
    expect(quoted(cards.container, ".notes")).toEqual([["ja", "治す"]]);
    expect(quoted(cards.container, ".card-def")[0]).toEqual(["ja", "直して"]);
  });

  it("still say it in the words a proposal changes", () => {
    const words = [{ at: "same", text: "Not " }, { at: "del", text: "直す" }, { at: "ins", text: "治す" },
      { at: "same", text: ", which is for illnesses." }] as const;
    const marks = { of: () => null, field: () => null, movedFrom: () => null,
      note: () => ({ mark: "changed", words: [...words] }) } as unknown as MarkSlot;
    const { container } = render(<LexemeArticle article={naosu()} marks={marks} onNotify={() => undefined} />);
    expect(quoted(container, ".notes .wd-del")).toEqual([["ja", "直す"]]);
    expect(quoted(container, ".notes .wd-ins")).toEqual([["ja", "治す"]]);
  });
});

describe("the forms of a word", () => {
  const forms = { tables: [{ title: "Key forms", rows: [["gerund", "picando"]] }], name: "Wiktionary",
                  attribution: "Wiktionary contributors.", licence: "CC BY-SA 4.0" };
  const fold = () => screen.findByRole("button", { name: "Forms" });

  it("are a fold when a dictionary on the device has them, with whose they are", async () => {
    vi.mocked(findForms).mockResolvedValueOnce({ state: "found", forms });
    render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
    fireEvent.click(await fold());
    expect(screen.getByRole("rowheader", { name: "gerund" }).nextElementSibling?.textContent).toBe("picando");
    expect(screen.getByText("Wiktionary contributors.")).toBeInTheDocument();
    expect(fetchForms).not.toHaveBeenCalled();
  });

  it("are read from the server when the fold is opened, and not before", async () => {
    vi.mocked(findForms).mockResolvedValueOnce({ state: "ask" });
    vi.mocked(fetchForms).mockResolvedValueOnce(forms);
    render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
    const button = await fold();
    expect(fetchForms).not.toHaveBeenCalled();
    fireEvent.click(button);
    expect(await screen.findByText("picando")).toBeInTheDocument();
  });

  it("say whether there are none or they could not be read", async () => {
    vi.mocked(findForms).mockResolvedValue({ state: "ask" });
    const { unmount } = render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
    fireEvent.click(await fold());
    expect(await screen.findByText(/have no forms of this word/)).toBeInTheDocument();
    unmount();
    vi.mocked(fetchForms).mockRejectedValueOnce(new Error("offline"));
    render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
    fireEvent.click(await fold());
    expect(await screen.findByText(/could not be read just now/)).toBeInTheDocument();
    vi.mocked(findForms).mockResolvedValue({ state: "none" });
  });

  it("are a card too, and are nowhere for a word without them or a proposal", async () => {
    vi.mocked(findForms).mockResolvedValueOnce({ state: "found", forms });
    const { unmount } = render(<LexemeArticle article={picar()} onNotify={() => undefined} view="cards" />);
    expect(await screen.findByRole("button", { name: "Forms" })).toBeInTheDocument();
    unmount();
    render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
    await waitFor(() => expect(findForms).toHaveBeenCalledTimes(2));
    expect(screen.queryByText("Forms")).toBeNull();
    render(<LexemeArticle article={picar()} onNotify={() => undefined} meta={false} />);
    expect(findForms).toHaveBeenCalledTimes(2);
  });
});

describe("a clip's title", () => {
  it("is made quiet by rule: no hashtags, no emoji, all lower case", () => {
    expect(quietTitle("#NADIEDICENADA | CONOCEMOS A MARTA, LA SEÑORA QUE ESTÁ POR CUMPLIR 101 AÑOS"))
      .toBe("conocemos a marta, la señora que está por cumplir 101 años");
    expect(quietTitle("En este pueblo humanos tienen prohibido vivir 🚫")).toBe("en este pueblo humanos tienen prohibido vivir");
    expect(quietTitle("Comiendo en un mercado 🌮🔥 #mexico #streetfood")).toBe("comiendo en un mercado");
    expect(quietTitle("REDDIT DRAMA IN SPANISH 🇪🇸 FOR SPANISH LEARNERS")).toBe("reddit drama in spanish for spanish learners");
    expect(quietTitle("Top 10 1️⃣ palabras")).toBe("top 10 palabras");
  });
});

describe("the page", () => {
  it("keeps a sentence you supplied out of where you met it, since it is already in its sense", () => {
    expect(looseAttestations(picar())).toEqual([]);
  });

  it("places the progress line between the header and the first sense, and only on the page", () => {
    const line = <div role="status">Recording audio</div>;
    const { container, unmount } = render(<LexemeArticle article={picar()} onNotify={() => undefined} progress={line} />);
    const status = screen.getByRole("status");
    expect(status.previousElementSibling).toBe(container.querySelector(".masthead"));
    expect(status.nextElementSibling?.classList.contains("sec")).toBe(true);
    unmount();

    render(<LexemeArticle article={picar()} onNotify={() => undefined} view="cards" progress={line} />);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("folds each section on its own, and starts Details folded", () => {
    render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
    const details = screen.getByText("Details").closest("button")!;
    expect(details.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByText("demo-model")).toBeNull();

    fireEvent.click(details);
    expect(details.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText(/demo-painter/)).toBeInTheDocument();

    // Folding a sense hides its body and nothing else.
    const sense = screen.getByText("🔪 cooking").closest("button")!;
    fireEvent.click(sense);
    expect(reads("Chop the onion very finely.")).toBe(false);
    expect(reads("My nose itches.")).toBe(true);
  });

  it("asks for a missing picture from an icon in the sense heading, with no empty frame", () => {
    const slot = pictures();
    render(<LexemeArticle article={picar()} onNotify={() => undefined} pictures={slot} />);
    // The cooking sense has no picture record at all.
    const cooking = document.querySelector<HTMLElement>('[data-record="sensepicarchop0"]')!;
    expect(cooking.querySelector(".sense-image")).toBeNull();
    fireEvent.click(within(cooking).getByRole("button", { name: "Add a picture" }));
    expect(slot.open).toHaveBeenCalledWith("sensepicarchop0", null);
    // A sense whose picture exists shows it, and no icon.
    const itch = document.querySelector<HTMLElement>('[data-record="sensepicaritch0"]')!;
    expect(itch.querySelector(".sense-image")).not.toBeNull();
    expect(within(itch).queryByRole("button", { name: "Add a picture" })).toBeNull();
  });

  it("shows no frame for a picture that was removed", () => {
    const graph = testGraph();
    graph.imagePrompts[0] = { ...graph.imagePrompts[0], imageRef: null, attempts: 1, failureReason: null };
    render(<LexemeArticle article={articleFor(graph, "lexemepicar0001")!} onNotify={() => undefined} pictures={pictures()} />);
    const itch = document.querySelector<HTMLElement>('[data-record="sensepicaritch0"]')!;
    expect(itch.querySelector(".sense-image")).toBeNull();
    expect(within(itch).getByRole("button", { name: "Add a picture" })).toBeInTheDocument();
  });

  it("says why a picture could not be drawn, and offers to draw it again only from a brief", () => {
    const graph = testGraph();
    graph.imagePrompts[0] = { ...graph.imagePrompts[0], imageRef: null, attempts: 1, failureReason: "The provider refused this one." };
    const slot = pictures();
    const { rerender } = render(<LexemeArticle article={articleFor(graph, "lexemepicar0001")!} onNotify={() => undefined} pictures={slot} />);
    expect(screen.getByText(/The provider refused this one\./)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(slot.retry).toHaveBeenCalledTimes(1);

    // The writer would not describe it, so there is nothing to draw: only a brief of your own helps.
    graph.imagePrompts[0] = { ...graph.imagePrompts[0], prompt: "", attempts: 0, failureReason: "The writer would not describe this." };
    rerender(<LexemeArticle article={articleFor(graph, "lexemepicar0001")!} onNotify={() => undefined} pictures={slot} />);
    expect(screen.getByText(/The writer would not describe this\./)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Change…" }));
    expect(slot.open).toHaveBeenCalledWith("sensepicaritch0", graph.imagePrompts[0]);
  });

  it("tells each play button what it reads, in that text's own language", async () => {
    const told = vi.fn();
    render(<LexemeArticle article={picar()} onNotify={told} />);
    fireEvent.click(screen.getByRole("button", { name: "Listen to picar" }));
    expect(play).toHaveBeenLastCalledWith({ kind: "lexeme", id: "lexemepicar0001", text: "picar", lang: "es" }, { again: false });
    fireEvent.click(screen.getAllByRole("button", { name: "Listen" })[0]);
    expect(vi.mocked(play).mock.calls[1][0]).toMatchObject({ kind: "sense", id: "sensepicaritch0", lang: "es" });
  });

  it("offers to record a stored clip again from the toast, and nothing else on the page", async () => {
    const told = vi.fn();
    render(<LexemeArticle article={picar()} onNotify={told} />);
    fireEvent.click(screen.getByRole("button", { name: "Listen to picar" }));
    await waitFor(() => expect(told).toHaveBeenCalledWith("Playing · es-ES-Wavenet-F", expect.objectContaining({ label: "Record again" })));
    told.mock.calls[0][1].run();
    expect(play).toHaveBeenLastCalledWith(expect.objectContaining({ kind: "lexeme" }), { again: true });
  });

  it("reads an unsaved proposal aloud as it stands and keeps nothing", () => {
    render(<LexemeArticle article={picar()} onNotify={() => undefined} meta={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Listen to picar" }));
    expect(play).toHaveBeenLastCalledWith(expect.objectContaining({ id: null, text: "picar" }), { again: false });
  });

  it("marks every spoken block with its language, so a selection can be read in the right one", () => {
    const { container } = render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
    expect(container.querySelector("h1.headword")?.getAttribute("lang")).toBe("es");
    const example = container.querySelector('[data-say="example:examplepicar010"]');
    expect(example?.getAttribute("lang")).toBe("es");
    expect(example?.parentElement?.querySelector(".tr")?.getAttribute("lang")).toBe("en");
  });
});

describe("cards", () => {
  it("gives each sense a card per sentence, then the sections after them", () => {
    render(<LexemeArticle article={picar()} view="cards" onNotify={() => undefined} pictures={pictures()} />);
    const nav = within(screen.getByRole("navigation", { name: "Senses and sections" }));
    // A sense with no label is its number; one with a label shows its emoji and the label.
    expect(nav.getByRole("button", { name: "1" })).toBeInTheDocument();
    expect(nav.getByRole("button", { name: "🔪 cooking" })).toBeInTheDocument();
    expect(nav.getByRole("button", { name: "Details" })).toBeInTheDocument();
    // picar's two senses have one sentence each, then its notes, then the two asides.
    expect(nav.getByRole("button", { name: "Notes" })).toBeInTheDocument();
    expect(document.querySelectorAll(".card")).toHaveLength(5);
    // No ask anchors on a card: a conversation edits the whole entry, which is read on the page.
    expect(document.querySelector(".ask-anchor")).toBeNull();
  });

  it("keeps the definition on the card with its sentence and marks your own", () => {
    render(<LexemeArticle article={picar()} view="cards" onNotify={() => undefined} pictures={pictures()} />);
    const first = document.querySelector<HTMLElement>('[data-card="0"]')!;
    expect(reads("My nose itches.", first)).toBe(true);
    expect(first.querySelector(".card-def")!.textContent).toBe("Producir comezón.");
    expect(within(first).getByText("your sentence")).toBeInTheDocument();
  });

  it("shows a picture still being drawn in the page's own frame, not in place of the emoji", () => {
    const graph = testGraph();
    graph.imagePrompts[0] = { ...graph.imagePrompts[0], imageRef: null, attempts: 0 };
    const busy: PictureSlot = { open: vi.fn(), retry: vi.fn(), busy: () => true };
    render(<LexemeArticle article={articleFor(graph, "lexemepicar0001")!} view="cards" onNotify={() => undefined} pictures={busy} />);
    const itch = document.querySelector<HTMLElement>('[data-card="0"]')!;
    expect(itch.querySelector(".card-frame .sense-image-frame")).not.toBeNull();
    expect(within(itch).getByText("Drawing…")).toBeInTheDocument();
    expect(itch.querySelector(".card-tile")).toBeNull();
  });

  it("sets a card that is only words as a quotation", () => {
    const graph = testGraph();
    graph.examples.push({
      ...graph.examples.find((example) => example.id === "examplepicar010")!,
      id: "examplepicar011", origin: "tatoeba", sourceAttestationId: null,
      text: "La lana pica.", translation: "Wool itches.", matchedForm: "pica", matchedTranslationForm: "itches"
    });
    render(<LexemeArticle article={articleFor(graph, "lexemepicar0001")!} view="cards" onNotify={() => undefined} pictures={pictures()} />);
    const second = document.querySelector<HTMLElement>('[data-card="1"]')!;
    // Between two ivy leaves, and closed as well as opened — the marks are not part of the text.
    expect(second.querySelector(".card-main.quoted .card-ornament.above")).not.toBeNull();
    expect(second.querySelector(".card-main.quoted .card-ornament.below")).not.toBeNull();
    expect(second.querySelector(".card-ex .t")!.textContent).toBe("“La lana pica.”");
    expect([...second.querySelectorAll(".quote-mark")].every((mark) => mark.getAttribute("aria-hidden") === "true")).toBe(true);
    // The picture stays on the card of the sentence it was drawn from.
    expect(second.querySelector(".card-pic")).toBeNull();
    // The arrows are outside the track, so they can move to the margins or to the foot of the card.
    expect(document.querySelector(".cards-edges .cards-edge.next")).not.toBeNull();
  });

  it("puts a picture on the card it was drawn from, and nothing where there is none", async () => {
    render(<LexemeArticle article={picar()} view="cards" onNotify={() => undefined} pictures={pictures()} />);
    const itch = document.querySelector<HTMLElement>('[data-card="0"]')!;
    expect(await within(itch).findByRole("img")).toBeInTheDocument();
    // A card is for reading: the picture does not open the picture dialog.
    expect(itch.querySelector("button.card-pic")).toBeNull();
    // The cooking sense has no picture: no placeholder and no control, just its sentence as a quote.
    const cooking = document.querySelector<HTMLElement>('[data-card="1"]')!;
    expect(cooking.querySelector(".card-pic, .card-frame, .sense-image")).toBeNull();
    expect(cooking.querySelector(".card-main.quoted")).not.toBeNull();
    // Its clip is a quiet, plainly pressable line, and the **channel leads**: it is what says what
    // kind of speech this is, while the video's title is about a topic nobody opens the clip for.
    const play = within(cooking).getByRole("button",
      { name: /Play the clip: easy spanish · comiendo en un mercado/ });
    expect(play).toBeInTheDocument();
    // The title is the half that gives way when there is no room; the channel and the mark that
    // says this opens something are both outside the text that truncates.
    expect(play.querySelector(".ch")!.textContent).toBe("easy spanish");
    expect(play.querySelector(".ti")!.textContent).toBe("comiendo en un mercado");
    expect(play.querySelector(".go svg")).not.toBeNull();
  });
});

describe("a clip still to come", () => {
  const clips = (search: "searching" | "none" | "failed" | null, retry = vi.fn()) =>
    // For the itching sense, the first; one failed search is said once, on the first it was for.
    ({ search: (senseId: string) => senseId === "sensepicaritch0" ? search : null, retry, remove: vi.fn(), take: vi.fn(), retake: vi.fn(),
      taking: (_: string) => ({ busy: false, failure: null as string | null }) });

  it("holds a place at the end of a sense with no clip, and none where one is already", () => {
    render(<LexemeArticle article={picar()} onNotify={() => undefined} clips={clips("searching")} />);
    // The itching sense has no clip yet; the cooking sense already holds one.
    expect(screen.getAllByRole("status", { name: "Looking for a recorded example" })).toHaveLength(1);
  });

  it("settles into one quiet line when nothing was found", () => {
    render(<LexemeArticle article={picar()} onNotify={() => undefined} clips={clips("none")} />);
    expect(screen.queryByRole("status", { name: "Looking for a recorded example" })).toBeNull();
    expect(screen.getAllByText("No recorded example")).toHaveLength(1);
  });

  it("says a failed search once, with Try again", () => {
    const retry = vi.fn();
    render(<LexemeArticle article={picar()} onNotify={() => undefined} clips={clips("failed", retry)} />);
    expect(screen.getAllByText(/Couldn't search recorded speech/)).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("shows nothing once the word is opened again", () => {
    render(<LexemeArticle article={picar()} onNotify={() => undefined} clips={clips(null)} />);
    expect(screen.queryByText("No recorded example")).toBeNull();
    expect(screen.queryByRole("status", { name: "Looking for a recorded example" })).toBeNull();
  });
});

describe("a clip the owner looks for", () => {
  const slot = (taking: { busy: boolean; failure: string | null } = { busy: false, failure: null }) => ({
    search: () => null, retry: vi.fn(), remove: vi.fn(), take: vi.fn(), retake: vi.fn(),
    taking: (senseId: string) => senseId === "sensepicaritch0" ? taking : { busy: false, failure: null }
  });

  it("is asked for from the heading of a meaning that has none", () => {
    render(<LexemeArticle article={picar()} onNotify={() => undefined} clips={slot()} />);
    // One meaning has a clip, which opens its own dialog; the other offers the search.
    fireEvent.click(screen.getByRole("button", { name: "Find a clip" }));
    expect(screen.getByRole("dialog", { name: /^Find a clip for “ ?picar ?”$/ })).toBeInTheDocument();
  });

  it("holds its place while it is on its way", () => {
    render(<LexemeArticle article={picar()} onNotify={() => undefined} clips={slot({ busy: true, failure: null })} />);
    expect(screen.getByRole("status", { name: "Adding the clip" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Find a clip" })).toBeNull();
  });

  it("says why it could not be added, with Try again", () => {
    const clips = slot({ busy: false, failure: "That passage is gone." });
    render(<LexemeArticle article={picar()} onNotify={() => undefined} clips={clips} />);
    expect(screen.getByText("That passage is gone.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(clips.retake).toHaveBeenCalledWith("sensepicaritch0");
  });
});

describe("a picture that could not be drawn", () => {
  const declined = () => {
    const graph = testGraph();
    Object.assign(graph.imagePrompts[0], {
      imageRef: null, imageModelId: null, failureReason: "The provider declined this prompt."
    });
    return articleFor(graph, "lexemepicar0001")!;
  };

  it("says why, and asks the server to draw it again", () => {
    const slot = pictures();
    render(<LexemeArticle article={declined()} onNotify={() => undefined} pictures={slot} />);
    expect(screen.getByText("The provider declined this prompt.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(slot.retry).toHaveBeenCalledWith(expect.objectContaining({ id: "imagepicar00010" }));
    fireEvent.click(screen.getByRole("button", { name: "Change…" }));
    expect(slot.open).toHaveBeenCalledWith("sensepicaritch0", expect.objectContaining({ id: "imagepicar00010" }));
  });

  it("says nothing while it is being drawn again", () => {
    const busy: PictureSlot = { open: vi.fn(), retry: vi.fn(), busy: () => true };
    render(<LexemeArticle article={declined()} onNotify={() => undefined} pictures={busy} />);
    expect(screen.queryByText("The provider declined this prompt.")).toBeNull();
  });
});

describe("a sense's name, and opening on a sense", () => {
  /* Most senses have an emoji and no domain; the emoji used to be shown only beside a domain, so the
     article showed them as bare numbers while the map showed the same senses by their emoji. */
  const emojiOnly = () => {
    const graph = testGraph();
    graph.senses = graph.senses.map((sense) => (sense.id === "sensepicaritch0" ? { ...sense, emoji: "🤧" } : sense));
    return articleFor(graph, "lexemepicar0001")!;
  };

  it("names a sense by its emoji when it has no domain, on the page and on the chips", () => {
    const { unmount } = render(<LexemeArticle article={emojiOnly()} onNotify={() => undefined} />);
    expect(screen.getByText("🤧")).toBeInTheDocument();
    expect(screen.getByText("🔪 cooking")).toBeInTheDocument();
    unmount();
    render(<LexemeArticle article={emojiOnly()} view="cards" onNotify={() => undefined} />);
    expect(screen.getByRole("button", { name: "🤧 1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "🔪 cooking" })).toBeInTheDocument();
  });

  it("opens the cards on the sense it was opened for", () => {
    render(<LexemeArticle article={picar()} view="cards" focusSense="sensepicarchop0" onNotify={() => undefined} />);
    expect(screen.getByRole("button", { name: "🔪 cooking" })).toHaveAttribute("aria-current", "true");
  });

  it("shows a sense on the map, from the page and from its card, and never for an unsaved one", () => {
    const onMap = vi.fn();
    const { unmount } = render(<LexemeArticle article={picar()} onNotify={() => undefined} onMap={onMap} />);
    fireEvent.click(screen.getAllByRole("button", { name: "Show on the map" })[1]);
    expect(onMap).toHaveBeenCalledWith("sensepicarchop0");
    unmount();
    render(<LexemeArticle article={picar()} view="cards" onNotify={() => undefined} onMap={onMap} />);
    fireEvent.click(screen.getAllByRole("button", { name: "Show on the map" })[0]);
    expect(onMap).toHaveBeenLastCalledWith("sensepicaritch0");
  });

  it("offers no map for a proposal, whose senses are not stored", () => {
    render(<LexemeArticle article={picar()} meta={false} onNotify={() => undefined} onMap={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Show on the map" })).not.toBeInTheDocument();
  });
});

describe("looking a word up", () => {
  const exampleText = () => [...document.querySelectorAll<HTMLElement>("[lang='es']")]
    .find((block) => block.textContent === "Me pica la nariz.")!;

  it("hands a word tapped in an example to the caller, with its sentence", () => {
    const onWordTap = vi.fn();
    render(<LexemeArticle article={picar()} onNotify={() => undefined} onWordTap={onWordTap} />);
    const block = exampleText();
    aimAt(block, "nariz");
    fireEvent.click(block, TAP);
    expect(onWordTap).toHaveBeenCalledTimes(1);
    expect(onWordTap.mock.calls[0][0]).toMatchObject({
      word: "nariz", sentence: { text: "Me pica la nariz.", selection: { start: 11, end: 16 } }
    });
  });

  it("does not look up the headword, which is this word", () => {
    const onWordTap = vi.fn();
    const onTapAway = vi.fn();
    render(<LexemeArticle article={picar()} onNotify={() => undefined} onWordTap={onWordTap} onTapAway={onTapAway} />);
    const headword = document.querySelector('[data-say="lexeme:lexemepicar0001"]')!;
    aimAt(headword, "picar");
    fireEvent.click(headword, TAP);
    expect(onWordTap).not.toHaveBeenCalled();
    expect(onTapAway).toHaveBeenCalled();
  });

  it("offers Look up beside Listen for a selection, and not where nothing is looked up", async () => {
    const box = Range.prototype.getBoundingClientRect;
    Range.prototype.getBoundingClientRect = () => ({ left: 10, top: 100, width: 40, height: 20 }) as DOMRect;
    /* The first two letters of the example, selected. */
    const select = () => {
      const range = document.createRange();
      range.setStart(exampleText().firstChild!, 0);
      range.setEnd(exampleText().firstChild!, 2);
      window.getSelection()!.removeAllRanges();
      window.getSelection()!.addRange(range);
      fireEvent(document, new Event("selectionchange"));
    };
    try {
      const onWordTap = vi.fn();
      const { unmount } = render(<LexemeArticle article={picar()} onNotify={() => undefined} onWordTap={onWordTap} />);
      select();
      const pill = await screen.findByRole("toolbar", { name: "The selection" });
      expect(within(pill).getByRole("button", { name: "Listen" })).toBeInTheDocument();
      fireEvent.click(within(pill).getByRole("button", { name: "Look up" }));
      expect(onWordTap.mock.calls[0][0]).toMatchObject({ word: "Me" });
      unmount();

      render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
      select();
      const alone = await screen.findByRole("toolbar", { name: "The selection" });
      expect(within(alone).queryByRole("button", { name: "Look up" })).toBeNull();
    } finally {
      Range.prototype.getBoundingClientRect = box;
      window.getSelection()!.removeAllRanges();
    }
  });
});

describe("a Cantonese word's reading", () => {
  const cantonese = (reading: string, headword = "學生") => {
    const article = picar();
    return { ...article, lexeme: { ...article.lexeme, language: "yue", headword, reading } };
  };

  it("stands under its characters, each with its own tone's contour", () => {
    const { container } = render(<LexemeArticle article={cantonese("hok6 saang1")} onNotify={() => undefined} />);
    const heading = screen.getByRole("heading", { level: 1, name: "學生" });
    expect(heading.textContent).toBe("學生");
    expect([...heading.querySelectorAll(".hz")].map((column) => [column.textContent, column.getAttribute("data-reading"), column.className]))
      .toEqual([["學", "hok6", "hz jyut-6"], ["生", "saang1", "hz jyut-1"]]);
    expect(container.querySelector(".masthead .reading")).toBeNull();
  });

  it("is one line with its tone numbers raised where they do not pair, and still copies as Jyutping", () => {
    const { container } = render(<LexemeArticle article={cantonese("hok6 saang1", "學生T")} onNotify={() => undefined} />);
    const line = container.querySelector(".masthead .reading")!;
    expect(line.textContent).toBe("hok6 saang1");
    expect([...line.querySelectorAll("sup")].map((one) => one.textContent)).toEqual(["6", "1"]);
    expect(container.querySelector(".hz")).toBeNull();
  });

  it("is shown as written when it is not Jyutping", () => {
    const { container } = render(<LexemeArticle article={cantonese("hohk sāang")} onNotify={() => undefined} />);
    expect(container.querySelector(".masthead .reading")!.innerHTML).toBe("hohk sāang");
  });
});

describe("a Japanese word's reading", () => {
  const japanese = (headword: string, reading: string) => {
    const article = picar();
    return { ...article, lexeme: { ...article.lexeme, language: "ja", headword, reading } };
  };

  it("stands over the kanji alone, and the heading still reads as the word", () => {
    const { container } = render(<LexemeArticle article={japanese("食べ物", "たべもの")} onNotify={() => undefined} />);
    const heading = screen.getByRole("heading", { level: 1, name: "食べ物" });
    expect(heading.textContent).toBe("食べ物");
    expect([...heading.querySelectorAll(".kanji")].map((one) => [one.textContent, one.getAttribute("data-reading")]))
      .toEqual([["食", "た"], ["物", "もの"]]);
    expect(container.querySelector(".masthead .reading")).toBeNull();
  });

  it("is a line where the two do not line up", () => {
    const { container } = render(<LexemeArticle article={japanese("食べ物", "のみもの")} onNotify={() => undefined} />);
    expect(container.querySelector(".kanji")).toBeNull();
    expect(container.querySelector(".masthead .reading")!.textContent).toBe("のみもの");
  });

  /** The morae the page draws, each with what the line over it does. */
  const morae = (root: ParentNode) => [...root.querySelectorAll(".mora")].map((one) =>
    `${one.getAttribute("data-reading") ?? one.textContent}${one.classList.contains("high") ? "¯" : ""}${one.classList.contains("fall") ? "ꜜ" : ""}`);

  it("has its accent over the whole word, hiragana and bare kana alike, and still reads as the word", () => {
    const { container } = render(<LexemeArticle article={japanese("食べる", "たべる[2]")} onNotify={() => undefined} />);
    const heading = screen.getByRole("heading", { level: 1, name: "食べる" });
    expect(heading.textContent).toBe("食べる");
    expect(morae(heading)).toEqual(["た", "べ¯ꜜ", "る"]);
    expect(container.querySelector(".masthead .reading")).toBeNull();
  });

  it("has it over the letters of a word in kana, which says its reading once", () => {
    const { container } = render(<LexemeArticle article={japanese("りんご", "りんご[0]")} onNotify={() => undefined} />);
    expect(container.querySelector("h1")!.textContent).toBe("りんご");
    expect(morae(container)).toEqual(["り", "ん¯", "ご¯"]);
    expect(container.querySelector(".reading")).toBeNull();
  });

  it("has it on the line where the two do not line up", () => {
    const { container } = render(<LexemeArticle article={japanese("食べ物", "のみもの[2]")} onNotify={() => undefined} />);
    expect(morae(container.querySelector(".masthead .reading")!)).toEqual(["の", "み¯ꜜ", "も", "の"]);
  });

  it("is only its kana on a card", () => {
    const { container } = render(<LexemeArticle article={japanese("箸", "はし[1]")} view="cards" onNotify={() => undefined} />);
    expect(container.querySelector(".reading")!.innerHTML).toBe("はし");
  });

  it("takes the accent looked up, and the typed one instead of it", async () => {
    const asked = vi.spyOn(backendSession, "accents").mockImplementation(async (words) =>
      ({ dataset: "kanjium@9ebca4589565", accents: words.map(() => 2) }));
    const { container, rerender } = render(<LexemeArticle article={japanese("橋", "はし")} onNotify={() => undefined} />);
    expect(morae(container)).toEqual([]);
    await waitFor(() => expect(morae(container)).toEqual(["は", "し¯ꜜ"]));
    rerender(<LexemeArticle article={japanese("橋", "はし[0]")} onNotify={() => undefined} />);
    expect(morae(container)).toEqual(["は", "し¯"]);
    expect(asked).toHaveBeenCalledTimes(1);
    expect(accentStore().peek({ headword: "橋", reading: "はし", pos: "verb" })).toBe(2);
    asked.mockRestore();
  });
});

describe("a reading worked out from the word", () => {
  const word = (language: string, headword: string, ipa: string | null, reading: string | null = null) => {
    const article = picar();
    return { ...article, lexeme: { ...article.lexeme, language, headword, lemma: headword, ipa, reading } };
  };

  it.each(["page", "cards"] as const)("is a line, and the heading stays the word (%s)", (view) => {
    const { container } = render(<LexemeArticle article={word("ko-KR", "국물", null)} view={view} onNotify={() => undefined} />);
    expect(container.querySelector("h1")!.textContent).toBe("국물");
    expect(container.querySelector(".reading")!.textContent).toBe("[궁물]");
  });

  it("gives way to one that was typed, and is left out where nothing is sure", () => {
    const { container, rerender } = render(<LexemeArticle article={word("ar", "كِتَاب", null)} onNotify={() => undefined} />);
    expect(container.querySelector(".masthead .reading")!.textContent).toBe("kitāb");
    rerender(<LexemeArticle article={word("ar", "كِتَاب", null, "kitaab")} onNotify={() => undefined} />);
    expect(container.querySelector(".masthead .reading")!.textContent).toBe("kitaab");
    rerender(<LexemeArticle article={word("ar", "كتاب", null)} onNotify={() => undefined} />);
    expect(container.querySelector(".masthead .reading")).toBeNull();
  });
});

describe("a Russian word's stress", () => {
  const russian = () => {
    const article = picar();
    return { ...article, lexeme: { ...article.lexeme, language: "ru", headword: "молоко", reading: null, ipa: "/məɫɐˈko/" } };
  };

  it.each(["page", "cards"] as const)("is drawn on the vowel and never put in the text (%s)", (view) => {
    const { container } = render(<LexemeArticle article={russian()} view={view} onNotify={() => undefined} />);
    const heading = container.querySelector("h1")!;
    expect(heading.textContent).toBe("молоко");
    expect([...heading.querySelectorAll(".stressed")].map((one) => [one.textContent, one.getAttribute("data-stressed")]))
      .toEqual([["о", "о\u0301"]]);
  });
});

describe("a Mandarin word's reading", () => {
  const chinese = (headword: string, reading: string) => {
    const article = picar();
    return { ...article, lexeme: { ...article.lexeme, language: "zh-Hans", headword, reading } };
  };

  it("stands each character over its syllable in its tone, and the heading still reads as the word", () => {
    const { container } = render(<LexemeArticle article={chinese("图书馆", "tu2 shu1 guan3")} onNotify={() => undefined} />);
    const heading = screen.getByRole("heading", { level: 1, name: "图书馆" });
    // The syllables are generated content: a selection of the heading reads the characters alone.
    expect(heading.textContent).toBe("图书馆");
    expect([...heading.querySelectorAll(".hz")].map((column) => [column.textContent, column.getAttribute("data-reading"), column.className]))
      .toEqual([["图", "tú", "hz tone-2"], ["书", "shū", "hz tone-1"], ["馆", "guǎn", "hz tone-3"]]);
    expect(container.querySelector(".masthead .reading")).toBeNull();
  });

  it("draws a neutral syllable's dot where the tone before it leaves the voice", () => {
    const classes = (headword: string, reading: string) => {
      const { container, unmount } = render(<LexemeArticle article={chinese(headword, reading)} onNotify={() => undefined} />);
      const found = [...container.querySelectorAll(".hz")].map((column) => column.className);
      unmount();
      return found;
    };
    expect(classes("豆腐", "dòu fu")).toEqual(["hz tone-4", "hz tone-5 after-4"]);
    expect(classes("东西", "dōng xi")).toEqual(["hz tone-1", "hz tone-5 after-1"]);
    expect(classes("朋友", "péng you")).toEqual(["hz tone-2", "hz tone-5 after-2"]);
  });

  it("falls back to one line, still marked and coloured, when the syllables do not pair", () => {
    const { container } = render(<LexemeArticle article={chinese("卡拉OK", "kǎlā ōukèi")} onNotify={() => undefined} />);
    expect(container.querySelector(".hz")).toBeNull();
    const line = container.querySelector(".masthead .reading")!;
    expect(line.textContent).toBe("kǎlā ōukèi");
    expect([...line.querySelectorAll("span")].map((one) => one.className)).toEqual(["tone-3", "tone-1", "tone-1", "tone-4"]);
  });

  it("shows the card's reading marked, on one line", () => {
    const { container } = render(<LexemeArticle article={chinese("图书馆", "tu2 shu1 guan3")} onNotify={() => undefined} view="cards" />);
    expect(container.querySelector(".cards-word .reading")?.textContent).toBe("tú shū guǎn");
  });

  it("offers to write the word, on the page and on a card, and opens the sheet for it", async () => {
    const { unmount } = render(<LexemeArticle article={chinese("图书馆", "tu2 shu1 guan3")} onNotify={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: "Write 图书馆" }));
    expect(await screen.findByRole("dialog", { name: "Write 图书馆" })).toBeInTheDocument();
    unmount();
    render(<LexemeArticle article={chinese("图书馆", "tu2 shu1 guan3")} onNotify={() => undefined} view="cards" />);
    expect(screen.getByRole("button", { name: "Write 图书馆" })).toBeInTheDocument();
  });

  it("offers to write a Japanese word, in kana too", async () => {
    const japanese = (headword: string, reading: string | null) => {
      const article = chinese(headword, reading ?? "");
      return { ...article, lexeme: { ...article.lexeme, language: "ja-JP", reading } };
    };
    const { unmount } = render(<LexemeArticle article={japanese("食べる", "たべる")} onNotify={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: "Write 食べる" }));
    expect(await screen.findByRole("dialog", { name: "Write 食べる" })).toBeInTheDocument();
    unmount();
    render(<LexemeArticle article={japanese("コーヒー", null)} onNotify={() => undefined} />);
    expect(screen.getByRole("button", { name: "Write コーヒー" })).toBeInTheDocument();
  });

  it("does not offer to write a word that is neither Mandarin nor Japanese, or has no characters", () => {
    const { unmount } = render(<LexemeArticle article={picar()} onNotify={() => undefined} />);
    expect(screen.queryByRole("button", { name: /^Write / })).toBeNull();
    unmount();
    render(<LexemeArticle article={chinese("OK", "ōukèi")} onNotify={() => undefined} />);
    expect(screen.queryByRole("button", { name: /^Write / })).toBeNull();
  });

  it("leaves a reading that is not Mandarin as it was written", () => {
    const article = picar();
    const { container } = render(<LexemeArticle article={{ ...article, lexeme: { ...article.lexeme, reading: "pi1 car" } }} onNotify={() => undefined} />);
    expect(container.querySelector(".masthead .reading")?.textContent).toBe("pi1 car");
  });
});

describe("the character card and the measure word", () => {
  /* The tables are files in the build, so a test hands over the committed ones. */
  const withTables = () => vi.spyOn(globalThis, "fetch").mockImplementation(async (url) =>
    new Response(String(url).includes("measureWords") ? measuresText : String(url).includes("kanji") ? kanjiText : partsText));
  const chinese = (headword: string, reading: string, more: object = {}) => {
    const article = picar();
    return { ...article, lexeme: { ...article.lexeme, language: "zh-Hans", pos: "noun" as const, gender: null, headword, reading, ...more } };
  };
  const words = () => {
    const graph = testGraph();
    const [first] = graph.lexemes;
    const word = (id: string, headword: string, more: object = {}) =>
      ({ ...first, id, language: "zh-Hans", headword, reading: null, shortGloss: `gloss of ${headword}`, status: "active" as const, ...more });
    return { ...graph, lexemes: [
      word("lexemepicar0001", "电脑"), word("w1", "打电话"), word("w2", "电影"), word("w3", "电视"),
      word("w4", "电灯", { status: "aside" }), word("w5", "电梯", { vocabularyId: "another" }), word("w6", "电池", { deleted: true }), word("w7", "脑子")
    ] };
  };
  const show = (article: ReturnType<typeof chinese>, view: "page" | "cards" = "page", props: object = {}) => {
    const open = vi.fn();
    const rendered = render(<LookUpContext.Provider value={{ graph: words(), open } as unknown as LookUpServices}>
      <LexemeArticle article={article} onNotify={() => undefined} view={view} {...props} />
    </LookUpContext.Provider>);
    return { ...rendered, open, heading: screen.getByRole("heading", { level: 1 }) };
  };

  it("opens on the character tapped on the page, with its parts and their roles", async () => {
    withTables();
    const { heading } = show(chinese("妈妈", "māma"));
    fireEvent.click(heading.querySelectorAll(".hz")[1]);
    const card = await screen.findByRole("dialog", { name: "The character 妈" });
    expect(within(card).getAllByRole("button", { name: "妈" })[1]).toHaveAttribute("aria-current", "true");
    expect((await within(card).findByRole("listitem", { name: "Part 女" })).textContent).toContain("Meaning");
    expect(within(card).getByRole("listitem", { name: "Part 马" }).textContent).toContain("Sound");
    expect(heading.textContent).toBe("妈妈");
  });

  it("opens on the character tapped on a card, and looks nothing up", async () => {
    withTables();
    const onWordTap = vi.fn();
    const { heading } = show(chinese("电脑", "diànnǎo"), "cards", { onWordTap });
    aimAt(heading, "电脑", 2);
    fireEvent.click(heading, TAP);
    expect(await screen.findByRole("dialog", { name: "The character 脑" })).toBeInTheDocument();
    expect(onWordTap).not.toHaveBeenCalled();
  });

  it("lists the vocabulary's other words with the character, and opens one", async () => {
    expect(wordsWithCharacter(words(), picar().lexeme.vocabularyId, "电", "lexemepicar0001").map((word) => word.id).sort())
      .toEqual(["w1", "w2", "w3"]);
    withTables();
    const { open } = show(chinese("电脑", "diànnǎo"));
    fireEvent.click(screen.getByRole("button", { name: "Characters in 电脑" }));
    const mine = await screen.findByRole("region", { name: "Your words with it" });
    expect(mine.querySelectorAll("li")[2].textContent).toContain("打电话");
    fireEvent.click(within(mine).getByRole("button", { name: /电影/ }));
    expect(open).toHaveBeenCalledWith("w2", null);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("opens the Write sheet on its character", async () => {
    withTables();
    show(chinese("电脑", "diànnǎo"));
    fireEvent.click(screen.getByRole("button", { name: "Characters in 电脑" }));
    fireEvent.click(await screen.findByRole("button", { name: "脑" }));
    fireEvent.click(await screen.findByRole("button", { name: "Write" }));
    expect(await screen.findByRole("dialog", { name: "Write 电脑" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Character 2, 脑" })).toHaveAttribute("aria-current", "true");
  });

  it("says why when the table cannot be read", async () => {
    vi.resetModules();
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("", { status: 404 }));
    const { characterParts } = await import("./characters/tables");
    await expect(characterParts("妈", "zh-Hans")).rejects.toThrow("The character table could not be read (404).");
  });

  it("opens on a kanji of a Japanese word, with the reading it has there, and writes that kanji", async () => {
    withTables();
    const { heading } = show(chinese("お茶", "おちゃ", { language: "ja-JP" }));
    aimAt(heading, "茶", 1);
    fireEvent.click(heading, TAP);
    const card = await screen.findByRole("dialog", { name: "The character 茶" });
    expect(card.querySelector(".char-reading")?.textContent).toBe("ちゃ");
    fireEvent.click(within(card).getByRole("button", { name: "Write" }));
    expect(await screen.findByRole("dialog", { name: "Write お茶" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Character 2, 茶" })).toHaveAttribute("aria-current", "true");
  });

  it("names a kanji's sound part only where it shares an on'yomi, and leaves a simplified form whole", async () => {
    withTables();
    const { unmount } = show(chinese("時計", "とけい", { language: "ja-JP" }));
    fireEvent.click(screen.getByRole("button", { name: "Characters in 時計" }));
    const card = await screen.findByRole("dialog", { name: "The character 時" });
    expect((await within(card).findByRole("listitem", { name: "Part 寺" })).textContent).toContain("Sound");
    expect(within(card).getByRole("listitem", { name: "Part 日" }).textContent).toContain("Meaning");
    // 時計 is とけい as a whole: no reading of 時 alone can be cut from it.
    expect(card.querySelector(".char-reading")?.textContent).toContain("ジ");
    unmount();
    show(chinese("売る", "うる", { language: "ja-JP" }));
    fireEvent.click(screen.getByRole("button", { name: "Characters in 売る" }));
    const sold = await screen.findByRole("dialog", { name: "The character 売" });
    expect(await within(sold).findByText("賣")).toBeInTheDocument();
    expect(within(sold).queryByRole("region", { name: "Parts" })).toBeNull();
    expect(sold.querySelector(".char-reading")?.textContent).toBe("う");
  });

  it("is not there for a Japanese word without kanji", () => {
    show(chinese("コーヒー", "こーひー", { language: "ja-JP" }));
    expect(screen.queryByRole("button", { name: /^Characters in/ })).toBeNull();
  });

  it("is not there for a word that is not Mandarin", () => {
    show(chinese("電話", "din6 waa2", { language: "yue-Hant" }));
    expect(screen.queryByRole("button", { name: /^Characters in/ })).toBeNull();
  });

  it("says what each measure word counts, one panel at a time", async () => {
    withTables();
    await loadMeasureWords();
    for (const view of ["page", "cards"] as const) {
      const onWordTap = vi.fn();
      const { unmount } = show(chinese("书", "shū"), view, { onWordTap });
      fireEvent.click(screen.getByRole("button", { name: "Characters in 书" }));
      await screen.findByRole("dialog", { name: "The character 书" });
      fireEvent.click(screen.getByRole("button", { name: /běn/ }));
      const panel = await screen.findByRole("dialog", { name: "Counting 书" });
      expect(screen.getAllByRole("dialog")).toHaveLength(1);
      const rows = within(panel).getAllByRole("listitem").map((row) => row.textContent);
      expect(rows).toHaveLength(3);
      expect(rows[0]).toContain("一本书Bound copies");
      expect(rows[1]).toContain("Volumes");
      expect(rows[2]).toContain("Whole works");
      expect(onWordTap).not.toHaveBeenCalled();
      fireEvent.click(screen.getByRole("button", { name: /běn/ }));
      expect(screen.queryByRole("dialog")).toBeNull();
      unmount();
    }
  });

  it("shows a noun's measure word on the page and on a card", async () => {
    withTables();
    await loadMeasureWords();
    for (const view of ["page", "cards"] as const) {
      const { container, unmount } = show(chinese("书", "shū"), view);
      expect(container.querySelector(".measure")?.textContent).toBe("本 běn / 册 cè / 部 bù");
      unmount();
    }
    const { container } = show(chinese("带", "dài", { pos: "verb" }));
    expect(screen.queryByRole("button", { name: /běn/ })).toBeNull();
    expect(container.querySelector(".measure")).toBeNull();
  });

  it("gives a card the gender only where the article does not say it", () => {
    expect(hiddenGender({ headword: "l'heure", gender: "feminine" })).toBe("feminine");
    expect(hiddenGender({ headword: "l’ospedale", gender: "masculine" })).toBe("masculine");
    expect(hiddenGender({ headword: "el agua", gender: "feminine" })).toBe("feminine");
    for (const [headword, gender] of [["el libro", "masculine"], ["la mesa", "feminine"], ["книга", "feminine"], ["l'heure", null]] as const) {
      expect(hiddenGender({ headword, gender })).toBeNull();
    }
  });
});
