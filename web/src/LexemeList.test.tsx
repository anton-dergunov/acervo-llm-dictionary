/**
 * A word's row offers the selection and Delete by right-click or by swipe, and a selected word wears
 * its mark in the list.
 */

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import LexemeList from "./LexemeList";
import { visibleRows } from "./selectors";
import { SPANISH, testGraph } from "./testGraph";

afterEach(() => {
  cleanup();
  localStorage.clear();
});

function list(selected: string[] = [], { aside = [] as string[], query = "" } = {}) {
  const graph = testGraph();
  for (const lexeme of graph.lexemes) if (aside.includes(lexeme.id)) lexeme.status = "aside";
  const view = visibleRows(graph, { vocabularyId: SPANISH, topic: "all", query, sort: "alpha" });
  const handlers = { onOpen: vi.fn(), onToggleSelected: vi.fn(), onSetAside: vi.fn(), onDelete: vi.fn() };
  render(<LexemeList
    rows={view.rows} aside={view.aside} languageName="Spanish" topic="all" topicLabel="All words" topicIcon="📖"
    query={query} sort="alpha" onSort={() => undefined} selected={(id) => selected.includes(id)} {...handlers}
  />);
  return handlers;
}

describe("a word's row", () => {
  it("puts the word in the selection from its right-click menu", () => {
    const { onToggleSelected } = list();
    fireEvent.contextMenu(screen.getByRole("button", { name: /picar/ }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Add to selection" }));
    expect(onToggleSelected).toHaveBeenCalledWith("lexemepicar0001");
  });

  it("offers Unselect and Delete behind a selected row, and wears the selection's mark", () => {
    const { onToggleSelected, onDelete } = list(["lexemepicar0001"]);
    expect(screen.getAllByRole("img", { name: "Selected" })).toHaveLength(1);
    expect(screen.getByRole("button", { name: /picar/ })).toHaveClass("picked");
    fireEvent.click(screen.getByRole("button", { name: "Unselect" }));
    expect(onToggleSelected).toHaveBeenCalledWith("lexemepicar0001");
    fireEvent.click(screen.getAllByRole("button", { name: "Delete" })[0]);
    expect(onDelete).toHaveBeenCalledWith("lexemebalsa0001");
  });
});

describe("the language of a word", () => {
  it("is said on the word and not on its gloss, so it is set in its own script's letters", () => {
    list();
    expect(screen.getByText("picar")).toHaveAttribute("lang", "es");
    expect(document.querySelector(".row .gloss")?.closest("[lang]")).toBeNull();
  });
});

describe("words set aside", () => {
  it("wait folded under a rule at the foot of the list, and unfold on a tap that is remembered", () => {
    list([], { aside: ["lexemebalsa0001"] });
    const rule = screen.getByRole("button", { name: /Set aside · 1/ });
    expect(rule).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("button", { name: /la balsa/ })).toBeNull();
    fireEvent.click(rule);
    expect(screen.getByRole("button", { name: /la balsa/ })).toHaveClass("aside");
    cleanup();
    list([], { aside: ["lexemebalsa0001"] });
    expect(screen.getByRole("button", { name: /Set aside · 1/ })).toHaveAttribute("aria-expanded", "true");
  });

  it("are shown open in a search, since they are part of its answer", () => {
    list([], { aside: ["lexemebalsa0001"], query: "embarcación" });
    expect(screen.queryByRole("button", { name: /Set aside/ })).toBeNull();
    expect(screen.getByText("Set aside · 1")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /la balsa/ })).toHaveClass("aside");
    expect(screen.queryByText(/No words of yours match/)).toBeNull();
  });

  it("are set aside from a row, and brought back from one", () => {
    const { onSetAside } = list([], { aside: ["lexemebalsa0001"] });
    fireEvent.contextMenu(screen.getByRole("button", { name: /picar/ }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Set it aside" }));
    expect(onSetAside).toHaveBeenCalledWith("lexemepicar0001", true);
    fireEvent.click(screen.getByRole("button", { name: /Set aside · 1/ }));
    fireEvent.contextMenu(screen.getByRole("button", { name: /la balsa/ }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Bring it back" }));
    expect(onSetAside).toHaveBeenCalledWith("lexemebalsa0001", false);
  });
});

describe("a Mandarin word's row", () => {
  function chineseList(query = "") {
    const graph = testGraph();
    const word = graph.lexemes.find((lexeme) => lexeme.id === "lexemepicar0001")!;
    // A word is in a vocabulary of its own language, so the fixture's Spanish one becomes Chinese.
    Object.assign(graph.vocabularies.find((entry) => entry.id === SPANISH)!, { language: "zh-Hans" });
    Object.assign(word, { language: "zh-Hans", headword: "图书馆", reading: "tu2 shu1 guan3" });
    const view = visibleRows(graph, { vocabularyId: SPANISH, topic: "all", query, sort: "alpha" });
    render(<LexemeList
      rows={view.rows} aside={view.aside} languageName="Chinese" topic="all" topicLabel="All words" topicIcon="📖"
      query={query} sort="alpha" onSort={() => undefined} selected={() => false}
      onOpen={vi.fn()} onToggleSelected={vi.fn()} onSetAside={vi.fn()} onDelete={vi.fn()}
    />);
    return view.rows;
  }

  it("shows the reading with tone marks, each syllable in its tone's colour", () => {
    chineseList();
    const reading = document.querySelector(".rdg")!;
    expect(reading.textContent).toBe("tú shū guǎn");
    expect([...reading.querySelectorAll("span")].map((one) => one.className)).toEqual(["tone-2", "tone-1", "tone-3"]);
  });

  it("is found by Pinyin typed with marks, with digits, or with no tones at all", () => {
    for (const query of ["tushu", "tú shū", "tu2 shu1", "tu shu guan"]) {
      expect(chineseList(query).map((row) => row.headword)).toEqual(["图书馆"]);
      cleanup();
    }
  });
});

describe("a row from another dictionary", () => {
  const row = (gloss: string, glossLang: string | null, language = "ja") => {
    const onOpen = vi.fn();
    render(<LexemeList
      rows={[]} languageName="Japanese" topic="all" topicLabel="All words" topicIcon="📖" query="角" sort="alpha"
      onSort={() => undefined} onOpen={() => undefined} selected={() => false} onToggleSelected={() => undefined}
      onSetAside={() => undefined} onDelete={() => undefined}
      external={{
        rows: [{ word: "角", gloss, glossLang, origin: "device", sources: [{ dictionaryId: "a", name: "A", origin: "device" }] }],
        language, total: 1, trouble: null, searching: false, enabled: true, offline: false, online: "off",
        onOpen, onSearchOnline: () => undefined
      }}
    />);
    return { line: document.querySelector(".row.ext .gloss")!, onOpen };
  };

  it("says its meaning's language, marks the words quoted in it, and opens on a tap on one", () => {
    const { line, onOpen } = row("a corner (e.g., of a desk; compare 隅)", "en");
    expect(line).toHaveAttribute("lang", "en");
    expect(line).toHaveTextContent("a corner (e.g., of a desk; compare 隅)");
    const quoted = screen.getByText("隅");
    expect(quoted).toHaveAttribute("lang", "ja");
    fireEvent.click(quoted);
    expect(onOpen).toHaveBeenCalledOnce();
  });

  it("says none where the meaning is in two languages or none", () => {
    const { line } = row("hok6 saang1", null, "yue");
    expect(line).not.toHaveAttribute("lang");
    expect(line.querySelector("[lang]")).toBeNull();
  });
});
