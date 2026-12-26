/**
 * A part the server lacks is not shown (`features.ts`): each surface with everything there, and the
 * same surface without. The whole application on a bare server is in `App.test.tsx`.
 */

import { cleanup, fireEvent, render, renderHook, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { backendSession } from "./api";
import { ClipDialog } from "./ClipDialog";
import * as clipCalls from "./clips";
import { features, forgetFeatures, learnFeatures, type Features } from "./features";
import LexemeList from "./LexemeList";
import { useLoopSchema } from "./LoopMusic";
import { MadeHead } from "./MadeList";
import { repository } from "./repository";
import SelectionBar from "./SelectionBar";
import { visibleRows } from "./selectors";
import ActivitySettings from "./settings/ActivitySettings";
import Settings from "./settings/Settings";
import StoryDialog from "./StoryDialog";
import type { SyncStatus } from "./sync";
import { SPANISH, testGraph } from "./testGraph";

const EVERYTHING: Features = { clips: true, loops: true, anki: true, map: true, photo: true, dictionaries: true, backup: true };
const without = (...names: (keyof Features)[]) =>
  learnFeatures({ ...EVERYTHING, ...Object.fromEntries(names.map((name) => [name, false])) });

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("what the server has", () => {
  it("is everything until a server has said otherwise", () => {
    expect(features()).toEqual(EVERYTHING);
  });

  it("is remembered on the device, so a start with the server out of reach opens as it was", () => {
    without("clips", "anki");
    const kept = localStorage.getItem("acervo-features")!;
    forgetFeatures();
    localStorage.setItem("acervo-features", kept);
    expect(features()).toEqual({ ...EVERYTHING, clips: false, anki: false });
  });

  it("is forgotten on signing out, and survives storage nobody can read", () => {
    without("map");
    forgetFeatures();
    expect(features()).toEqual(EVERYTHING);
    forgetFeatures();
    localStorage.setItem("acervo-features", "{not json");
    expect(features()).toEqual(EVERYTHING);
  });
});

describe("without Anki", () => {
  function list() {
    const { rows } = visibleRows(testGraph(), { vocabularyId: SPANISH, topic: "all", query: "", sort: "alpha" });
    return render(<LexemeList rows={rows} languageName="Spanish" topic="all" topicLabel="All words" topicIcon="📖"
      query="" sort="alpha" onSort={vi.fn()} onOpen={vi.fn()} />).container;
  }

  it("a word has no strength bars and the list no Hardest", () => {
    expect(list().querySelector(".strength")).not.toBeNull();
    expect(screen.getByRole("button", { name: "Hardest" })).toBeInTheDocument();
    cleanup();
    without("anki");
    expect(list().querySelector(".strength")).toBeNull();
    expect(screen.queryByRole("button", { name: "Hardest" })).toBeNull();
    expect(screen.getByRole("button", { name: "Recent" })).toBeInTheDocument();
  });

  it("loops and stories are not sorted by it either", () => {
    without("anki");
    render(<MadeHead kind="story" icon="📖" title="Stories" count={2} languageName="Spanish" query=""
      order={{ sort: "recent", setSort: vi.fn(), note: "" }} />);
    expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Recent", "Rarest", "Least played"]);
  });
});

describe("choosing words for a story", () => {
  function pick() {
    vi.spyOn(backendSession, "current").mockReturnValue(null);
    localStorage.setItem("acervo-make-draw", JSON.stringify({ story: { order: "hard", count: 3 } }));
    render(<StoryDialog graph={testGraph()} query={{ vocabularyId: SPANISH, topic: "all", query: "", sort: "recent" }}
      selection={[]} from="scope" deviceId="device000000001" onClose={vi.fn()} onMade={vi.fn()} onNotify={vi.fn()} />);
    return within(screen.getByRole("radiogroup", { name: "Which words" }));
  }

  it("offers no Hard without Anki, even where it was the last choice", () => {
    expect(pick().getByRole("radio", { name: "Hard" })).toHaveAttribute("aria-checked", "true");
    cleanup();
    without("anki");
    const orders = pick();
    expect(orders.queryByRole("radio", { name: "Hard" })).toBeNull();
    expect(orders.getByRole("radio", { name: "Random" })).toHaveAttribute("aria-checked", "true");
  });
});

describe("without the loop generator", () => {
  it("a selection offers a story and no loop", () => {
    render(<SelectionBar words={[{ id: "a", headword: "picar", emoji: "", shortGloss: "" } as never]} language="es"
      name="Spanish" onOpen={vi.fn()} onRemove={vi.fn()} onClear={vi.fn()} onStory={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Make a story from these words" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Make a loop from these words" })).toBeNull();
  });
});

