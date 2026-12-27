import { afterEach, describe, expect, it } from "vitest";
import { sameLanguage, wordAtPoint, wordInSelection } from "./tapWord";
import { boxesAt, caretOn, forgetTaps, TAP } from "./testTap";

/**
 * jsdom does no layout, so where the caret lands and where a word's boxes are is stubbed: the caret
 * at a given text node and offset, and every word drawn in one box around the point unless a test
 * moves it away. What is tested is everything after that — which block, which word, which sentence.
 */

function page(): HTMLElement {
  const root = document.createElement("div");
  root.innerHTML = `
    <h1 lang="es" data-say="lexeme:lexemeperro0001">el perro</h1>
    <p class="story" lang="es">Cada martes, un <b data-lexeme="lexemeperro0001">perro</b> entra.<button>▶</button> Camina con paso firme.</p>
    <p class="tr" lang="en">Every Tuesday, a dog walks in.</p>
  `;
  document.body.replaceChildren(root);
  return root;
}

const caretIn = (root: HTMLElement, selector: string, word: string, into = 1) =>
  caretOn(root.querySelector(selector)!, word, into);
const tap = TAP;

afterEach(forgetTaps);

describe("the word under a tap", () => {
  it("is the word, its sentence, and the word the text marks it as", () => {
    const root = page();
    caretIn(root, ".story", "perro", 2);
    boxesAt(100, 50);
    const found = wordAtPoint(tap, root, "es");
    expect(found?.word).toBe("perro");
    expect(found?.lexemeId).toBe("lexemeperro0001");
    expect(found?.sentence).toEqual({ text: "Cada martes, un perro entra.", selection: { start: 16, end: 21 } });
  });

  it("reads past a button inside the text without miscounting", () => {
    const root = page();
    caretIn(root, ".story", "paso");
    boxesAt(100, 50);
    const found = wordAtPoint(tap, root, "es");
    expect(found?.word).toBe("paso");
    expect(found?.lexemeId).toBeNull();
    expect(found?.sentence.text).toBe("Camina con paso firme.");
    expect(found?.sentence.selection).toEqual({ start: 11, end: 15 });
  });

  it("selects nothing when the finger is near the word but not on it", () => {
    const root = page();
    caretIn(root, ".story", "paso");
    boxesAt(400, 50);
    expect(wordAtPoint(tap, root, "es")).toBeNull();
  });

  it("does not look up text in another language, nor what a surface refuses", () => {
    const root = page();
    caretIn(root, ".tr", "dog");
    boxesAt(100, 50);
    expect(wordAtPoint(tap, root, "es")).toBeNull();

    caretIn(root, "h1", "perro");
    expect(wordAtPoint(tap, root, "es")?.word).toBe("perro");
    expect(wordAtPoint(tap, root, "es", (block) => !block.closest('[data-say^="lexeme:"]'))).toBeNull();
  });

  it("does not look up a word quoted in a note, which is no sentence to keep", () => {
    const root = document.createElement("div");
    root.innerHTML = '<p lang="en">Use <span lang="ja" data-quoted>暗い</span> instead.</p>';
    document.body.replaceChildren(root);
    caretIn(root, "p", "暗い");
    boxesAt(100, 50);
    expect(wordAtPoint(tap, root, "ja")).toBeNull();
  });

  /* Each letter 20 wide from x = 0, and the caret where a browser puts it: at the nearer edge. */
  function tapAt(text: string, lang: string, x: number, mark?: string) {
    const root = document.createElement("div");
    root.innerHTML = `<p lang="${lang}">${mark ? text.replace(mark, `<b data-lexeme="lexememarked001">${mark}</b>`) : text}</p>`;
    document.body.replaceChildren(root);
    const nodes: Text[] = [];
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) nodes.push(walker.currentNode as Text);
    const place = (node: Node, offset: number) =>
      nodes.slice(0, nodes.indexOf(node as Text)).reduce((sum, one) => sum + one.data.length, 0) + offset;
    Range.prototype.getClientRects = function getClientRects() {
      const left = place(this.startContainer, this.startOffset) * 20;
      const right = place(this.endContainer, this.endOffset) * 20;
      return [{ left, right, top: 40, bottom: 60, width: right - left, height: 20 }] as unknown as DOMRectList;
    };
    let at = Math.round(x / 20);
    const node = nodes.find((one) => at <= one.data.length || (at -= one.data.length) < 0)!;
    (document as unknown as { caretRangeFromPoint: () => Range }).caretRangeFromPoint = () => {
      const range = document.createRange();
      range.setStart(node, at);
      return range;
    };
    return wordAtPoint({ clientX: x, clientY: 50 }, root, lang);
  }

  it.each([["zh", "借两本书", "本"], ["ja", "新しい靴を買う", "靴"]])(
    "is the one the finger is on, on either half of it, where no space follows (%s)", (lang, text, word) => {
      const left = text.indexOf(word) * 20;
      for (const into of [2, 9, 11, 18]) expect(tapAt(text, lang, left + into)?.word).toBe(word);
    });

  it("still takes a word's last letter in a language with spaces", () => {
    for (const x of [22, 58, 78]) expect(tapAt("un paso firme", "es", 60 + x - 20)?.word).toBe("paso");
  });

  it("is not named by the mark of the word beside it", () => {
    const at = "借两本书".indexOf("书") * 20;
    expect(tapAt("借两本书", "zh", at + 4, "本")).toMatchObject({ word: "书", lexemeId: null });
    expect(tapAt("借两本书", "zh", at - 4, "本")).toMatchObject({ word: "本", lexemeId: "lexememarked001" });
  });

  it("finds nothing without a caret to ask", () => {
    const root = page();
    boxesAt(100, 50);
    expect(wordAtPoint(tap, root, "es")).toBeNull();
  });
});

describe("a selection looked up", () => {
  it("is the selected phrase, trimmed, in the sentence it sits in", () => {
    const root = page();
    const text = root.querySelector(".story")!.lastChild as Text;
    const range = document.createRange();
    const at = text.data.indexOf("con paso firme");
    range.setStart(text, at - 1);
    range.setEnd(text, at + "con paso firme".length);
    const found = wordInSelection(range, root, "es");
    expect(found?.word).toBe("con paso firme");
    expect(found?.sentence).toEqual({ text: "Camina con paso firme.", selection: { start: 7, end: 21 } });
  });
});

describe("the language a block is in", () => {
  it("matches a more precise tag", () => {
    expect(sameLanguage("es-MX", "es")).toBe(true);
    expect(sameLanguage("en", "es")).toBe(false);
    expect(sameLanguage("", "es")).toBe(false);
  });
});
