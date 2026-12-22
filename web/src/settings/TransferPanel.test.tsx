import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { strToU8, zipSync } from "fflate";
import { backendSession } from "../api";
import { MemoryDatabase } from "../localDatabase";
import { LocalAcervoRepository, repository, type ReplicaSnapshot } from "../repository";
import { SPANISH, testGraph, TEST_OWNER } from "../testGraph";
import { fakeRemote, type FakeRemote } from "../testRemote";
import { syncEngine } from "../sync";
import { exportBundle } from "../transfer";
import { IMPORT_STOPPED } from "../importRun";
import { ExportPanel, forgetImport, ImportPanel } from "./TransferPanel";

const AT = "2026-09-01T12:00:00.000Z";

const snapshotOf = (): ReplicaSnapshot => ({
  ...testGraph(), ready: true, ownerId: TEST_OWNER, deviceId: "device000000001",
  datasetId: "dataset00000001", cursor: 9, lastPulledAt: null, lastWroteAt: null, persistent: true
});

/** jsdom's File has no `arrayBuffer`, which every browser and the WKWebView host do have. */
function fileOf(bytes: Uint8Array, name: string): File {
  const file = new File([bytes as unknown as BlobPart], name);
  Object.defineProperty(file, "arrayBuffer", {
    value: () => Promise.resolve(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength))
  });
  return file;
}

function bundleFile(name = "acervo-all-2026-09-01.zip"): File {
  const archive: Record<string, Uint8Array> = {};
  exportBundle(testGraph(), { vocabularyId: "all", markdown: false, images: false, pronunciations: false, stories: false, loops: false }, AT)
    .forEach((file) => { archive[file.path] = strToU8(file.text); });
  return fileOf(zipSync(archive), name);
}

/** The same bundle with a picture beside a word file, the way an export with pictures writes it. */
function bundleWithPicture(): File {
  const archive: Record<string, Uint8Array> = {};
  exportBundle(testGraph(), { vocabularyId: "all", markdown: false, images: false, pronunciations: false, stories: false, loops: false }, AT)
    .forEach((file) => { archive[file.path] = strToU8(file.text); });
  archive["media/spanish/picar-1.webp"] = new Uint8Array([1, 2, 3]);
  return fileOf(zipSync(archive), "acervo-all-2026-09-01.zip");
}

/** The same bundle with its story, the way an export with stories writes it, and the story's picture. */
function bundleWithStory(): File {
  const archive: Record<string, Uint8Array> = {};
  exportBundle(testGraph(), { vocabularyId: "all", markdown: false, images: false, pronunciations: false, stories: true, loops: false }, AT)
    .forEach((file) => { archive[file.path] = strToU8(file.text); });
  archive["stories/spanish/la-balsa-que-picaba/part-1.webp"] = new Uint8Array([1, 2, 3]);
  return fileOf(zipSync(archive), "acervo-all-2026-09-01.zip");
}

/** The same bundle with its loop and the loop's track, the way an export with loops writes it. */
function bundleWithLoop(): File {
  const archive: Record<string, Uint8Array> = {};
  exportBundle(testGraph(), { vocabularyId: "all", markdown: false, images: false, pronunciations: false, stories: false, loops: true }, AT,
    new Map([["loopmorning0001", null]]))
    .forEach((file) => { archive[file.path] = strToU8(file.text); });
  archive["loops/spanish/picar-la-balsa.mp3"] = new Uint8Array([0x49, 0x44, 0x33]);
  return fileOf(zipSync(archive), "acervo-all-2026-09-01.zip");
}

/* jsdom has neither of these, and the export path is exactly the code that needs them. */
let saved: { name: string; blob: Blob } | null = null;
beforeEach(() => {
  saved = null;
  URL.createObjectURL = vi.fn(() => "blob:acervo");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    saved = { name: this.download, blob: new Blob() };
  });
});
afterEach(() => vi.restoreAllMocks());

describe("the export panel", () => {
  it("offers every vocabulary the replica holds, and all of them together", () => {
    render(<ExportPanel snapshot={snapshotOf()} />);
    const options = within(screen.getByRole("combobox")).getAllByRole("option");
    expect(options.map((option) => option.textContent)).toEqual([
      "All vocabularies", "Spanish · 3 entries", "English · 1 entry"
    ]);
  });

  it("carries the stories by default, saying how many and how large", () => {
    render(<ExportPanel snapshot={snapshotOf()} />);
    const stories = screen.getByRole("switch", { name: "Include stories" });
    expect(stories).toBeChecked();
    expect(screen.getByText("1 story, about 3 MB, read from the server")).toBeInTheDocument();
  });

  it("carries the loops by default, saying how many and how large", () => {
    render(<ExportPanel snapshot={snapshotOf()} />);
    expect(screen.getByRole("switch", { name: "Include loops" })).toBeChecked();
    expect(screen.getByText("1 loop, about 5 MB, read from the server")).toBeInTheDocument();
  });

  it("writes a file named after what is in it", async () => {
    render(<ExportPanel snapshot={snapshotOf()} />);
    fireEvent.click(screen.getByRole("button", { name: "Export…" }));
    // Not synchronous any more: the clips this device does not hold are fetched before it is zipped.
    await waitFor(() => expect(saved!.name).toMatch(/^acervo-all-\d{4}-\d{2}-\d{2}\.zip$/));

    fireEvent.change(screen.getByRole("combobox"), { target: { value: SPANISH } });
    fireEvent.click(screen.getByRole("button", { name: "Export…" }));
    await waitFor(() => expect(saved!.name).toMatch(/^acervo-spanish-\d{4}-\d{2}-\d{2}\.zip$/));
  });
});

