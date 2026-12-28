/**
 * Settings ▸ Clips: the owner's switches at once, the corpus when it answers, and the channel list
 * — a sub-page — only when it is opened.
 *
 * The catalogue is the corpus service's, so what is tested here is Acervo's presentation of it —
 * the grouping, the link, and the fact that switching a channel on is a request to that service
 * rather than anything Acervo stores.
 */

import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Job } from "../api";
import { SubPageContext, type SubPage } from "./kit";

const channels = vi.fn();
const setChannelEnabled = vi.fn(async (_language: string, _id: string, _on: boolean) => undefined);
const addChannel = vi.fn();
const removeChannel = vi.fn();
const notify = vi.fn();
const clipSettings = vi.fn();
const clipCorpus = vi.fn();
const saveClipSettings = vi.fn();
const enqueueJob = vi.fn();
const clipGrowth = vi.fn();
const saveClipGrowth = vi.fn();

vi.mock("../clips", async () => {
  const actual = await vi.importActual<typeof import("../clips")>("../clips");
  return {
    ...actual, channels: () => channels(),
    setChannelEnabled: (...a: [string, string, boolean]) => setChannelEnabled(...a),
    addChannel: (channel: unknown) => addChannel(channel),
    removeChannel: (...a: [string, string]) => removeChannel(...a)
  };
});
vi.mock("../api", async () => {
  const actual = await vi.importActual<typeof import("../api")>("../api");
  return {
    ...actual,
    backendSession: {
      ...actual.backendSession, clipSettings: () => clipSettings(),
      clipCorpus: () => clipCorpus(),
      clipGrowth: () => clipGrowth(),
      saveClipGrowth: (changes: unknown) => saveClipGrowth(changes),
      saveClipSettings: () => saveClipSettings(),
      enqueueJob: (request: unknown) => enqueueJob(request)
    }
  };
});

const { default: ClipPanel } = await import("./ClipPanel");
const { jobStream } = await import("../jobs");
const { forgetServerSettings } = await import("./cache");
const { SpeechRetrievalApiError } = await import("../clips");

const channel = (over: Partial<Record<string, unknown>> = {}) => ({
  source_language: "es", section_id: "learning", section_name: "Language learning",
  id: "easy-spanish", name: "Easy Spanish", url: "https://www.youtube.com/@EasySpanish/videos",
  enabled: true, varieties: ["Spain", "Mexico"], speech_style: ["conversation"], description: null,
  ...over
});

const night = (day: string, added: number | null, over: Record<string, unknown> = {}) => ({
  day, added, total: null, byLanguage: {}, refused: false, failed: [], exhausted: [], error: null, ...over
});

const GROWTH = {
  nightlyVideos: 200, videosPerLanguage: 1500, today: "2026-12-28",
  days: [
    night("2026-12-26", 200, { total: 358, byLanguage: { en: 68, es: 66, zh: 66 } }), night("2026-12-27", null),
    night("2026-12-28", 114, { total: 572, byLanguage: { es: 33, ar: 11 }, refused: true })
  ],
  last: { at: "2026-12-28T17:04:00.000Z", added: 14, refused: true, failed: false }
};

/** The window's part: which sub-page is open. */
function Harness({ opened = null }: { opened?: SubPage | null }) {
  const [sub, setSub] = useState<SubPage | null>(opened);
  return <SubPageContext.Provider value={{ sub, open: setSub, close: () => setSub(null) }}>
    <ClipPanel onNotify={notify} />
  </SubPageContext.Provider>;
}

function serve(corpus: Record<string, unknown> = {}) {
  clipSettings.mockResolvedValue({ searchEnabled: true, selfContainedOnly: false, chosen: false });
  clipCorpus.mockResolvedValue({
    configured: true, reachable: true, ready: true, indexedLanguages: ["es"],
    videos: 251, segments: 60704, ...corpus
  });
  clipGrowth.mockResolvedValue(GROWTH);
}

function panel(corpus: Record<string, unknown> = {}) {
  serve(corpus);
  render(<Harness />);
}

function channelPage() {
  serve();
  render(<Harness opened={{ id: "channels", title: "Channels" }} />);
}

/** The page folds every language; this opens one. */
const unfold = async (language = "Spanish") => fireEvent.click(await screen.findByRole("button", { name: new RegExp(`${language} \\d`) }));

