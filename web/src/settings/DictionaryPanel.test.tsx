import { features, learnFeatures } from "../features";
import { IDBFactory } from "fake-indexeddb";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { backendSession, type Job, type RemoteDictionary } from "../api";
import { jobStream } from "../jobs";
import type { ReplicaSnapshot } from "../repository";
import { DictionaryOffers } from "./dictionaryInstall";
import DictionaryPanel from "./DictionaryPanel";
import * as dictionaries from "../dictionaries";
import { forgetServerSettings } from "./cache";
import * as store from "../dictionaryStore";
import sample from "../testFixtures/sampleDictionary.json";

const remote = (id: string, overrides: Partial<RemoteDictionary> = {}): RemoteDictionary => ({
  id, name: id, sourceLang: "es", targetLang: "en", tier: "fields", licence: "CC BY-SA 4.0",
  attribution: "Wiktionary contributors.", entryCount: 834245, keyCount: 865202,
  blobBytes: 20 * 2 ** 20, indexBytes: 8 * 2 ** 20, schemaVersion: 1, ...overrides
});

function panel(snapshot: ReplicaSnapshot | null = null, onNotify: (message: string) => void = () => {}) {
  return render(<DictionaryPanel snapshot={snapshot} onNotify={onNotify} />);
}

/** A replica holding only these languages' vocabularies. */
const learning = (...languages: string[]) => ({
  vocabularies: languages.map((language, order) => ({
    id: `vocabulary${order}`, language, definitionLang: language, glossLangs: ["en"], order, deleted: false
  }))
}) as unknown as ReplicaSnapshot;

const installing = (id: string, changes: Partial<Job> = {}): Job => ({
  id: "job000000000001", ownerId: "owner0000000001", parentId: null, kind: "dictionary.install",
  subject: { kind: "dictionary", id }, input: {}, state: "running", trigger: "manual",
  steps: [{ name: "dictionary.install", state: "running" }], rerun: false, cancelRequested: false, dismissed: false,
  error: null, message: null, notBefore: null, createdAt: "2026-12-27T10:00:00.000Z", startedAt: null,
  finishedAt: null, ...changes
});

/** The row as it is now: it is another element once there is something to switch on. */
const cedict = () => rowOf(screen.getByText("CC-CEDICT"));

/** `closest` is typed as `Element`, and `within` wants an `HTMLElement`. */
const rowOf = (element: HTMLElement): HTMLElement =>
  element.closest(".pref-row") as HTMLElement;