describe("without the clip corpus", () => {
  it("a stored clip is its sentence and a link, asks nobody, and offers no search", async () => {
    without("clips");
    const asked = vi.spyOn(clipCalls, "clipFor");
    const example = testGraph().examples.find((one) => one.origin === "subtitle")!;
    render(<ClipDialog stored={clipCalls.storedClipOf(example)} headword="picar" query="picar" language="es" variety={null}
      glossLang="en" onClose={vi.fn()} onRemove={vi.fn()} onTake={vi.fn()} />);
    expect(await screen.findByText(example.text)).toBeInTheDocument();
    expect(screen.getByRole("link")).toHaveAttribute("href", expect.stringContaining("http"));
    expect(screen.queryByText(/corpus/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Find another clip" })).toBeNull();
    expect(screen.getByRole("button", { name: "Remove this clip" })).toBeInTheDocument();
    expect(asked).not.toHaveBeenCalled();
  });
});

describe("Settings", () => {
  function open() {
    for (const method of ["fetchModels", "promptRules", "imageSettings", "pronunciationSettings",
      "scheduleSettings", "ankiStatus", "jobs", "clipSettings"] as const) {
      vi.spyOn(backendSession, method).mockImplementation((() => new Promise(() => undefined)) as never);
    }
    render(<Settings email="learner@account.example.com" vocabularyId={SPANISH} snapshot={repository.snapshot()}
      status={{ state: "idle", lastPulledAt: null, lastWroteAt: null, cursor: 0, persistent: true, message: null } as SyncStatus}
      onSignOut={vi.fn()} onClose={vi.fn()} onNotify={vi.fn()} onChanged={vi.fn()} />);
    return within(screen.getByRole("navigation", { name: "Settings sections" }));
  }

  it("has no page for a part the server lacks, and does not reopen on one", () => {
    localStorage.setItem("acervo-settings-page", "anki");
    without("clips", "loops", "anki");
    const nav = open();
    for (const name of ["Clips", "Loops", "Anki"]) expect(nav.queryByRole("button", { name })).toBeNull();
    expect(nav.getAllByRole("button")).toHaveLength(14);
    expect(nav.getByRole("button", { name: "General" })).toHaveAttribute("aria-current", "page");
  });

  it("offers no git backup without git", () => {
    without("backup");
    const nav = open();
    fireEvent.click(nav.getByRole("button", { name: "Data" }));
    expect(screen.queryByText(/Back up to git/)).toBeNull();
    expect(screen.getByRole("button", { name: "Delete all words…" })).toBeInTheDocument();
  });

  describe("the nightly run", () => {
    async function activity() {
      vi.spyOn(backendSession, "jobs").mockResolvedValue([]);
      vi.spyOn(backendSession, "scheduleSettings").mockResolvedValue({
        hour: 2, steps: { "corpus.update": true, backup: true }, chosen: false, timezone: "UTC",
        nextRunAt: "2026-09-18T02:00:00.000Z", lastRun: null
      });
      render(<ActivitySettings snapshot={null} onNotify={vi.fn()} />);
      await screen.findByText("Nothing is running");
    }

    it("offers only the steps this server can run", async () => {
      without("clips");
      await activity();
      expect(await screen.findByText("Back up to git")).toBeInTheDocument();
      expect(screen.queryByText("Update recorded speech")).toBeNull();
    });

    it("is not there when there is none", async () => {
      without("clips", "backup");
      await activity();
      expect(screen.queryByText("Nightly run")).toBeNull();
      expect(screen.queryByText("Recent activity"), "nothing above it to divide from").toBeNull();
    });
  });
});

describe("a loop on a server that makes none", () => {
  it("plays without asking the generator what it offers", () => {
    const ask = vi.spyOn(backendSession, "loopSchema").mockReturnValue(new Promise(() => {}));
    without("loops");
    const { result } = renderHook(() => useLoopSchema());
    expect(result.current).toEqual({ schema: null, trouble: null });
    expect(ask).not.toHaveBeenCalled();
  });
});