afterEach(() => { cleanup(); forgetServerSettings(); vi.clearAllMocks(); });

describe("the page", () => {
  it("shows the switches without waiting for the corpus, which is another service", async () => {
    clipSettings.mockResolvedValue({ searchEnabled: true, selfContainedOnly: false, chosen: false });
    clipCorpus.mockImplementation(() => new Promise(() => undefined));
    clipGrowth.mockImplementation(() => new Promise(() => undefined));
    render(<Harness />);
    expect(await screen.findByRole("switch", { name: "Look for clips when I add a word" })).toBeChecked();
  });

  it("says plainly when the corpus does not answer, and keeps the switches", async () => {
    serve({ reachable: false, error: "unreachable" });
    render(<Harness />);
    expect(await screen.findByText(/not answering \(unreachable\)/)).toBeTruthy();
    expect(screen.getByRole("switch", { name: "Look for clips when I add a word" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Channels/ })).toBeNull();
  });

  it("lists the indexed languages by name rather than by code", async () => {
    panel({ indexedLanguages: ["ar", "es", "nl", "zh"] });
    expect(await screen.findByText(/Arabic, Chinese, Dutch, Spanish/)).toBeTruthy();
  });

  it("reads the channel list only when Channels is opened", async () => {
    channels.mockResolvedValue([channel()]);
    panel();
    const open = await screen.findByRole("button", { name: /Channels/ });
    expect(channels).not.toHaveBeenCalled();
    fireEvent.click(open);
    await unfold();
    expect(await screen.findByRole("switch", { name: "Easy Spanish" })).toBeChecked();
    expect(channels).toHaveBeenCalledTimes(1);
  });
});