describe("the import panel", () => {
  let server: FakeRemote;
  // The window's last import is kept past its panel, so each test starts with none.
  afterEach(() => forgetImport());
  beforeEach(async () => {
    // The panel reads through the shared repository, the way every other surface does.
    Object.assign(repository, new LocalAcervoRepository(new MemoryDatabase()));
    await repository.load(TEST_OWNER);
    server = fakeRemote();
    repository.attachRemote(server);
    // The server's side of an import: the zip received, the plan written, and the pull that brings it in.
    vi.spyOn(backendSession, "uploadImport").mockImplementation(async (_file, onProgress) => {
      onProgress(1);
      return "upload000000001";
    });
    vi.spyOn(backendSession, "applyImport").mockImplementation(async (_device, plan) => server.applyImport(plan));
    vi.spyOn(syncEngine, "syncNow").mockImplementation(async () => {
      const { changes, cursor, datasetId } = server.pull();
      await repository.applyRemote(changes, cursor, datasetId);
      return syncEngine.getStatus();
    });
  });

  const choose = async (file: File) => {
    const input = document.querySelector<HTMLInputElement>("input[type=file]")!;
    Object.defineProperty(input, "files", { value: [file], configurable: true });
    fireEvent.change(input);
    await screen.findByText(file.name);
  };

  it("says what a bundle holds before writing any of it", async () => {
    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    await choose(bundleFile());
    expect(screen.getByText("4 entries, 2 topics, 2 vocabularies")).toBeInTheDocument();
    expect(repository.snapshot().lexemes).toEqual([]);
  });

  it("imports the bundle and reports what it did", async () => {
    const changed = vi.fn();
    render(<ImportPanel onChanged={changed} onNotify={() => {}} />);
    await choose(bundleFile());
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));

    expect(await screen.findByText("Import finished")).toBeInTheDocument();
    expect(screen.getByText("4 added, 2 new topics, 2 new vocabularies")).toBeInTheDocument();
    expect(repository.snapshot().lexemes.filter((lexeme) => !lexeme.deleted)).toHaveLength(4);
    expect(changed).toHaveBeenCalled();
    // A bundle naming no file needs no upload.
    expect(backendSession.uploadImport).not.toHaveBeenCalled();
  });

  it("uploads the file as it was picked, and the plan names its pictures by their paths", async () => {
    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    const file = bundleWithPicture();
    await choose(file);
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));

    expect(await screen.findByText("Import finished")).toBeInTheDocument();
    expect(vi.mocked(backendSession.uploadImport).mock.calls[0][0]).toBe(file);
    const [, plan, importId] = vi.mocked(backendSession.applyImport).mock.calls[0];
    expect(importId).toBe("upload000000001");
    expect(plan.words.flatMap((word) => word.pictures.map((picture) => picture.path))).toEqual(["media/spanish/picar-1.webp"]);
    expect(screen.getByText(/1 pictures put back/)).toBeInTheDocument();
  });

  it("shows the upload's progress, then that the words are being added", async () => {
    let arrive = (_id: string) => {};
    let written = () => {};
    vi.mocked(backendSession.uploadImport).mockImplementation((_file, onProgress) => new Promise((resolve) => {
      onProgress(0.4);
      arrive = resolve;
    }));
    vi.mocked(backendSession.applyImport).mockImplementation((_device, plan) => new Promise((resolve) => {
      written = () => resolve(server.applyImport(plan));
    }));

    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    await choose(bundleWithPicture());
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));
    expect(await screen.findByText("Uploading 40%")).toBeInTheDocument();
    arrive("upload000000001");
    expect(await screen.findByText("Adding the words…")).toBeInTheDocument();
    written();
    expect(await screen.findByText("Import finished")).toBeInTheDocument();
  });

  it("still shows the words being added to a panel opened again, and says when they are in", async () => {
    let written = () => {};
    vi.mocked(backendSession.applyImport).mockImplementation((_device, plan) => new Promise((resolve) => {
      written = () => resolve(server.applyImport(plan));
    }));
    const notify = vi.fn();
    const { unmount } = render(<ImportPanel onChanged={() => {}} onNotify={notify} />);
    await choose(bundleFile());
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));
    await screen.findByText("Adding the words…");
    // Settings closed, or another page chosen, while the server writes.
    unmount();

    const again = render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    expect(screen.getByText("Adding the words…")).toBeInTheDocument();
    again.unmount();

    written();
    await waitFor(() => expect(notify).toHaveBeenCalledOnce());
    expect(notify.mock.calls[0][0]).toMatch(/^Import finished: 4 words added\.$/);
    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    expect(screen.getByText("Import finished")).toBeInTheDocument();
    expect(screen.getByText("4 added, 2 new topics, 2 new vocabularies")).toBeInTheDocument();
  });

  it("says nothing more when the panel showing the import is still open", async () => {
    const notify = vi.fn();
    render(<ImportPanel onChanged={() => {}} onNotify={notify} />);
    await choose(bundleFile());
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));
    await screen.findByText("Import finished");
    expect(notify).not.toHaveBeenCalled();
  });

  it("stops the upload, adds nothing and says so", async () => {
    vi.mocked(backendSession.uploadImport).mockImplementation((_file, _onProgress, signal) => new Promise((_resolve, reject) => {
      signal!.addEventListener("abort", () => reject(new DOMException("The upload was stopped.", "AbortError")));
    }));

    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    await choose(bundleWithPicture());
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));
    fireEvent.click(await screen.findByRole("button", { name: "Stop" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(IMPORT_STOPPED);
    expect(backendSession.applyImport).not.toHaveBeenCalled();
    expect(repository.snapshot().lexemes).toEqual([]);
    // Back where it was, to try again.
    expect(screen.getByRole("button", { name: "Import 4 entries" })).toBeInTheDocument();
  });

  it("puts a story back whole, after its words, and says so", async () => {
    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    await choose(bundleWithStory());
    expect(screen.getByText("4 entries, 2 topics, 2 vocabularies, 1 story")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));

    expect(await screen.findByText("Import finished")).toBeInTheDocument();
    const [story] = vi.mocked(backendSession.applyImport).mock.calls[0][1].stories;
    expect(story.title).toBe("La balsa que picaba");
    expect(story.parts[0].picture).toBe("stories/spanish/la-balsa-que-picaba/part-1.webp");
    expect(screen.getByText(/1 story added/)).toBeInTheDocument();
  });

  it("puts a loop back whole, with its track, and says so", async () => {
    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    await choose(bundleWithLoop());
    expect(screen.getByText("4 entries, 2 topics, 2 vocabularies, 1 loop")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));

    expect(await screen.findByText("Import finished")).toBeInTheDocument();
    const [loop] = vi.mocked(backendSession.applyImport).mock.calls[0][1].loops;
    expect(loop.items.map((item) => item.sourceText)).toEqual(["picar", "la balsa"]);
    expect(loop.track).toBe("loops/spanish/picar-la-balsa.mp3");
    expect(screen.getByText(/1 loop added/)).toBeInTheDocument();
  });

  it("lists the words it left alone on a second import", async () => {
    const { unmount } = render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    await choose(bundleFile());
    fireEvent.click(screen.getByRole("button", { name: "Import 4 entries" }));
    await screen.findByText("Import finished");
    unmount();

    // The report outlives the panel, until another file is wanted.
    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Import another file" }));
    await choose(bundleFile());
    // As a new vocabulary, each would take a name already shown, so Import waits for another
    // name or for the other choice.
    const go = screen.getByRole("button", { name: "Import 4 entries" });
    expect(go).toBeDisabled();
    expect(screen.getAllByRole("status")[0]).toHaveTextContent(
      "You already have a vocabulary called Spanish. Give this one another name, or add it to yours.");
    screen.getAllByRole("radio", { name: /^Add to / }).forEach((into) => fireEvent.click(into));
    expect(go).toBeEnabled();
    fireEvent.click(go);
    await screen.findByText("Import finished");

    expect(screen.getByText("0 added, 4 already present")).toBeInTheDocument();
    const skipped = within(screen.getByText("Already in your vocabulary").parentElement!);
    expect(skipped.getByText("picar")).toBeInTheDocument();
    expect(repository.snapshot().lexemes.filter((lexeme) => !lexeme.deleted)).toHaveLength(4);
  });

  it("refuses a file that is not an export, and says so", async () => {
    render(<ImportPanel onChanged={() => {}} onNotify={() => {}} />);
    const input = document.querySelector<HTMLInputElement>("input[type=file]")!;
    Object.defineProperty(input, "files", {
      value: [fileOf(strToU8("hello"), "notes.txt")], configurable: true
    });
    fireEvent.change(input);
    expect(await screen.findByRole("alert")).toHaveTextContent(/does not look like an Acervo export/);
  });
});