describe("the Dictionaries pane", () => {
  beforeEach(() => {
    localStorage.clear();
    forgetServerSettings();
    learnFeatures({ ...features(), dictionaries: true });
    vi.spyOn(store, "storageReport").mockResolvedValue({
      usedBytes: 30 * 2 ** 20, quotaBytes: 4 * 2 ** 30, persisted: true
    });
    vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [] });
  });

  afterEach(() => {
    jobStream.apply(installing("cc-cedict", { state: "done", createdAt: "2026-12-28T00:00:00.000Z" }));
    jobStream.forget("dictionary.install", "cc-cedict");
    vi.restoreAllMocks();
  });

  it("groups by language and shows a licence on every row", async () => {
    panel();
    const spanish = await screen.findByRole("heading", { name: /Spanish/i });
    const group = spanish.parentElement!;
    expect(within(group).getAllByText(/CC BY-SA 4\.0/).length).toBeGreaterThan(0);
  });

  it("shows what this device holds and whether that storage is safe", async () => {
    panel();
    expect(await screen.findByText(/Nothing stored on this device/i)).toBeInTheDocument();
    expect(screen.getByText(/protected from being cleared/i)).toBeInTheDocument();
  });

  it("reports headroom rather than a usage figure the browser has not caught up with", async () => {
    // Measured on WebKit: estimate().usage stays at zero right after a 40 MiB write, so quoting it
    // back would tell someone holding dictionaries that they are holding nothing.
    vi.spyOn(store, "storageReport").mockResolvedValue({
      usedBytes: 0, quotaBytes: 78 * 2 ** 30, persisted: true
    });
    panel();
    expect(await screen.findByText(/About 78\.0 GB available/i)).toBeInTheDocument();
    expect(screen.queryByText(/of about .* used/i)).toBeNull();
  });

  it("quotes the browser's usage when it is believable", async () => {
    vi.spyOn(store, "storageReport").mockResolvedValue({
      usedBytes: 30 * 2 ** 20, quotaBytes: 4 * 2 ** 30, persisted: true
    });
    panel();
    expect(await screen.findByText(/30 MB of about 4\.0 GB used/i)).toBeInTheDocument();
  });

  it("warns when the browser may clear the storage again", async () => {
    vi.spyOn(store, "storageReport").mockResolvedValue({
      usedBytes: null, quotaBytes: null, persisted: false
    });
    panel();
    expect(await screen.findByText(/may clear its storage/i)).toBeInTheDocument();
    expect(screen.getByText(/does not say how much room/i)).toBeInTheDocument();
  });

  it("remembers switching a dictionary off for this device", async () => {
    vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [remote("cc-cedict")] });
    panel();
    await screen.findByText("CC-CEDICT");
    await waitFor(() => within(cedict()).getByRole("switch"));
    // Everything usable is on to begin with, so the switch that means anything is the one off.
    expect(dictionaries.isEnabled("cc-cedict")).toBe(true);
    fireEvent.click(within(cedict()).getByRole("switch"));
    await waitFor(() => expect(dictionaries.isEnabled("cc-cedict")).toBe(false));
    fireEvent.click(within(cedict()).getByRole("switch"));
    await waitFor(() => expect(dictionaries.isEnabled("cc-cedict")).toBe(true));
  });

  it("offers to install a published one the server does not have, with its size and nothing to switch on", async () => {
    panel();
    await screen.findByText("CC-CEDICT");
    expect(await waitFor(() => within(cedict()).getByRole("button", { name: /^Install/ }))).toBeEnabled();
    expect(within(cedict()).getByText(/CC BY-SA 4\.0 · \d+ MB/)).toBeInTheDocument();
    expect(within(cedict()).queryByRole("switch")).toBeNull();
    expect(within(cedict()).queryByRole("button", { name: /^store$/i })).toBeNull();
  });

  it("follows the server's work, and shows the dictionary once it is there", async () => {
    const list = vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [] });
    const asked = vi.spyOn(backendSession, "enqueueJob").mockResolvedValue(installing("cc-cedict", { state: "queued" }));
    const said = vi.fn();
    panel(null, said);
    await screen.findByText("CC-CEDICT");
    fireEvent.click(await waitFor(() => within(cedict()).getByRole("button", { name: /^Install/ })));
    expect(asked).toHaveBeenCalledWith({ kind: "dictionary.install", subject: { kind: "dictionary", id: "cc-cedict" } });
    expect(await waitFor(() => within(cedict()).getByRole("button", { name: /^Cancel/ }))).toBeEnabled();

    act(() => jobStream.apply(installing("cc-cedict", {
      steps: [{ name: "dictionary.install", state: "running", done: 43, total: 100 }] })));
    expect(within(cedict()).getByText(/· 43%/)).toBeInTheDocument();

    list.mockResolvedValue({ dictionaries: [remote("cc-cedict", { fromRelease: true })] });
    act(() => jobStream.apply(installing("cc-cedict", { state: "done" })));
    expect(await waitFor(() => within(cedict()).getByRole("switch"))).toBeChecked();
    expect(said).toHaveBeenCalledWith("CC-CEDICT is installed.");
  });

  it("says why an installation failed, and tries again", async () => {
    const asked = vi.spyOn(backendSession, "enqueueJob").mockResolvedValue(installing("cc-cedict"));
    panel();
    await screen.findByText("CC-CEDICT");
    act(() => jobStream.apply(installing("cc-cedict", { state: "failed", steps: [{
      name: "dictionary.install", state: "failed", error: "disk_full", message: "The disk is full." }] })));
    expect(within(cedict()).getByText(/The disk is full\./)).toBeInTheDocument();
    fireEvent.click(await waitFor(() => within(cedict()).getByRole("button", { name: /^Try again/ })));
    expect(asked).toHaveBeenCalledTimes(1);
  });

  it("lets the server drop only what Settings put there", async () => {
    vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [
      remote("cc-cedict", { fromRelease: true, builtAt: "2030-01-01T00:00:00Z" }), remote("jmdict-eng"), remote("moedict-zh")] });
    const removed = vi.spyOn(backendSession, "removeDictionary").mockResolvedValue({ dictionaries: [remote("jmdict-eng")] });
    panel();
    await screen.findByText("CC-CEDICT");
    const button = await screen.findByRole("button", { name: "Remove cc-cedict from the server" });
    expect(screen.getAllByRole("button", { name: /from the server$/ })).toHaveLength(1);
    expect(within(cedict()).queryByRole("button", { name: /remove/i })).toBeNull();
    for (const name of [/^JMdict/, /重編國語辭典|MOE|Moedict/i]) {
      const other = rowOf(screen.getAllByText(name)[0]);
      expect(within(other).getByRole("button", { name: "Store" })).toBeInTheDocument();
      expect(within(other).queryByRole("button", { name: /remove|update/i })).toBeNull();
    }
    fireEvent.click(button);
    expect(removed).toHaveBeenCalledWith("cc-cedict");
    await waitFor(() => within(cedict()).getByRole("button", { name: /^Install/ }));
  });

  it("offers the release's newer copy of one that came from it", async () => {
    vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [
      remote("cc-cedict", { fromRelease: true, builtAt: "2020-01-01T00:00:00Z" }),
      remote("jmdict-eng", { builtAt: "2020-01-01T00:00:00Z" })] });
    const asked = vi.spyOn(backendSession, "enqueueJob").mockResolvedValue(installing("cc-cedict"));
    panel();
    await screen.findByText("CC-CEDICT");
    fireEvent.click(await waitFor(() => within(cedict()).getByRole("button", { name: /^Update/ })));
    expect(asked).toHaveBeenCalledTimes(1);
    expect(within(rowOf(screen.getByText(/^JMdict/))).queryByRole("button", { name: /^Update/ })).toBeNull();
  });

  it("has nothing to store when the server is on this computer", async () => {
    vi.spyOn(dictionaries, "serverIsHere").mockReturnValue(true);
    vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [remote("cc-cedict", { fromRelease: true })] });
    panel();
    await screen.findByText("CC-CEDICT");
    expect(await waitFor(() => within(cedict()).getByRole("button", { name: "Remove" }))).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Store" })).toBeNull();
    expect(screen.getByText("1 dictionary installed")).toBeInTheDocument();
    expect(screen.queryByText(/clear its storage|on this device$/i)).toBeNull();
  });

  it("leaves out what nobody holds and nobody publishes", async () => {
    panel();
    await screen.findByText("CC-CEDICT");
    expect(screen.queryByText(/FreeDict/)).toBeNull();
    expect(screen.queryByText(/ECDICT/)).toBeNull();
  });

  it("puts the languages the person keeps first, and the rest behind one row", async () => {
    panel(learning("pl", "de"));
    await screen.findByRole("heading", { name: /Polish/ });
    const headings = () => screen.getAllByRole("heading").map((one) => one.textContent);
    expect(headings()).toEqual([
      expect.stringContaining("Polish"), expect.stringContaining("German"), expect.stringContaining("Any language")]);
    fireEvent.click(screen.getByRole("button", { name: /More languages/ }));
    expect(headings().some((one) => one?.includes("Spanish"))).toBe(true);
  });

  it("offers a dictionary for a vocabulary's language until the server has one", async () => {
    const list = vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({ dictionaries: [remote("kaikki-de-en", { sourceLang: "de" })] });
    const shown = render(<DictionaryOffers snapshot={learning("es", "de")} onNotify={() => {}} />);
    expect(await screen.findByText("Wiktionary Spanish (English definitions)")).toBeInTheDocument();
    expect(screen.queryByText(/German/)).toBeNull();
    shown.unmount();
    forgetServerSettings();
    list.mockResolvedValue({ dictionaries: [remote("kaikki-es-en")] });
    const { container } = render(<DictionaryOffers snapshot={learning("es")} onNotify={() => {}} />);
    await waitFor(() => expect(list).toHaveBeenCalledTimes(2));
    expect(container).toBeEmptyDOMElement();
  });

  it("offers only those looked up on the web when the server has no place for the rest", async () => {
    learnFeatures({ ...features(), dictionaries: false });
    panel();
    await screen.findByRole("heading", { name: /Spanish/i });
    expect(screen.queryByText("CC-CEDICT")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^store$/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/stored on this device|clear its storage/i)).not.toBeInTheDocument();
    expect(screen.getAllByRole("switch").length).toBeGreaterThan(0);
  });

  it("offers to store one the server does have", async () => {
    vi.spyOn(backendSession, "listDictionaries")
      .mockResolvedValue({ dictionaries: [remote("cc-cedict")] });
    panel();
    await screen.findByText("CC-CEDICT");
    await waitFor(() =>
      expect(within(cedict()).getByRole("button", { name: /^store$/i })).toBeEnabled());
    expect(within(cedict()).getByText(/on your server/i)).toBeInTheDocument();
  });

  it("says a dictionary is stored here, with its size, and offers to remove it", async () => {
    // Installed for real through the service, because the pane reads the store the service writes;
    // mocking the store after import would only prove the mock works.
    Object.defineProperty(globalThis, "indexedDB", { configurable: true, value: new IDBFactory() });
    vi.spyOn(backendSession, "dictionaryFileUrl")
      .mockImplementation((id, extension) => `https://acervo.example.com/${id}.${extension}`);
    vi.spyOn(backendSession, "dictionaryHeaders").mockReturnValue({});
    vi.spyOn(globalThis, "fetch").mockImplementation((async (url: string) => {
      const name = String(url).split("/").pop()!;
      const extension = name.split(".").pop()!;
      const body = extension === "json"
        ? new TextEncoder().encode(JSON.stringify({ ...sample.metadata, id: "cc-cedict", name: "CC-CEDICT" }))
        : Uint8Array.from(atob(sample[extension as "dict" | "idx"]), (c) => c.charCodeAt(0));
      return {
        ok: true, status: 200, headers: new Headers(),
        blob: async () => new Blob([body]),
        text: async () => new TextDecoder().decode(body)
      } as unknown as Response;
    }) as typeof fetch);

    await dictionaries.install("cc-cedict");
    try {
      panel();
      await screen.findByText("CC-CEDICT");
      await waitFor(() => expect(within(cedict()).getByText(/Stored ·/)).toBeInTheDocument());
      expect(within(cedict()).getByRole("button", { name: /^remove$/i })).toBeInTheDocument();
      expect(within(cedict()).queryByRole("button", { name: /^store$/i })).toBeNull();
      expect(within(cedict()).queryByRole("button", { name: /^update$/i })).toBeNull();
    } finally {
      await dictionaries.uninstall("cc-cedict");
    }
  });

  it("gives a link-out an address and nothing to switch on", async () => {
    panel();
    const row = rowOf(await screen.findByText(/Diccionario de la lengua española/i));
    expect(within(row).queryByRole("switch")).toBeNull();
    expect(within(row).getByRole("link", { name: /open/i }))
      .toHaveAttribute("href", "https://dle.rae.es/");
  });

  it("says an online source needs no download", async () => {
    panel();
    const row = rowOf(await screen.findByText(/Free Dictionary API/i));
    expect(within(row).getByText(/Looked up as you need it/i)).toBeInTheDocument();
    expect(within(row).queryByRole("button", { name: /^store$/i })).toBeNull();
  });

  it("offers a newer copy the server has, and replaces the stored one with it", async () => {
    forgetServerSettings();
    const stored = { ...sample.metadata, id: "cc-cedict", name: "CC-CEDICT", tier: "fields" as const };
    let copy = { id: "cc-cedict", metadata: stored, installedAt: "", bytes: 20 };
    vi.spyOn(dictionaries, "installed").mockImplementation(async () => [copy]);
    const install = vi.spyOn(dictionaries, "install").mockImplementation(async () =>
      (copy = { ...copy, metadata: { ...stored, builtAt: "2026-12-27T00:00:00Z" } }));
    vi.spyOn(backendSession, "listDictionaries").mockResolvedValue({
      dictionaries: [remote("cc-cedict", { builtAt: "2026-12-27T00:00:00Z" })] });
    panel();
    await screen.findByText("CC-CEDICT");
    fireEvent.click(await waitFor(() => within(cedict()).getByRole("button", { name: "Update" })));
    await waitFor(() => expect(within(cedict()).queryByRole("button", { name: "Update" })).toBeNull());
    expect(install).toHaveBeenCalledTimes(1);
    expect(within(cedict()).getByRole("button", { name: "Remove" })).toBeInTheDocument();
  });
});