describe("the channel catalogue", () => {
  it("folds every language at first, and opens and closes each on its own", async () => {
    channels.mockResolvedValue([
      channel(), channel({ id: "ruina", name: "La Ruina", section_name: "Live comedy", enabled: false }),
      channel({ source_language: "en", id: "bbc", name: "BBC", section_name: "News", enabled: false })
    ]);
    channelPage();
    const spanish = await screen.findByRole("button", { name: /Spanish/ });
    const english = screen.getByRole("button", { name: /English/ });
    expect([spanish, english].map((row) => row.getAttribute("aria-expanded"))).toEqual(["false", "false"]);
    expect(spanish).toHaveTextContent("1 of 2 on");
    expect(english).toHaveTextContent("0 of 1 on");
    expect(screen.queryAllByRole("switch")).toHaveLength(0);

    fireEvent.click(spanish);
    expect(screen.getAllByRole("switch").map((one) => one.getAttribute("aria-label"))).toEqual(["Easy Spanish", "La Ruina"]);
    fireEvent.click(english);
    expect(screen.getByRole("switch", { name: "BBC" })).toBeTruthy();
    fireEvent.click(spanish);
    expect(screen.getAllByRole("switch").map((one) => one.getAttribute("aria-label"))).toEqual(["BBC"]);
  });

  it("groups by section within a language, and does not repeat the language on every row", async () => {
    channels.mockResolvedValue([
      channel(),
      channel({ id: "linguriosa", name: "Linguriosa", enabled: false }),
      channel({ source_language: "en", id: "bbc", name: "BBC", section_name: "News", enabled: false })
    ]);
    channelPage();
    await unfold();
    await unfold("English");

    const group = await screen.findByRole("region", { name: "Language learning" });
    expect(screen.getByRole("region", { name: "News" })).toBeTruthy();
    expect(within(group).getByText("1 of 2 on")).toBeTruthy();
    // The row says the variety and the style, and nothing about the language.
    expect(within(group).getAllByText("Spain, Mexico · conversation")).toHaveLength(2);
    expect(within(group).queryByText(/\bes\b/)).toBeNull();
  });

  it("orders the languages by name rather than by code, each with its flag", async () => {
    channels.mockResolvedValue(["nl", "es", "zh", "ar"].map((source_language) => channel({ source_language })));
    channelPage();
    await screen.findByRole("button", { name: /Spanish/ });
    expect(screen.getAllByRole("button", { expanded: false }).map((row) => row.querySelector(".pref-label")!.textContent))
      .toEqual(["🇪🇬 Arabic", "🇨🇳 Chinese", "🇳🇱 Dutch", "🇪🇸 Spanish"]);
  });

  it("leaves out the hint of a channel that has no labels", async () => {
    channels.mockResolvedValue([channel({ varieties: null, speech_style: null })]);
    channelPage();
    await unfold();
    expect((await screen.findByRole("switch", { name: "Easy Spanish" })).closest(".pref-row")!.querySelector(".pref-hint")).toBeNull();
  });

  it("counts what is on", async () => {
    channels.mockResolvedValue([
      channel(), channel({ id: "b", name: "B", enabled: false }), channel({ id: "c", name: "C", enabled: false })
    ]);
    channelPage();
    expect(await screen.findByRole("button", { name: "🇪🇸 Spanish 1 of 3 on" })).toBeTruthy();
  });

  it("names each of the corpus's own sections", async () => {
    channels.mockResolvedValue([
      channel(),
      channel({ id: "ruina", name: "La Ruina", section_name: "Live comedy", enabled: false })
    ]);
    channelPage();
    await unfold();
    expect(await screen.findByRole("region", { name: /Language learning/ })).toBeTruthy();
    expect(screen.getByRole("region", { name: /Live comedy/ })).toBeTruthy();
  });

  it("opens the channel itself, to watch some of it", async () => {
    channels.mockResolvedValue([channel()]);
    channelPage();
    await unfold();
    const link = await screen.findByRole("link", { name: "Watch Easy Spanish" }) as HTMLAnchorElement;
    expect(link.href).toBe("https://www.youtube.com/@EasySpanish/videos");
    expect(link.target).toBe("_blank");
    expect(link.rel).toContain("noreferrer");
  });

  it("switches a channel through the corpus service rather than storing anything", async () => {
    channels.mockResolvedValue([channel()]);
    channelPage();
    await unfold();
    fireEvent.click(await screen.findByRole("switch", { name: "Easy Spanish" }));
    await waitFor(() => expect(setChannelEnabled).toHaveBeenCalledWith("es", "easy-spanish", false));
  });

  it("asks in the channel's own row before removing it, and Cancel sends nothing", async () => {
    channels.mockResolvedValue([channel(), channel({ id: "ruina", name: "La Ruina" })]);
    channelPage();
    await unfold();
    fireEvent.click(await screen.findByRole("button", { name: "Remove Easy Spanish" }));
    expect(screen.getByText("Remove Easy Spanish?")).toBeTruthy();
    expect(screen.getByText("Its downloaded captions are deleted. Clips saved on your words stay.")).toBeTruthy();
    expect(screen.queryByRole("switch", { name: "Easy Spanish" })).toBeNull();
    expect(screen.getByRole("switch", { name: "La Ruina" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByRole("switch", { name: "Easy Spanish" })).toBeTruthy();
    expect(removeChannel).not.toHaveBeenCalled();
  });

  it("removes that channel, and not one with its identifier in another language", async () => {
    channels.mockResolvedValue([channel(), channel({ source_language: "en", name: "Easy English" })]);
    removeChannel.mockResolvedValue({ videos_deleted: 3 });
    channelPage();
    await unfold();
    await unfold("English");
    fireEvent.click(await screen.findByRole("button", { name: "Remove Easy Spanish" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    await waitFor(() => expect(screen.queryByText(/Easy Spanish/)).toBeNull());
    expect(removeChannel).toHaveBeenCalledWith("es", "easy-spanish");
    expect(screen.getByRole("switch", { name: "Easy English" })).toBeTruthy();
  });

  it("keeps the channel and says why when the corpus refuses", async () => {
    const sentence = "The corpus is being updated. Remove the channel when the update has finished.";
    channels.mockResolvedValue([channel()]);
    removeChannel.mockRejectedValue(new SpeechRetrievalApiError(
      new Response(null, { status: 409 }), { error: { code: "corpus_busy", message: sentence } }));
    channelPage();
    await unfold();
    fireEvent.click(await screen.findByRole("button", { name: "Remove Easy Spanish" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith(sentence));
    expect(screen.getByRole("button", { name: "Remove" })).toBeEnabled();
  });

  it("says that a change waits for the next update, and that saved clips stay", async () => {
    channels.mockResolvedValue([channel()]);
    channelPage();
    expect(await screen.findByText(/next update\. Clips you already saved stay/)).toBeTruthy();
  });

  it("adds a channel to the corpus's own catalogue", async () => {
    channels.mockResolvedValue([channel()]);
    addChannel.mockResolvedValue(channel({ id: "linguriosa", name: "Linguriosa" }));
    channelPage();

    fireEvent.click(await screen.findByRole("button", { name: "Add a channel…" }));
    const fields: [string, string][] = [
      ["Language", "es"], ["Section", "learning"], ["Identifier", "linguriosa"],
      ["Name", "Linguriosa"], ["URL", "https://www.youtube.com/@Linguriosa/videos"]
    ];
    fields.forEach(([label, value]) =>
      fireEvent.change(screen.getByLabelText(label), { target: { value } }));
    fireEvent.click(screen.getByRole("button", { name: "Add channel" }));

    await waitFor(() => expect(addChannel).toHaveBeenCalledWith({
      source_language: "es", section_id: "learning", id: "linguriosa", name: "Linguriosa",
      url: "https://www.youtube.com/@Linguriosa/videos", enabled: true
    }));
    // Its language opens, so what was added is on screen.
    expect(await screen.findByRole("link", { name: "Watch Linguriosa" })).toBeTruthy();
  });
});


describe("the last update", () => {
  const job = (state: string) => ({
    id: "job000000000001", ownerId: "owner0000000001", parentId: null, kind: "corpus.update",
    subject: { kind: "corpus", id: "corpus" }, input: {}, state, trigger: "manual",
    steps: [], rerun: false, cancelRequested: false, dismissed: false, error: null,
    message: null, notBefore: null, createdAt: "2026-12-28T10:00:00.000Z", startedAt: null, finishedAt: null
  }) as unknown as Job;
  afterEach(() => { jobStream.apply({ ...job("done"), dismissed: true }); });

  it("says what it brought and that YouTube refused", async () => {
    panel();
    expect(await screen.findByText(/^(Today|Last night): 14 new videos$/)).toBeTruthy();
    expect(screen.getByText(/YouTube refused, so it stopped early/)).toBeTruthy();
  });

  it("asks for one update however often Update now is pressed, and reads the result when it ends", async () => {
    enqueueJob.mockResolvedValue(job("running"));
    panel();
    fireEvent.click(await screen.findByRole("button", { name: "Update now" }));
    await waitFor(() => expect(enqueueJob).toHaveBeenCalledWith({
      kind: "corpus.update", subject: { kind: "corpus", id: "corpus" }
    }));
    expect(await screen.findByRole("button", { name: "Updating…" })).toBeDisabled();
    const before = clipGrowth.mock.calls.length;
    act(() => jobStream.apply(job("done")));
    expect(await screen.findByRole("button", { name: "Update now" })).toBeEnabled();
    await waitFor(() => expect(clipGrowth.mock.calls.length).toBe(before + 1));
  });

  it("knows the nightly run only while it is at the corpus", async () => {
    const nightly = (state: string) => ({
      ...job("running"), kind: "nightly", subject: { kind: "schedule", id: "nightly" },
      steps: [{ name: "corpus.update", state }, { name: "backup", state: "pending" }]
    }) as unknown as Job;
    act(() => jobStream.apply(nightly("waiting")));
    panel();
    expect(await screen.findByRole("button", { name: "Updating…" })).toBeDisabled();
    act(() => jobStream.apply(nightly("done")));
    expect(await screen.findByRole("button", { name: "Update now" })).toBeEnabled();
    act(() => jobStream.apply({ ...nightly("done"), dismissed: true }));
  });
});

describe("the nights", () => {
  it("shows a number a night, and what the newest brought until another is tapped", async () => {
    panel();
    const chart = await screen.findByRole("group", { name: "New videos per night" });
    const bars = within(chart).getAllByRole("button");
    expect(bars.map((bar) => bar.textContent)).toEqual(["20026 Dec", "27 Dec", "114Today"]);
    expect(screen.getByText("Monday 28 December: 114 new videos, 572 in all")).toBeTruthy();
    expect(screen.getByText("Arabic 11, Spanish 33. YouTube refused, so the update stopped early.")).toBeTruthy();
    // Only the refused night carries the mark, so it is not told by its colour alone.
    expect(bars.map((bar) => bar.querySelector(".night-mark") !== null)).toEqual([false, false, true]);

    fireEvent.click(bars[1]);
    expect(screen.getByText("No update ran.")).toBeTruthy();
    fireEvent.keyDown(bars[1], { key: "ArrowLeft" });
    expect(screen.getByText("Saturday 26 December: 200 new videos, 358 in all")).toBeTruthy();
    expect(bars[0]).toHaveFocus();
  });
});

describe("the two numbers", () => {
  const languages = [{ language: "es", videos: 325 }, { language: "ja", videos: 0 }];
  const nightly = () => screen.findByRole("textbox", { name: "New videos per night" });

  it("saves on leaving the field and not on each digit, while the estimate follows the typing", async () => {
    saveClipGrowth.mockResolvedValue({ nightlyVideos: 100, videosPerLanguage: null });
    panel({ languages });
    expect(await screen.findByText("About 100 per language each night; 1,500 in about 14 nights.")).toBeTruthy();
    const field = await nightly();
    fireEvent.change(field, { target: { value: "100" } });
    expect(screen.getByText("About 50 per language each night; 1,500 in about 30 nights.")).toBeTruthy();
    expect(saveClipGrowth).not.toHaveBeenCalled();
    fireEvent.blur(field);
    await waitFor(() => expect(saveClipGrowth).toHaveBeenCalledWith({ nightlyVideos: 100 }));
    expect(field).toHaveValue("100");
    // The other number is nobody's choice yet, and stays the corpus's own.
    expect(screen.getByRole("textbox", { name: "Videos per language" })).toHaveValue("1500");
  });

  it.each(["", "0", "1001", "12.5", "many"])("marks %j, says the range and sends nothing", async (typed) => {
    panel({ languages });
    const field = await nightly();
    fireEvent.change(field, { target: { value: typed } });
    fireEvent.blur(field);
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("A whole number from 1 to 1,000")).toBeTruthy();
    expect(saveClipGrowth).not.toHaveBeenCalled();
  });

  it("puts the old number back when the server does not take the new one", async () => {
    saveClipGrowth.mockRejectedValue(new Error("offline"));
    panel({ languages });
    const field = await nightly();
    fireEvent.change(field, { target: { value: "50" } });
    fireEvent.blur(field);
    await waitFor(() => expect(notify).toHaveBeenCalledWith("That change was not saved."));
    expect(field).toHaveValue("200");
  });
});

describe("a corpus that is slow or gone", () => {
  it("is still loading when it was only slow, and is asked again by itself", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      serve({ reachable: false, error: "slow" });
      render(<Harness />);
      expect(await screen.findByText("Still loading…")).toBeTruthy();
      expect(screen.queryByText(/not answering/)).toBeNull();
      serve();
      await act(async () => { await vi.advanceTimersByTimeAsync(3_100); });
      expect(await screen.findByText(/251 videos/)).toBeTruthy();
    } finally { vi.useRealTimers(); }
  });

  it.each([["slow", false], ["unreachable", true]])("keeps the last known numbers when it is %s", async (error, noticed) => {
    serve();
    const { unmount } = render(<Harness />);
    await screen.findByText(/251 videos/);
    unmount();
    serve({ reachable: false, error });
    render(<Harness />);
    await waitFor(() => expect(clipCorpus).toHaveBeenCalledTimes(2));
    if (noticed) expect(await screen.findByText(/not answering/)).toBeTruthy();
    else expect(screen.queryByText(/not answering/)).toBeNull();
    expect(screen.getByText(/251 videos/)).toBeTruthy();
  });
});

describe("whether the player translates a clip", () => {
  /* The one part of this deployment that can go quiet without complaining: the player shows the same
     grey sentence whatever the reason. When it works there is nothing to do, so nothing is said. */

  it("says so only when it is off", async () => {
    panel({ translation: { available: false } });
    expect(await screen.findByText("Translated in the player")).toBeTruthy();
  });

  it("says nothing when it works", async () => {
    panel({ translation: { available: true } });
    await screen.findByText(/251 videos/);
    expect(screen.queryByText("Translated in the player")).toBeNull();
  });
});
