/* Acervo — UI prototype behaviour.
   Everything here is view logic over the fixtures in data.js. No storage, no
   network: buttons that would call the repository or a provider are stubs. */

const state = {
  /* The vocabulary in view, by id. Its language is `state.lang`, read from it below. */
  vocab: "vq4es7mk2d9xa1b",
  topic: "all",
  sort: "recent",
  query: "",
  openId: null,
  add: false,       // composing a new entry, which replaces the list
  mode: "read",     // read | yaml | edit
  /* External dictionaries. `openExt` is a word, not an id: an external entry has no id, which is
     most of what distinguishes it from one of yours. `onlineDone` is what ⏎ sets. */
  openExt: null,
  onlineDone: false,
  scope: { device: true, server: true, online: true },
  /* How far the ask dock is open, and which block a question is bounded to. Three detents and no
     intermediate state: dock | half | full (article-chat §7.3). */
  ask: "dock",   // dock | open | full
  askFocus: null,
  /* A proposal under review. Painted rather than applied — the prototype has no applier — so the
     marks, the review bar and the struck-through removal can all be looked at. */
  review: false,
  /* The article redesign spike. `view` null means "the default for this device" (`currentView`);
     `card` is which card Cards is showing; and `sayTranslations` puts listen buttons after
     translations too. */
  view: null,
  card: 0,
  sayTranslations: false,
  /* Loops. `loops` is whether the surface is open — it replaces the list, the way an article does —
     and `loopLayout` is the shape it takes, which is the thing being chosen between. Which loop is
     loaded and where it has got to belong to `player`, not here: they survive leaving the surface,
     because a loop keeps playing while you read a word. */
  loops: false,
  /* Which loop the surface is showing. What is *playing* is `player`'s, not this: a loop goes on
     playing while you read a word, which is most of the point of having one. */
  loopOpen: null,
  /* Which row has been right-clicked — `word:<id>`, `loop:<id>` or `story:<id>`, because a word, a
     loop and a story are one kind of row (`swipeRow`). A pointer has a gesture for this and a finger
     does not, so the finger gets the row itself: it is wider than the list and its actions are the
     second snap point. */
  rowMenu: null,
  /* Where in that row, so the menu opens under the pointer. */
  rowMenuAt: { x: 0, y: 0 },
  /* Whether the selection bar's list of words is open. */
  selList: false,
  /* Stories, the same shape as loops: `stories` is whether the surface is open, `storyOpen` is
     which one is being read, and `storyAt` is which part of it. `storyShown` is the set of parts
     whose translation has been turned over — per part, because revealing one answer must not
     reveal the next. */
  stories: false,
  storyOpen: null,
  storyAt: 0,
  storyShown: {},
  /* The map, the same shape again: whether it is open, which sense is peeked at (an index into the
     map's points), and whether an article was opened from it, so Back returns there. `mapStyle` and
     `mapLabels` are the choices being made by looking; `mapState` is a prototype-only stand-in for
     the first draw and for a device that has never reached the server. */
  map: false,
  mapSel: -1,
  mapReturn: false,
  /* Where Back from an article goes when it was opened from a word tapped in a story or a loop. */
  readingReturn: null,
  mapStyle: "atlas",
  mapLabels: "model",
  mapState: null,
  mapSample: false,
  /* The order each made list is drawn in, per surface and remembered per device: Recent, Hardest,
     Rarest or Least played. Starred ones lead in every order and archived ones fold at the foot. */
  madeSort: { loop: "recent", story: "recent" }
};

const $  = (sel, root = document) => root.querySelector(sel);
const el = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const topicOf = (key) => TOPICS.find((t) => t.key === key);
/* A language's name and flag, where the language itself is meant. */
const langOf  = (code) => VOCABULARIES.find((l) => l.code === code);
/* The vocabulary itself. Any number share a language, so everything that is per vocabulary — the
   list, the selection, loops, stories, the map — goes by its id, and `state.lang` is only ever read:
   for `lang=` attributes, segmenting, collation and a language's name. */
const vocabOf = (id) => VOCABULARIES.find((v) => v.id === id);
const shownName = (v) => v.displayName || v.name;
Object.defineProperty(state, "lang", { get: () => vocabOf(state.vocab).code });
const strip   = (s) => String(s).replace(/<[^>]+>/g, "");
const esc     = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/* A Mandarin reading, as the app draws it (`web/src/Reading.tsx`). The prototype's readings are
   already tone-marked and spaced one syllable to a character, so the tone is read off the mark and
   the columns are a split; the app also reads numbered and run-together Pinyin. */
const TONE_MARKS = ["āēīōūǖ", "áéíóúǘ", "ǎěǐǒǔǚ", "àèìòùǜ"];
const toneOf = (syllable) => {
  const at = TONE_MARKS.findIndex((marks) => [...syllable.toLowerCase()].some((c) => marks.includes(c)));
  return at < 0 ? 5 : at + 1;
};
const isMandarin = (x) => /^zh(?!-yue)/i.test(x.language || "");
/* Cantonese on one line is Jyutping with its tone numbers raised, and a Korean pronunciation stands in
   brackets. The app works out the Arabic, Korean, Thai and Hindi ones (`web/src/computedReading.ts`);
   here a word says its own. */
const isCantonese = (x) => /^(yue|zh-yue)/i.test(x.language || "");
const readingHtml = (x) => isMandarin(x)
  ? x.reading.split(" ").map((s) => `<span class="tone-${toneOf(s)}">${esc(s)}</span>`).join(" ")
  : isCantonese(x) ? esc(x.reading).replace(/([a-z])([1-6])\b/gi, '$1<sup class="tone-digit">$2</sup>')
  : /^ko\b/i.test(x.language || "") ? `[${esc(x.reading)}]`
  : /^ja/i.test(x.language || "") ? esc(splitAccent(x.reading).kana)
  : esc(x.reading);
/* The Write sheet's door, beside the word's listen button: Mandarin words only (`writing.js`). */
const writeButton = (x) => /^(zh(?!-yue)|cmn)/.test(x.language) && /\p{Script=Han}/u.test(x.headword)
  ? `<button class="say always head write" data-write aria-label="Write ${esc(x.headword)}">${ICON.brush}</button>` : "";
const hanziColumns = (x) => {
  if (!(isMandarin(x) || isCantonese(x)) || !x.reading) return null;
  const chars = [...x.headword], syllables = x.reading.split(" ");
  return chars.length === syllables.length ? chars.map((c, i) => ({ c, s: syllables[i] })) : null;
};
/* Hiragana over each run of kanji (`web/src/furigana.ts`): the word's own kana are found in the reading
   and the rest is the kanji's. The app also refuses a word that can be cut two ways. */
const KANA = /^[\u3041-\u30FF]+$/;
const hiragana = (s) => s.replace(/[\u30A1-\u30F6]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
/* A Japanese word's pitch accent (`web/src/accent.ts`): 0 never falls, n falls after mora n. The app looks it
   up; here a word says its own, as one can be typed in the app: `はし[1]`. */
const splitAccent = (reading) => {
  const found = /^(.*?)\[(\d+)\]$/.exec(reading || "");
  return found ? { kana: found[1], accent: Number(found[2]) } : { kana: reading || "", accent: null };
};
const pitchOf = (kana, accent) => (kana.match(/[\u3041-\u30FF][ぁぃぅぇぉゃゅょゎァィゥェォャュョヮ]?/g) || []).map((one, i) =>
  ({ one, cls: `mora${(accent === 1 ? i === 0 : i > 0 && (!accent || i < accent)) ? " high" : ""}${i + 1 === accent ? " fall" : ""}` }));
const pitchedKana = (morae) => morae.map(({ one, cls }) => `<span class="${cls}">${esc(one)}</span>`).join("");
const furiganaRuns = (x) => {
  if (!/^ja/i.test(x.language || "") || !x.reading) return null;
  const runs = x.headword.match(/[\u3041-\u30FF]+|[^\u3041-\u30FF]+/g) || [];
  if (runs.every((run) => KANA.test(run))) return null;
  const cut = new RegExp(`^${runs.map((run) => KANA.test(run) ? hiragana(run) : "(.+)").join("")}$`).exec(hiragana(splitAccent(x.reading).kana));
  if (!cut) return null;
  let at = 0;
  return runs.map((run) => ({ run, over: KANA.test(run) ? null : cut[++at] }));
};
/* A Russian or Ukrainian headword with its stress, read off its transcription (`web/src/stress.ts`). The
   marked letter is drawn over the plain one, so the text is still the word. */
const headwordHtml = (x) => {
  const words = x.headword.split(" "), spoken = (x.ipa || "").replace(/[/[\]]/g, "").normalize("NFD").split(" ");
  if (!/^(ru|uk)/i.test(x.language || "") || words.length !== spoken.length) return esc(x.headword);
  const vowelsIn = (ipa) => (ipa.match(/[aeiouyæɐɑɒɔəɘɛɜɞɨɪʉʊʏøœɤɯʌɵ](?!\p{M}*\u032F)/gu) || []).length;
  return words.map((word, i) => {
    const vowels = [...word].flatMap((c, at) => /[аеёиоуыэюяіїє]/i.test(c) ? [at] : []);
    const parts = spoken[i].split("ˈ");
    if (parts.length !== 2 || vowels.length < 2 || /ё/i.test(word) || vowelsIn(spoken[i]) !== vowels.length) return esc(word);
    const at = vowels[vowelsIn(parts[0])];
    return at === undefined ? esc(word)
      : `${esc(word.slice(0, at))}<span class="stressed" data-stressed="${word[at]}\u0301">${word[at]}</span>${esc(word.slice(at + 1))}`;
  }).join(" ");
};
/* The word with its reading drawn on it, or null where the reading is a line of its own. */
const readHeadword = (x) => {
  const columns = hanziColumns(x), runs = furiganaRuns(x);
  if (columns) return { line: "hanzi", html: columns.map(({ c, s }, i, all) => {
    if (isCantonese(x)) return `<span class="hz jyut-${s.slice(-1)}" data-reading="${esc(s)}">${esc(c)}</span>`;
    const tone = toneOf(s);
    const before = all.slice(0, i).map((one) => toneOf(one.s)).filter((t) => t !== 5).pop();
    return `<span class="hz tone-${tone}${tone === 5 && before ? ` after-${before}` : ""}" data-reading="${esc(s)}">${esc(c)}</span>`;
  }).join("") };
  const { kana, accent } = splitAccent(x.reading);
  if (accent !== null && KANA.test(x.headword)) return { line: "kana", html: pitchedKana(pitchOf(x.headword, accent)) };
  if (runs && accent !== null) {
    const morae = pitchOf(hiragana(kana), accent);
    return { line: "furigana", html: runs.map(({ run, over }) => {
      const share = [];
      for (let left = (over || run).length; left > 0; left -= share.at(-1).one.length) share.push(morae.shift());
      return over
        ? `<span class="kanji pitched"><span class="furi" aria-hidden="true">${share.map(({ one, cls }) =>
          `<span class="${cls}" data-reading="${esc(one)}"></span>`).join("")}</span>${esc(run)}</span>`
        : pitchedKana(share.map(({ one, cls }, i) => {
          const from = share.slice(0, i).reduce((sum, before) => sum + before.one.length, 0);
          return { one: run.slice(from, from + one.length), cls };
        }));
    }).join("") };
  }
  if (runs) return { line: "furigana", html: runs.map(({ run, over }) =>
    over ? `<span class="kanji" data-reading="${esc(over)}">${esc(run)}</span>` : esc(run)).join("") };
  return null;
};
/* Text as every search compares it (`searchKey` in `web/src/selectors.ts`): without Arabic's and Hebrew's
   optional marks, and without a stress mark, which is drawn and never stored. */
const searchKey = (s) => s.normalize("NFC").toLowerCase()
  .replace(/\u0640|(?=\p{Mn})[\u0591-\u05C7\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u08D3-\u08FF]/gu, "")
  .replace(/(\p{Script=Cyrillic})\u0301/gu, "$1");
/* A Cantonese reading is also found without its tone numbers, spaced or run together. */
const searchableReading = (x) => isCantonese(x) && x.reading
  ? [x.reading, x.reading.replace(/ /g, ""), x.reading.replace(/\d/g, ""), x.reading.replace(/[\d ]/g, "")].join(" ")
  : x.reading || "";

const ICON = {
  /* Moved, up or down: a sense whose place a proposal changes. */
  moved: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.6" aria-hidden="true"><path d="M12 3v18M7 8l5-5 5 5M7 16l5 5 5-5"/></svg>',
  search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>',
  back:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>',
  forward:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg>',
  plus:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
  play:   '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z"/></svg>',
  brush:  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 4l-8.6 8.6"/><path d="M11.4 12.6c-1.7-.6-3.6.3-4.2 2.1-.5 1.5-1.4 2.6-3 3.1 2.9 1.2 6.3.6 7.8-1.3.9-1.2.8-2.7-.6-3.9z"/></svg>',
  caret:  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg>',
  pencil: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4l10-10-4-4L4 16z"/><path d="M13.5 6.5l4 4"/></svg>',
  /* Where you met a word: an eight-spoked asterisk. */
  met:    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 4v16M4 12h16M6.3 6.3l11.4 11.4M17.7 6.3L6.3 17.7"/></svg>',
  trash:  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9 7V5h6v2M6 7l1 13h10l1-13"/></svg>',
  /* File it: the Inbox tray with an arrow leaving it, so it reads as the opposite of how the word
     got there. */
  file:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 13h4l1.5 3h7l1.5-3h4"/><path d="M3 13l3-7h12l3 7v5H3z"/><path d="M12 10V2M9 5l3-3 3 3"/></svg>',
  close:  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  grid:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/></svg>',
  book:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H18v14H5.5A1.5 1.5 0 0 0 4 19.5z"/><path d="M4 19.5A1.5 1.5 0 0 1 5.5 18H20v2.5H5.5"/><path d="M8 8h6"/></svg>',
  globe:  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17"/><path d="M12 3.5c2.2 2.3 3.3 5.2 3.3 8.5S14.2 18.2 12 20.5c-2.2-2.3-3.3-5.2-3.3-8.5S9.8 5.8 12 3.5z"/></svg>',
  /* Asking about a word — deliberately not the asterisk, which is already "where you met it". */
  ask:    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A2.5 2.5 0 0 1 17.5 17H12l-4.5 3.5V17H6.5A2.5 2.5 0 0 1 4 14.5v-8A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5z"/><path d="M10.2 8.6a1.9 1.9 0 1 1 2.6 1.8c-.5.2-.8.7-.8 1.2v.3"/><path d="M12 14.2v.1"/></svg>',
  chevron:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 15l7-7 7 7"/></svg>',
  /* A clip, drawn as a strip of film: a play triangle alone reads as "audio". */
  film:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="M3.5 9h17M3.5 15h17M7.5 5v4M12 5v4M16.5 5v4M7.5 15v4M12 15v4M16.5 15v4"/></svg>',
  /* The corner arrow that says a control opens something, drawn as plainly as it can be: the pill
     it sits in is already carrying a film strip and a line of text. */
  open:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7"/><path d="M9 7h8v8"/></svg>',
  info:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5"/><path d="M12 7.6v.1"/></svg>',
  picture:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M4 16.5l4.5-4 3.5 3 3-2.5 5 4"/></svg>',
  /* The printer's ivy leaf, pointing right (❧); mirrored in CSS for ☙. Drawn, not typed, because
     Literata has no such glyph and every platform's fallback draws a different one. */
  /* U+2767 from EB Garamond (Georg Duffner, Octavio Pardo), SIL Open Font License 1.1. */
  more:   '<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="5.5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="18.5" cy="12" r="1.7"/></svg>',
  hedera: '<svg viewBox="0 0 910 508" aria-hidden="true"><path fill="currentColor" d="M135 508Q107 508 86 489Q66 470 51 447Q35 447 18 443Q0 439 0 414Q0 382 16 350Q33 319 58 296Q83 272 107 266Q100 258 98 248Q96 239 96 229Q96 215 110 202Q124 189 146 179Q167 169 190 163Q214 157 232 157Q244 157 256 158Q269 158 281 160Q281 138 272 117Q262 96 248 82Q233 68 218 68Q206 68 200 74Q193 79 187 86Q180 94 171 101Q162 108 144 108Q113 108 92 86Q70 63 70 32Q70 18 80 9Q89 0 102 0Q110 0 114 6Q117 12 120 18Q123 24 126 28Q129 33 134 33Q139 33 142 28Q146 24 150 18Q154 12 158 7Q163 2 170 2Q212 2 246 22Q279 43 298 77Q318 111 318 150Q318 154 318 158Q317 162 317 166Q348 173 371 188Q394 202 410 216Q414 220 419 218Q424 216 420 214Q410 206 398 189Q387 172 387 153Q387 127 400 106Q412 86 433 74Q454 62 480 62Q519 62 547 78Q575 93 598 118Q620 142 640 168Q668 203 696 232Q725 260 766 260Q790 260 813 252Q836 245 851 230Q866 214 866 190Q866 157 844 134Q839 135 834 136Q830 136 826 136Q804 137 794 126Q785 114 785 96Q785 75 802 64Q819 54 840 54Q865 54 880 72Q895 91 902 118Q910 146 910 172Q910 224 886 268Q861 311 819 345Q777 379 726 403Q675 427 622 440Q568 452 520 452Q480 452 438 436Q397 421 370 391Q342 361 342 318Q342 292 358 276Q373 259 396 248Q404 244 404 242Q404 240 396 236Q377 225 356 218Q336 210 312 206Q305 238 290 266Q275 294 254 312Q234 329 208 329Q195 329 184 326Q174 323 165 319Q157 317 149 314Q141 312 133 312Q108 312 93 333Q78 354 78 380Q78 408 92 433Q107 458 130 458Q138 458 144 455Q149 452 153 448Q158 443 164 440Q170 436 178 436Q187 436 192 444Q196 453 196 462Q196 484 178 496Q159 508 135 508ZM190 286Q215 286 238 260Q260 234 272 202H254Q234 202 210 206Q186 211 169 220Q152 230 152 244Q152 260 163 273Q174 286 190 286Z"/></svg>',
  send:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12h14"/><path d="M13 6l6 6-6 6"/></svg>',
  /* The transport. Filled rather than stroked, because at 22 px a stroked triangle reads as an
     outline of a play button and every music player on the device draws a solid one. */
  pause:  '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="7" y="5.5" width="3.6" height="13" rx="1.1"/><rect x="13.4" y="5.5" width="3.6" height="13" rx="1.1"/></svg>',
  prev:   '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="5.5" y="6.5" width="2.4" height="11" rx="1"/><path d="M16.5 6.5v11L8 12z"/></svg>',
  next:   '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7.5 6.5v11L16 12z"/><rect x="16.1" y="6.5" width="2.4" height="11" rx="1"/></svg>',
  /* A loop's own mark: a beamed pair, which says music without saying "audio file". */
  note:   '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M19 4.2L9.2 6.4v9.05a2.9 2.9 0 1 0 1.5 2.55V9.1l6.8-1.5v5.6a2.9 2.9 0 1 0 1.5 2.55z"/></svg>',
  /* Play it again, and go on to the next one: the two glyphs every player uses, so neither needs a
     label to be understood. */
  star:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8l2.5 5.2 5.7.8-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.8z"/></svg>',
  starOn: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8l2.5 5.2 5.7.8-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.8z"/></svg>',
  /* Keeping a loop's music: a bookmark holding a note — the star now means liking a loop or a story,
     and two stars on one screen meaning two things was the problem. Outline when not kept, filled
     when kept. */
  keep:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 2.8h13v18.6L12 16.9l-6.5 4.5z"/><circle cx="10.6" cy="12.2" r="1.8"/><path d="M12.4 12.2V6.6l2.7 1.1"/></svg>',
  keepOn: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 2.8h13v18.6L12 16.9l-6.5 4.5z" fill="currentColor"/><g style="stroke:var(--surface)"><circle cx="10.6" cy="12.2" r="1.8" style="fill:var(--surface)"/><path d="M12.4 12.2V6.6l2.7 1.1"/></g></svg>',
  down:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>',
  repeat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6 7h11a3 3 0 0 1 3 3v1"/><path d="M18 17H7a3 3 0 0 1-3-3v-1"/><path d="M8.5 4.5L6 7l2.5 2.5"/><path d="M15.5 19.5L18 17l-2.5-2.5"/></svg>',
  continue:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h11M4 12h8M4 17h8"/><path d="M16 11.5v7l5.5-3.5z" fill="currentColor" stroke-width="1"/></svg>',
  /* The map: a folded sheet, and the four corners of "show all of it". */
  map:    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4.5L3.5 6.5v13L9 17.5l6 2 5.5-2v-13L15 6.5z"/><path d="M9 4.5v13M15 6.5v13"/></svg>',
  fit:    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>',
  minus:  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 12h14"/></svg>',
  /* Selecting a word: a circle with a plus, and the same circle with a check once it is selected.
     `check` alone is the badge a selected word wears, in the list and on the map. */
  select: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 8.5v7M8.5 12h7"/></svg>',
  selected:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8.3 12.3l2.5 2.5 5-5.2"/></svg>',
  check:  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 12.5l4 4 8-8.5"/></svg>',
  hourglass:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M7 4h10M7 20h10"/><path d="M8 4c0 4 4 5 4 8s-4 4-4 8"/><path d="M16 4c0 4-4 5-4 8s4 4 4 8"/></svg>'
};

/* ── external dictionaries ───────────────────────────────────────────────
   Below a rule, after every one of your own words, and never interleaved with them. Carries no
   emoji, no sense count and no strength bars, because it has none of those things. */

function externalHits() {
  const q = state.query.trim().toLowerCase();
  if (!q) return [];
  return EXTERNAL.filter((x) => x.word.toLowerCase().startsWith(q.slice(0, 3))
    && (x.origin !== "online" || state.onlineDone)
    && (x.origin !== "device" || state.scope.device)
    && (x.origin !== "online" || state.scope.online));
}

function externalOf(word) { return EXTERNAL.find((x) => x.word === word); }

function sourceLabel(x) {
  return x.sources.length > 2 ? `${x.sources.length} sources` : x.sources.map((s) => s.name).join(" · ");
}

function renderExternal() {
  const q = state.query.trim();
  const hits = externalHits();
  const anyScope = state.scope.device || state.scope.server || state.scope.online;
  if (!q || !anyScope) return "";
  return `
    <div class="ext-section">
      <div class="list-sep"><span class="label">Other dictionaries</span></div>
      <div class="rows">
        ${hits.map((x) => `
          <button class="row ext" data-ext="${esc(x.word)}">
            <span class="plate ext">${x.origin === "online" ? ICON.globe : ICON.book}</span>
            <span data-sources="${esc(sourceLabel(x))}">
              <span class="word">${esc(x.word)}</span>
              <span class="gloss">${esc(x.gloss)}</span>
            </span>
            <span class="meta"><span class="src">${esc(sourceLabel(x))}</span></span>
          </button>`).join("")}
      </div>
      ${hits.length ? "" : `<p class="ext-status">No dictionary here holds “${esc(q)}”.</p>`}
      ${state.scope.online && !state.onlineDone ? `
        <button class="ext-online" id="onlineBtn">${ICON.globe}
          <span>Press Enter to look “${esc(q)}” up online</span></button>` : ""}
    </div>`;
}

/** A dictionary's own aside, folded: where the word comes from, its forms. */
const extFold = (label, body) => `
  <details class="fold ext-fold">
    <summary><span class="caret">${ICON.caret}</span><span class="label">${label}</span></summary>
    <div class="fold-body ext-note">${body}</div>
  </details>`;

/** A word's forms, from a dictionary only. A table with no columns is a list of label and form. */
const formTables = (tables) => `<div class="forms">${tables.map(({ title, columns = [], rows }) => `
  <div class="forms-scroll"><table${columns.length ? "" : ' class="forms-list"'}>
    <caption>${esc(title)}</caption>
    ${columns.length ? `<thead><tr><td></td>${columns.map((c) => `<th scope="col">${esc(c)}</th>`).join("")}</tr></thead>` : ""}
    <tbody>${rows.map(([label, ...cells]) => `<tr><th scope="row">${esc(label)}</th>${
      cells.map((cell) => `<td>${esc(cell)}</td>`).join("")}</tr>`).join("")}</tbody>
  </table></div>`).join("")}</div>`;

function renderExternalArticle(x) {
  const section = (s) => `
    <section class="sec ext-sec" id="ext-${esc(s.id)}">
      <div class="rail-l"><div class="inner">
        <span class="num">${s.origin === "online" ? "\u{1F310}" : "\u{1F4D6}"}</span>
        <span class="label">${esc(s.name.replace(/\s*[([].*$/, ""))}</span>
      </div></div>
      <div class="body">
        ${s.tier === "html" ? `<div class="ext-body">${s.html}</div>` : `
          <div class="ext-entry">
            <p class="gram"><span>${esc(x.posLabel || "")}</span><span class="sep">·</span><span>${esc(state.lang)}</span></p>
            <ol class="ext-senses">
              ${s.senses.map((sense) => `
                <li><p class="sense-def">${esc(sense.definition)}</p>
                  ${(sense.examples || []).map((e) => `
                    <div class="ex ext-ex"><p class="t">${esc(e.text)}</p>
                      ${e.translation ? `<p class="tr">${esc(e.translation)}</p>` : ""}</div>`).join("")}
                  ${sense.synonyms ? `<p class="ext-rel"><span class="label">Synonyms</span> ${esc(sense.synonyms.join(", "))}</p>` : ""}
                </li>`).join("")}
            </ol>
            ${s.forms ? extFold("Forms", formTables(s.forms)) : ""}
            ${s.etymology ? extFold("Etymology", `<p>${esc(s.etymology)}</p>`) : ""}
          </div>`}
        <p class="ext-credit"><span>${esc(s.attribution)}</span><span class="sep">·</span>
          <span>${s.origin === "device" ? "stored on this device" : s.origin === "server" ? "on your server" : "looked up online"}</span></p>
      </div>
    </section>`;

  return `
    <div class="masthead">
      <div class="head-row">
        <div class="emoji-plate ext">${x.online ? ICON.globe : ICON.book}</div>
        <div class="head-text">
          <h1 class="headword">${esc(x.word)}</h1>
          ${x.ipa ? `<div class="pron-row"><button class="ipa ipa-open" data-ipa aria-haspopup="dialog" aria-expanded="false">${esc(x.ipa)}</button></div>` : ""}
          <p class="gram"><span>${esc(x.posLabel || "")}</span><span class="sep">·</span>
            <span>${esc(langOf(state.lang).name)}</span><span class="sep">·</span><span>external dictionary</span></p>
        </div>
      </div>
      <div class="chips">
        <span class="chip ext">not in your words</span>
        ${x.sections.length === 1 ? `<span class="chip">${esc(x.sections[0].name)}</span>` : ""}
      </div>
    </div>
    ${x.sections.length > 1 ? `<nav class="ext-jump" aria-label="Sources">
      ${x.sections.map((s) => `<button data-jump="ext-${esc(s.id)}">${esc(s.name)}</button>`).join("")}
    </nav>` : ""}
    <div class="ext-actions"><button class="tb-btn primary" id="extAdd">Add to my words</button></div>
    ${x.sections.map(section).join("")}`;
}

/* ── selection helpers ───────────────────────────────────────────────── */

function inVocabulary() { return LEXEMES.filter((x) => x.vocabularyId === state.vocab); }
function inboxCount()  { return inVocabulary().filter((x) => x.status === "inbox").length; }
function topicCount(k) { return inVocabulary().filter((x) => x.topics.includes(k) && x.status === "active").length; }

/**
 * Out of the Inbox and into its topics — one word, or the whole tab at once.
 *
 * The rail drops the Inbox tab once it is empty, so standing on it would leave you looking at a list
 * with no way back to itself; only the tab moves, and an open word stays open.
 */
function fileWords(ids) {
  const filing = LEXEMES.filter((x) => ids.includes(x.id) && x.status === "inbox");
  if (!filing.length) return;
  filing.forEach((x) => { x.status = "active"; });
  if (state.topic === "inbox" && !inboxCount()) state.topic = "all";
  render();
  toast(filing.length === 1 ? "Filed — it is in its topics now" : `Filed ${filing.length} words`);
}

/* Out of the way — out of Anki, out of a random loop or story, no more pictures or clips — or back.
   `setAside` in `App.tsx`: one write, undone from the toast. */
let asideOpen = (() => { try { return localStorage.getItem("acervo-list-aside-open") === "on"; } catch { return false; } })();
function setAside(ids, aside) {
  const moving = LEXEMES.filter((x) => ids.includes(x.id) && (aside ? x.status !== "aside" : x.status === "aside"));
  if (!moving.length) return;
  moving.forEach((x) => { x.status = aside ? "aside" : "active"; });
  if (state.topic === "inbox" && !inboxCount()) state.topic = "all";
  state.rowMenu = null;
  render();
  toast(aside ? (moving.length === 1 ? "Set aside — it waits at the foot of its topics" : `Set ${moving.length} words aside`)
    : (moving.length === 1 ? "Brought back" : `Brought back ${moving.length} words`));
}

function visible() {
  let rows = inVocabulary();
  const q = searchKey(state.query.trim());
  if (q) {
    rows = rows.filter((x) => {
      const hay = searchKey([x.headword, x.lemma, searchableReading(x), x.shortGloss || "",
        ...x.senses.map((s) => s.definition),
        ...x.senses.flatMap((s) => s.glosses.flatMap((g) => g.terms))].join(" "));
      return hay.includes(q);
    });
  } else if (state.topic === "inbox") {
    rows = rows.filter((x) => x.status === "inbox");
  } else {
    rows = rows.filter((x) => x.status !== "inbox");
    if (state.topic !== "all") rows = rows.filter((x) => x.topics.includes(state.topic));
  }
  const key = (x) => x.headword.replace(/^(el|la|los|las) /, "");
  const sorters = {
    recent: (a, b) => b.createdAt.localeCompare(a.createdAt),
    alpha:  (a, b) => key(a).localeCompare(key(b), state.lang),
    hard:   (a, b) => (b.study ? b.study.difficulty : 99) - (a.study ? a.study.difficulty : 99)
  };
  // Two lists, sorted the same: the words being learned, and those set aside — still in their topic,
  // still found by a search, drawn under a folded rule after the rest (`visibleRows`).
  const sorted = rows.slice().sort(sorters[state.sort]);
  return { rows: sorted.filter((x) => x.status !== "aside"), aside: sorted.filter((x) => x.status === "aside") };
}

function shortGlossOf(x) {
  if (x.shortGloss) return x.shortGloss;
  const first = x.senses[0];
  const pref = vocabOf(x.vocabularyId).glossLangs[0];
  const g = first.glosses.find((y) => y.lang === pref) || first.glosses[0];
  return g ? g.terms.join("; ") : strip(first.definition);
}

/* ── the selection ────────────────────────────────────────────────────────
   Words picked to make a loop or a story from. A word is *marked* — from a row's menu or swipe,
   the article's bar, or the map's peek — never ticked: a thousand words across a dozen topics is not
   a list anyone ticks through, and a mark survives changing topic, searching and opening things,
   which a checkbox in one view never quite does.

   One selection per language, in the order the words were chosen, because a loop and a story are
   each in one language. In the application it is `selection.ts`: this device's, kept in local
   storage, never synced. Here it is memory.

   An entry is a lexeme id, or `map:<w>` for a word the prototype has only on its map — the map and
   the articles are separate fixtures, so a word marked there may have no article to open. */
const picks = {};
/* What the prototype knows about a map-only entry, captured when it was marked. */
const pickedFromMap = {};
let pickUndo = null;

function pickEntry(key) {
  const x = LEXEMES.find((y) => y.id === key);
  if (x) return { key, headword: x.headword, emoji: x.emoji, gloss: shortGlossOf(x), loopable: Boolean(x.primaryGloss), article: x.id };
  const m = pickedFromMap[key];
  return m ? { key, headword: m.headword, emoji: m.emoji, gloss: m.gloss, loopable: Boolean(m.gloss), article: null } : null;
}
function picked(vocab = state.vocab) { return (picks[vocab] || []).map(pickEntry).filter(Boolean); }
const isPicked = (key, vocab = state.vocab) => (picks[vocab] || []).includes(key);
const wordsCount = (n) => `${n} word${n === 1 ? "" : "s"}`;

/* Toggle one word. Says so in a toast only where the bar is not on screen to say it — over an
   article on a phone — since everywhere else the mark and the bar changing is the answer. */
function togglePick(key, vocab = state.vocab) {
  const list = picks[vocab] || (picks[vocab] = []);
  const at = list.indexOf(key);
  if (at >= 0) list.splice(at, 1); else list.push(key);
  if (state.openId && !selBarOverArticle()) toast(at >= 0 ? "Removed from your selection" : `Added to your selection · ${wordsCount(list.length)}`);
  if (!list.length) state.selList = false;
  render();
}
/* Forgetting is one tap, so it is undoable: a selection can be twenty words gathered over an hour. */
function clearPicks(vocab = state.vocab) {
  const before = (picks[vocab] || []).slice();
  if (!before.length) return;
  picks[vocab] = [];
  state.selList = false;
  pickUndo = () => { picks[vocab] = before; render(); };
  render();
  toast("Selection cleared", { label: "Undo", run: () => pickUndo && pickUndo() });
}

/* The key a map point is marked under: the lexeme the prototype has an article for, else the point's
   own word. */
const lexemeByHeadword = new Map();
function pointKey(p) {
  const want = fold(p.headword);
  if (!lexemeByHeadword.has(want)) {
    const hit = LEXEMES.find((x) => fold(x.headword) === want || fold(x.lemma) === want);
    lexemeByHeadword.set(want, hit ? hit.id : null);
  }
  return lexemeByHeadword.get(want) || `map:${p.w}`;
}

/* ── a row with actions ───────────────────────────────────────────────────
   Words, loops and stories are one kind of row, with two ways to the same actions because a
   pointer and a finger do not have the same gestures. A pointer right-clicks and gets `.row-menu`. A
   finger pushes the row aside and finds `.swipe-actions` behind it — scroll-snap rather than touch
   handling, the way the cards already swipe, so there is no pointer arithmetic to get wrong and a
   trackpad gets it for free. `SwipeRow.tsx` in the application.

   Each action is `{ label, menu, tone, attrs, sep }`: the short label the swipe shows, the longer one
   the menu reads, `danger` for red, the data attribute the click handler acts on, and whether a rule
   goes above it in the menu. */
function swipeRow(key, row, actions, shellClass = "") {
  const open = state.rowMenu === key;
  return `<div class="swipe-item" data-row-menu="${key}">
    <div class="swipe-shell${shellClass ? ` ${shellClass}` : ""}">
      ${row}
      <div class="swipe-actions">${actions.map((a) =>
        `<button class="swipe-act${a.tone ? ` ${a.tone}` : ""}" ${a.attrs}>${a.label}</button>`).join("")}</div>
    </div>
    ${open ? `<div class="menu open row-menu" role="menu" style="--menu-x:${state.rowMenuAt.x}px;--menu-y:${state.rowMenuAt.y}px">
      ${actions.map((a) => `${a.sep ? '<div class="menu-sep"></div>' : ""}<button role="menuitem"${a.tone === "danger" ? ' class="danger"' : ""} ${a.attrs}>${a.menu}</button>`).join("")}
    </div>` : ""}
  </div>`;
}

/* ── chrome ──────────────────────────────────────────────────────────── */

function renderRail() {
  const rail = $("#rail");
  const tab = (id, icon, name, count, on) => `
    <button class="tab ${on ? "on" : ""}" data-topic="${id}" title="${name}">
      <span class="ic">${icon}</span><span class="nm">${name}</span>
      ${count !== null ? `<span class="cnt">${count}</span>` : ""}
    </button>`;
  const all = inVocabulary().filter((x) => x.status === "active").length;
  /* A topic is "on" only while the list is what is showing, not behind a surface of its own. */
  const listing = !state.map && !state.loops && !state.stories;
  rail.innerHTML =
    tab("all", "\u{1F4D6}", "All", all, state.topic === "all" && listing) +
    (inboxCount() ? tab("inbox", "\u{1F4E5}", "Inbox", inboxCount(), state.topic === "inbox" && listing) : "") +
    /* A view of every word rather than a topic, so it sits with All and not among the topics. */
    `<button class="tab ${state.map ? "on" : ""}" data-map-open title="Map">
      <span class="ic">\u{1F5FA}\uFE0F</span><span class="nm">Map</span></button>` +
    '<div class="rail-sep"></div>' +
    TOPICS.map((t) => tab(t.key, t.icon, t.name, topicCount(t.key) || null, state.topic === t.key && listing)).join("") +
    /* Made for you, as the application's rail has it: the things built out of your words. Counted
       without the archived ones, which are kept but are not what the list is for. */
    '<div class="rail-sep"></div>' +
    `<button class="tab ${state.loops ? "on" : ""}" data-surface="loops" title="Loops">
      <span class="ic">${ICON.note}</span><span class="nm">Loops</span><span class="cnt">${loopsIn(state.vocab).filter((one) => !one.archived).length}</span></button>` +
    `<button class="tab ${state.stories ? "on" : ""}" data-surface="stories" title="Stories">
      <span class="ic">\u{1F4D6}</span><span class="nm">Stories</span><span class="cnt">${storiesIn(state.vocab).filter((one) => !one.archived).length}</span></button>` +
    (nowLoaded() ? railNow() : "");
}

/* What is playing, at the foot of the rail on a tablet or a desktop: the rail is where the way in
   already is, and it is on screen at every width a list is — so the top bar, which carries search,
   Add, sync and the language, no longer has to make room. The ring is how far it has got. */
function railNow() {
  const next = nowNext();
  return `<div class="rail-now" role="group" aria-label="Now playing">
    <button class="rail-now-play" id="railPlay" aria-label="Play"><span class="glyph">${ICON.play}</span></button>
    <button class="rail-now-what" id="railOpen" title="Open it"><span class="rail-now-title"></span><span class="rail-now-sub"></span></button>
    <button class="rail-now-next" id="railNext" aria-label="${listening === "story" ? "The next story" : "The next loop"}"${next ? "" : " disabled"}>${ICON.next}</button>
  </div>`;
}

/* The switcher lists vocabularies, not languages: two of one language are two rows, told apart by
   their names. The button keeps the flag and the language's code. */
function renderLangButton() {
  const v = vocabOf(state.vocab);
  /* With no vocabulary there is none to name or switch to. */
  $("#langBtn").style.display = state.start === "empty" ? "none" : "";
  $("#langBtn").innerHTML = `<span class="flag">${v.flag}</span><span class="code">${v.code.toUpperCase()}</span>`;
  $("#langBtn").setAttribute("aria-label", `Vocabulary: ${shownName(v)}`);
  $("#langMenu").innerHTML =
    '<div class="label menu-label">Vocabulary</div>' +
    VOCABULARIES.map((x) => `<button data-vocab="${x.id}" class="${x.id === state.vocab ? "on" : ""}">
        <span>${x.flag}</span><span>${esc(shownName(x))}</span>
        <span class="cnt">${LEXEMES.filter((y) => y.vocabularyId === x.id).length}</span>
      </button>`).join("");
}

/* ── the quick start ─────────────────────────────────────────────────────
   What a new Acervo opens on (`docs/features/quick-start.md`): `state.start` is "empty" with no
   vocabulary, where it is the whole page, and "words" once there is one, where it stays above the
   list until it is closed. `QuickStart.tsx` in the application. */
function renderQuickStart() {
  const words = state.start === "words";
  const step = (n, done, title, body) => `<li${done ? ' class="done"' : ""}>
      <span class="qs-mark"${done ? ' role="img" aria-label="Done"' : ""}>${done ? ICON.check : n}</span>
      <div><h2>${title}</h2>${body}</div>
    </li>`;
  const link = (text) => `<button type="button" class="link-btn">${text}</button>`;
  return `<section class="quick-start" aria-label="Quick start">
    <h1>Welcome to Acervo</h1>
    ${words ? `<button type="button" class="icon-btn qs-close" id="startClose" aria-label="Close the quick start">${ICON.close}</button>` : ""}
    <p class="qs-lead">Your personal vocabulary, written with the help of language models.</p>
    <ol>
      ${step(1, words, "Start a vocabulary", `<p>A vocabulary holds the words you are learning, with their meanings, examples and pictures.</p>
        <p><span class="qs-keep">${link("Create your own")},</span> or ${link("download a ready-made one")}, leave it zipped, and <span class="qs-keep">${link("import it")}.</span></p>`)}
      ${step(2, false, "Add a dictionary", `<p>A dictionary is a reference: Acervo looks words up in it and checks what a model writes. Its words are not added to your vocabulary.</p>
        <p>${link("Choose dictionaries")}</p>`)}
      ${step(3, false, "Add a provider", `<p>A provider is a company whose language models write the entries for words you add. Some are free. Reading a ready-made vocabulary needs none.</p>
        <p>${link("Add a provider")} · ${link("How to get a key")}</p>`)}
    </ol>
  </section>`;
}

/* ── list view ───────────────────────────────────────────────────────── */

function renderList() {
  if (state.start === "empty") return renderQuickStart();
  const { rows, aside } = visible();
  const q = state.query.trim();
  let title, icon, sub;
  if (q) {
    title = "Search"; icon = "\u{1F50D}";
    const found = rows.length + aside.length;
    sub = `${found} match${found === 1 ? "" : "es"} for “${esc(q)}” in ${esc(shownName(vocabOf(state.vocab)))}`;
  } else if (state.topic === "inbox") {
    title = "Inbox"; icon = "\u{1F4E5}";
    sub = "Captured, processed, waiting for your review";
  } else if (state.topic === "all") {
    title = "All words"; icon = "\u{1F4D6}";
    sub = `${rows.length} in ${esc(shownName(vocabOf(state.vocab)))}`;
  } else {
    const t = topicOf(state.topic);
    title = t.name; icon = t.icon;
    sub = `${rows.length} word${rows.length === 1 ? "" : "s"} in ${esc(shownName(vocabOf(state.vocab)))}`;
  }

  // Only the Inbox tab itself, never a search that happens to turn up unreviewed words: those rows
  // are an answer to a question, not a pile to be emptied.
  const fileable = !q && state.topic === "inbox" ? rows : [];

  const sortBtn = (id, text) => `<button class="sort-btn ${state.sort === id ? "on" : ""}" data-sort="${id}">${text}</button>`;
  const strength = (x) => {
    const s = x.study ? Math.min(4, Math.max(1, Math.round(Math.log10(Math.max(x.study.stability, 1.1)) * 1.7 + 1))) : 0;
    return `<span class="strength" title="${x.study ? `stability ${x.study.stability} d · difficulty ${x.study.difficulty}` : "not scheduled yet"}">` +
      [1, 2, 3, 4].map((i) => `<i class="${i <= s ? "f" : ""}"></i>`).join("") + "</span>";
  };

  const wordRow = (x) => {
    const on = isPicked(x.id);
    return swipeRow(`word:${x.id}`, `
        <button class="row${x.status === "inbox" ? " inbox" : ""}${x.status === "aside" ? " aside" : ""}${on ? " picked" : ""}" data-open="${x.id}">
          <span class="plate">${x.emoji || "\u{1F4C4}"}${on ? `<span class="pick-badge" role="img" aria-label="Selected">${ICON.check}</span>` : ""}</span>
          <span>
            <span class="word">${headwordHtml(x)}${x.reading ? `<span class="rdg">${readingHtml(x)}</span>` : ""}</span>
            <span class="gloss">${esc(shortGlossOf(x))}</span>
          </span>
          <span class="meta">
            ${fillingOf(x) ? '<span class="working-mark" role="img" aria-label="Still filling in" title="Still filling in"></span>' : ""}
            ${x.senses.length > 1 ? `<span class="senses">${x.senses.length} senses</span>` : ""}
            ${x.status === "inbox" ? '<span class="prov">unreviewed</span>' : strength(x)}
          </span>
        </button>`, [
          { label: on ? "Unselect" : "Select", menu: on ? "Remove from selection" : "Add to selection", tone: "pick", attrs: `data-pick="${x.id}"` },
          x.status === "aside"
            ? { label: "Bring back", menu: "Bring it back", attrs: `data-word-back="${x.id}"` }
            : { label: "Set aside", menu: "Set it aside", attrs: `data-word-aside="${x.id}"` },
          { label: "Delete", menu: "Delete this word", tone: "danger", attrs: `data-word-delete="${x.id}"`, sep: true }
        ]);
  };

  return `${state.start && !q && state.topic === "all" ? renderQuickStart() : ""}
    <div class="list-head">
      <div>
        <h1><span class="ic">${icon}</span>${esc(title)}</h1>
        <p class="label sub">${sub}</p>
      </div>
      <div class="sortbar">
        ${fileable.length ? `<button class="sort-btn" id="fileAllBtn">File all ${fileable.length}</button>` : ""}
        ${sortBtn("recent", "Recent")}${sortBtn("alpha", "A–Z")}${sortBtn("hard", "Hardest")}
      </div>
    </div>
    <div class="rows">
      ${rows.length ? rows.map(wordRow).join("")
      : aside.length ? ""
      : q ? `<p class="ext-status none-yours">No words of yours match “${esc(q)}”.</p>`
          : '<p class="empty">Nothing here yet.</p>'}
    </div>
    ${aside.length ? `<div class="aside-section">
      ${q ? `<div class="list-sep"><span class="label">Set aside · ${aside.length}</span></div>`
        : `<button type="button" class="list-sep fold" id="asideFold" aria-expanded="${asideOpen}">
            <span class="caret">${ICON.caret}</span><span class="label">Set aside · ${aside.length}</span></button>`}
      ${q || asideOpen ? `<div class="rows">${aside.map(wordRow).join("")}</div>` : ""}
    </div>` : ""}
    ${renderExternal()}`;
}

/* ── article view ────────────────────────────────────────────────────────
   One article, two ways to read it. **Page** is the whole entry scrolled top to bottom, and is where
   the conversation lives, because an edit that reorders senses needs every sense in view. **Cards**
   is one thing at a time, swiped left and right, for glancing at a word on a phone. Both draw from
   the same record and neither has anything the other lacks except the ask dock.

   Everything that used to sit under a sentence as a badge — origin, model, "unapproved", the
   picture's style, where a clip starts — is gone from the reading surface. Nobody reads them while
   learning a word, and what little is worth keeping lives in Details. */

/* Plain words rather than a grammarian's abbreviations: "noun, feminine", not "n. · f.". */
const POS_WORD = { noun: "noun", verb: "verb", adj: "adjective", adv: "adverb", pron: "pronoun", det: "determiner", num: "numeral", prep: "preposition", conj: "conjunction", particle: "particle", phrase: "phrase", idiom: "idiom", expression: "expression" };
const REGISTER_WORD = { colloquial: "informal", formal: "formal", slang: "slang", vulgar: "vulgar" };
const DIALECT_WORD = { "es-ES": "Spain", "es-MX": "Mexico", "es-AR": "Argentina", "en-GB": "British", "en-US": "American" };

function grammarWords(x) {
  const bits = [(POS_WORD[x.pos] || x.pos) + (x.gender ? `, ${x.gender}` : "")];
  if (x.register && x.register !== "neutral") bits.push(REGISTER_WORD[x.register] || x.register);
  if (x.dialect) bits.push(DIALECT_WORD[x.dialect] || x.dialect);
  return bits.join(" · ");
}

/* Where the word is filed, as a quiet line rather than a row of chips. */
function placeLine(x) {
  const status = x.status === "inbox" ? "Inbox" : x.status === "aside" ? "Set aside" : null;
  const topics = x.topics.map((k) => topicOf(k).name).join(", ");
  return [status, topics].filter(Boolean).join(" — ");
}

/* A small listen button after a sentence. `always` keeps it visible where hovering is possible. */
function say(text, extra = "") {
  return `<button class="say${extra ? ` ${extra}` : ""}" data-say="${esc(strip(text))}" aria-label="Listen">${ICON.play}</button>`;
}
const sayTranslation = (text) => (state.sayTranslations ? say(text, "say-tr") : "");

/* A sentence with its listen button glued to the last word, so the button never wraps onto a line
   of its own. Left alone when the last word is inside markup, which only a painted proposal has. */
function spoken(html, button) {
  if (!button) return html;
  const tail = html.match(/(\S+)$/);
  if (!tail || /[<>]/.test(tail[1])) return html + button;
  return `${html.slice(0, tail.index)}<span class="say-tail">${tail[1]}${button}</span>`;
}

/* A video title is the loudest text a creator can write and the least useful thing on the page, so
   it is made quiet by rule rather than by taste: hashtags and emoji out, everything lower case. */
function quietTitle(s) {
  return String(s)
    .replace(/#[\p{L}\p{N}_]+/gu, " ")
    .replace(/[0-9#*]\u{FE0F}?\u{20E3}/gu, "")
    .replace(/\p{Extended_Pictographic}|\p{Regional_Indicator}|\p{Emoji_Presentation}|[\u{FE0F}\u{200D}\u{20E3}\u{E0020}-\u{E007F}\u{1F3FB}-\u{1F3FF}]/gu, "")
    .replace(/\s*[|•]\s*/g, " · ")
    .replace(/\s+/g, " ")
    .replace(/^[\s·:\-–—]+|[\s·:\-–—]+$/g, "")
    .toLowerCase();
}

const isClip = (e) => Boolean(e.clip);
const isOwn = (e) => e.origin === "attestation" || e.origin === "manual";

/* Written examples first, clips last: a clip is the least legible way to meet a sentence. */
function orderedExamples(s) {
  const items = s.examples.map((e, at) => ({ e, at }));
  return [...items.filter(({ e }) => !isClip(e)), ...items.filter(({ e }) => isClip(e))];
}

/* A sentence you supplied is shown once, in its sense. "Where you met it" keeps only the ones no
   example was drawn from. */
function looseAttestations(x) {
  const used = new Set(x.senses.flatMap((s) => s.examples.map((e) => e.sourceAttestationId).filter(Boolean)));
  return x.attestations.filter((a) => !a.id || !used.has(a.id));
}

/* A sense's own emoji and its domain, whichever it has: most real senses have an emoji and no domain,
   and showing the emoji only beside a domain left them as bare numbers. */
const senseName = (s) => [s.emoji, s.domain].filter(Boolean).join(" ");

function clipLine(e) {
  /* Calm, but plainly a thing to press: an outlined pill with a film icon, in ink rather than teal.
     The channel leads — it says what kind of speech this is, which is why you would open it — and
     the video's own title follows, quieter, and is what truncation eats first. The corner arrow is
     the one mark that says this opens something rather than captioning the sentence above it. */
  const channel = e.clip.channel ? e.clip.channel.toLowerCase() : "";
  const title = quietTitle(e.clip.title);
  const parts = [];
  if (channel) parts.push(`<span class="ch">${esc(channel)}</span>`);
  if (channel && title) parts.push(" · ");
  if (title) parts.push(`<span class="ti">${esc(title)}</span>`);
  return `
    <button class="clip-line" data-clip="1" aria-label="Play the clip">
      <span class="film">${ICON.film}</span><span class="src">${parts.join("") || "clip"}</span><span class="go">${ICON.open}</span>
    </button>`;
}

/* ── the server's work on a word ──────────────────────────────────────
   A word still being filled in carries `filling`. The application reads the same states from its
   job stream; here they are a fixture, overridable with `?fill=searching|none|failed|off`. */
function fillingOf(x) {
  const asked = new URLSearchParams(location.search).get("fill");
  if (!x.filling || asked === "off") return null;
  return asked ? { ...x.filling, clips: asked } : x.filling;
}

function progressStrip(x) {
  const filling = fillingOf(x);
  if (!filling) return "";
  if (filling.clips === "failed") {
    return `<div class="progress-strip failed" role="status"><span>Couldn't search recorded speech</span>`
      + '<span class="sep">·</span><button class="strip-action">Try again</button>'
      + '<button class="strip-dismiss" aria-label="Dismiss">×</button></div>';
  }
  const phases = filling.phases.filter(([text]) => filling.clips === "searching" || !text.startsWith("Finding"));
  return `<div class="progress-strip" role="status">${phases.map(([text, now], i) =>
    `${i ? '<span class="sep">·</span>' : ""}<span${now ? ' class="now"' : ""}>${esc(text)}</span>`).join("")}</div>`;
}

function clipSlot(s, i, x) {
  const filling = fillingOf(x);
  if (!filling || s.examples.some(isClip)) return "";
  if (filling.clips === "searching") {
    return `<div class="clip-slot" role="status" aria-label="Looking for a recorded example">
      <span class="clip-slot-play"></span><span class="clip-slot-bars"><span></span><span></span><span></span></span></div>`;
  }
  if (filling.clips === "none") return '<p class="clip-none">No recorded example</p>';
  if (filling.clips === "failed" && i === 0) {
    return '<p class="clip-none failed">Couldn\'t search recorded speech <span class="sep">·</span> <button class="strip-action">Try again</button></p>';
  }
  return "";
}

function pictureFrame(im) {
  /* `drawing` stands in for a picture the queue is drawing right now: the frame holds its place and
     says so, the same on the page and on a card. */
  return im.drawing ? `
    <figure class="sense-image">
      <button class="sense-image-frame is-pending is-busy" data-picture><span class="sense-image-empty">Drawing…</span></button>
    </figure>` : `
    <figure class="sense-image">
      <button class="sense-image-frame" data-picture aria-label="Open the picture"><img src="${im.src}" alt="" loading="lazy"></button>
    </figure>`;
}

function attestationBlock(a) {
  return `
    <div class="att${a.photo ? " has-photo" : ""}">
      ${a.photo ? `<button class="att-photo" data-photo="${esc(a.photo)}" aria-label="Open the photo"><img src="${a.photo}" alt=""></button>` : ""}
      <div class="att-text">
        <p class="t">${spoken(esc(a.text), say(a.text))}</p>
        ${a.translation ? `<p class="tr">${spoken(esc(a.translation), sayTranslation(a.translation))}</p>` : ""}
        <p class="src">
          ${a.sourceTitle ? (a.sourceUrl ? `<a href="${a.sourceUrl}">${esc(a.sourceTitle)}</a>` : `<span>${esc(a.sourceTitle)}</span>`) : ""}
          <span class="when">${esc(a.capturedAt)}</span>
        </p>
      </div>
    </div>`;
}

/* Which blocks a painted proposal touches. Position-based on purpose: this is a picture of the
   design, and the application computes the real thing from `diffDrafts`. */
function reviewMark(kind, index) {
  if (!state.review) return "";
  if (kind === "example" && index === 0) return " mark mark-add mark-current";
  if (kind === "example" && index === 1) return " mark mark-cut";
  if (kind === "example" && index === 2) return " mark mark-change";
  if (kind === "sense" && index === 0) return " mark mark-change";
  if (kind === "sense" && index === 1) return " mark mark-moved";
  if (kind === "note" && index === 0) return " mark mark-change";
  if (kind === "note" && index === 1) return " mark mark-cut";
  return "";
}

/* ── Page ── */

/* Every section folds on its own. Kept across re-renders per word, so opening Details stays open
   while a play button or the dock redraws the article. */
const folded = new Map();
const isFolded = (key, byDefault) => (folded.has(key) ? folded.get(key) : byDefault);

function section(key, byDefault, rail, body, extra = "") {
  const shut = isFolded(key, byDefault);
  return `
    <section class="sec${shut ? " folded" : ""}${extra}" data-fold="${esc(key)}">
      <div class="rail-l"><button class="inner sec-toggle" aria-expanded="${!shut}">
        <span class="caret">${ICON.caret}</span>${rail}
      </button></div>
      <div class="body">${body}</div>
    </section>`;
}

function exampleBlock(e, at) {
  const mark = reviewMark("example", at);
  const glyph = mark.includes("mark-add") ? "+" : mark.includes("mark-cut") ? "−" : mark ? "~" : "";
  /* The glyph is a direct child of the block and absolutely positioned — never inside the
     paragraph, which is what used to push a marked block's text right of its neighbours. */
  const text = mark.includes("mark-change")
    ? `${e.text.replace(/\.$/, "")} <span class="wd-del">un montón</span><span class="wd-ins">muchísimo</span>.`
    : e.text;
  return `
    <div class="ex${isOwn(e) ? " own" : ""}${isClip(e) ? " clip-ex" : ""}${mark}" data-record="${esc(e.id || "")}">
      ${glyph ? `<span class="mark-glyph">${glyph}</span>` : ""}
      <div class="ex-text">
        <p class="t">${spoken(text, say(e.text))}</p>
        ${e.translation ? `<p class="tr">${spoken(e.translation, sayTranslation(e.translation))}</p>` : ""}
        ${isOwn(e) ? `<span class="own-tag">${ICON.met}your sentence</span>` : ""}
        ${e.note ? `<p class="tr ex-note">${ICON.pencil} ${esc(e.note)}</p>` : ""}
        ${isClip(e) ? clipLine(e) : ""}
      </div>
      <button class="ask-anchor" aria-label="Ask about this example">${ICON.ask}</button>
    </div>`;
}

function senseSection(s, i, x) {
  const mark = reviewMark("sense", i);
  const glossLine = (g) => `<div class="gloss-line"><span class="lg">${esc(g.lang)}</span><span class="tm">${g.terms.map((t) => `<b>${esc(t)}</b>`).join(" · ")}</span></div>`;
  const rail = `
    <span class="num">${state.review && mark
      ? `<span class="mark-glyph">${mark.includes("mark-moved") ? ICON.moved : "~"}</span>` : ""}${String(i + 1).padStart(2, "0")}</span>
    <span class="label">${senseName(s) ? esc(senseName(s)) : "Sense"}</span>
    ${state.review && mark.includes("mark-moved") ? '<span class="label mark-was">was 01</span>' : ""}`;
  const body = `
    <div class="sense-head">
      <p class="sense-def${state.review && mark.includes("mark-change") ? " field-change" : ""}">${spoken(esc(s.definition), say(s.definition))}</p>
      ${s.images.length ? "" : `<button class="ask-anchor picture-anchor" data-add-picture aria-label="Add a picture" title="Add a picture">${ICON.picture}</button>`}
      ${s.examples.some(isClip) ? "" : `<button class="ask-anchor clip-anchor" data-find-clip aria-label="Find a clip" title="Find a clip">${ICON.film}</button>`}
      ${x.status === "aside" ? "" : `<button class="ask-anchor map-anchor" data-map-show="${esc(x.headword)}" data-map-order="${i}"
        aria-label="Show on the map" title="Show on the map">${ICON.map}</button>`}
      <button class="ask-anchor" aria-label="Ask about this meaning">${ICON.ask}</button>
    </div>
    <div class="glosses">${s.glosses.map(glossLine).join("")}</div>
    ${s.images.map(pictureFrame).join("")}
    ${orderedExamples(s).map(({ e, at }) => exampleBlock(e, at)).join("")}
    ${clipSlot(s, i, x)}`;
  return section(`${x.id}:sense:${i}`, false, rail, body, mark);
}

function detailsBody(x) {
  const models = [...new Set([
    ...x.senses.flatMap((s) => s.examples.map((e) => e.modelId)),
    x.imageModelId
  ].filter(Boolean))];
  const fact = (k, v) => `<div><dt>${k}</dt><dd>${v}</dd></div>`;
  return `
    <dl class="facts">
      ${fact("id", esc(x.id))}${fact("added", esc(x.createdAt))}${fact("edited", esc(x.editedAt))}${fact("rev", x.revision)}
      ${models.length ? `<div class="wide"><dt>made with</dt><dd>${models.map(esc).join(", ")}</dd></div>` : ""}
    </dl>
    ${x.study ? `
      <div class="stats">
        <div class="stat"><div class="label">Stability</div><div class="v">${x.study.stability}<small> d</small></div></div>
        <div class="stat"><div class="label">Difficulty</div><div class="v">${x.study.difficulty}<small>/10</small></div></div>
        <div class="stat"><div class="label">Retrievability</div><div class="v">${Math.round(x.study.retrievability * 100)}<small>%</small></div></div>
        <div class="stat"><div class="label">Reps · lapses</div><div class="v">${x.study.reps}<small> · ${x.study.lapses}</small></div></div>
        <div class="stat"><div class="label">Last review</div><div class="v" style="font-size:14px">${esc(x.study.lastReview)}</div></div>
      </div>` : ""}`;
}

/* A word's forms, drawn only where a dictionary has them (`FORMS` in data.js). */
const formsBody = (x) => `${formTables(FORMS[x.lemma].tables)}
  <p class="ext-credit"><span>${esc(FORMS[x.lemma].attribution)}</span></p>`;

const dictionaryBody = (x) =>
  `<p class="hint">Looked up in the dictionaries you have switched on, when this opens. Nothing is fetched in the prototype for «${esc(x.lemma)}».</p>`;

function notesList(x) {
  return `<ul class="notes">${x.notes.map((n, i) => {
    const mark = reviewMark("note", i);
    const glyph = mark.includes("mark-add") ? "+" : mark.includes("mark-cut") ? "−" : mark ? "~" : "";
    /* A reworded note is one change with the words that moved, not a delete beside an add. */
    const body = mark.includes("mark-change")
      ? `${n.replace(/\.$/, "")} <span class="wd-del">verb</span><span class="wd-ins">verbo</span>.`
      : n;
    return `<li class="${mark.replace(" mark ", "mark ").trim()}" data-note="${i}">${
      glyph ? `<span class="mark-glyph">${glyph}</span>` : ""}${body}</li>`;
  }).join("")}</ul>`;
}

function masthead(x) {
  const place = placeLine(x);
  /* Two lines beside the plate: the word with its play button, then how it sounds and what it is.
     Where it is filed trails that second line in small mono — it says something about the word, so
     it stays in view, but it should not cost a line of its own. */
  return `
    <div class="masthead">
      <div class="head-row">
        <div class="emoji-plate">${x.emoji || "\u{1F4C4}"}</div>
        <div class="head-text">
          ${readHeadword(x)
            ? `<div class="head-line ${readHeadword(x).line}"><h1 class="headword" lang="${x.language}" aria-label="${esc(x.headword)}">${readHeadword(x).html}</h1>${say(x.headword, "always head")}${writeButton(x)}</div>`
            : `<div class="head-line"><h1 class="headword">${headwordHtml(x)}</h1>${say(x.headword, "always head")}</div>
          ${x.reading ? `<div class="reading">${readingHtml(x)}</div>` : ""}`}
          <div class="pron-row">
            ${x.ipa ? `<button class="ipa ipa-open" data-ipa aria-haspopup="dialog" aria-expanded="false">${esc(x.ipa)}</button>` : ""}
            <span class="gram">${esc(grammarWords(x))}</span>
            ${place ? `<span class="place">${esc(place)}</span>` : ""}
          </div>
        </div>
      </div>
    </div>`;
}

/* ── the ask dock ─────────────────────────────────────────────────────
   `docs/features/article-chat.md` §7. Pinned to the bottom of the article pane and growing upward
   into a sheet; one component and one set of states at every width, because a side pane would cut
   the 780 px article column to about 400 px on the tablet this is mostly read on.

   Painted here at whichever detent `state.ask` names, the way the editor pane is painted rather
   than run: the prototype has no bundler and nothing here talks to a server. The application's
   `AskDock.tsx` is the same surface with the same classes. */
function renderAsk(x) {
  const at = state.ask || "dock";
  const thread = at === "dock" ? "" : `
    <header class="ask-head">
      <button class="ask-grab" aria-label="Expand the conversation">${ICON.chevron}</button>
      ${at === "full" ? `<span class="ask-subject"><span class="ask-emoji">${x.emoji || "📄"}</span>${esc(x.headword)}</span>` : ""}
      <span class="spacer"></span>
      <button class="link-btn">Clear</button>
      <button class="icon-btn" aria-label="Close the conversation">${ICON.close}</button>
    </header>
    <div class="ask-thread">
      <div class="ask-turn you"><span class="ask-who">you</span><p>How is this different from «el traje»?</p></div>
      <div class="ask-turn acervo">
        <span class="ask-who">${ICON.ask}</span>
        <p>${"«el traje» is any outfit or suit — a business suit, a regional costume. «el disfraz» is worn to be taken for someone else: carnival, theatre, a party. You already have «el traje» under Appearance."}</p>
      </div>
      <div class="ask-card">
        <div class="ask-card-head"><span class="ask-card-mark">${ICON.pencil}</span>Adds the contrast with «el traje» to the notes.</div>
        <div class="ask-card-foot">
          <span class="label">1 change · notes</span>
          <span class="spacer"></span>
          <button class="tb-btn primary">Review</button>
        </div>
      </div>
      <div class="ask-followups">
        <button class="ask-followup">One more example</button>
        <button class="ask-followup">How do I remember it?</button>
      </div>
    </div>`;
  return `
    <section class="ask ask-${at}" aria-label="Conversation about ${esc(x.headword)}">
      ${thread}
      ${state.askFocus ? `<div class="ask-chips">
        <button type="button" class="ask-chip">${esc(state.askFocus)}${ICON.close}</button>
      </div>` : ""}
      <form class="ask-bar" onsubmit="return false">
        <span class="ask-mark">${ICON.ask}</span>
        <textarea class="ask-input" rows="1" aria-label="Ask about ${esc(x.headword)}"
          placeholder="Ask about ${esc(x.headword)}…"></textarea>
        <button type="submit" class="ask-send" aria-label="Ask">${ICON.send}</button>
      </form>
    </section>`;
}

function renderArticle(x, opts) {
  const meta = !opts || opts.meta !== false;
  /* The Add view's preview (`meta: false`) carries the same bar over a chat proposal, with Accept
     where Save changes is: nothing there is stored, so taking a change in is not yet a write. */
  const review = state.review ? `
    <div class="review-bar">
      <span class="review-mark">${ICON.pencil}</span>
      <span class="label">3 changes<span class="review-long"> proposed</span></span>
      <div class="review-nav">
        <button aria-label="Previous change" disabled>${ICON.chevron}</button>
        <span class="review-at">1/3</span>
        <button aria-label="Next change"><span class="review-down">${ICON.chevron}</span></button>
      </div>
      <span class="spacer"></span>
      <button class="tb-btn" id="discardBtn">Discard</button>
      ${meta
        ? '<button class="tb-btn primary" id="saveProposal">Save<span class="review-long"> changes</span></button>'
        : '<button class="tb-btn primary" id="acceptProposal">Accept</button>'}
    </div>` : "";
  const key = (part) => `${x.id}:${part}`;
  const met = looseAttestations(x);

  /* Notes, then where you met it, then the two things you open on purpose. */
  return `
    ${review}
    ${masthead(x)}
    ${meta ? progressStrip(x) : ""}
    ${x.senses.map((s, i) => senseSection(s, i, x)).join("")}
    ${x.notes.length ? section(key("notes"), false,
      `<span class="num">${ICON.pencil}</span><span class="label">Notes</span>`, notesList(x)) : ""}
    ${met.length ? section(key("met"), false,
      `<span class="num">${ICON.met}</span><span class="label">Where you met it</span>`, met.map(attestationBlock).join("")) : ""}
    ${meta && FORMS[x.lemma] ? section(key("forms"), true,
      `<span class="num">${ICON.grid}</span><span class="label">Forms</span>`, formsBody(x)) : ""}
    ${meta ? section(key("dict"), true,
      `<span class="num">${ICON.book}</span><span class="label">Other dictionaries</span>`, dictionaryBody(x)) : ""}
    ${meta ? section(key("details"), true,
      `<span class="num">${ICON.info}</span><span class="label">Details</span>`, detailsBody(x)) : ""}`;
}

/* ── Cards ───────────────────────────────────────────────────────────────
   One sense at a time, and inside a sense one sentence at a time. The definition and its gloss stay
   at the top of every card of their sense, because a sentence is only worth reading against the
   meaning it illustrates. The picture is the part that gives way when a card is short of room; if a
   card still cannot fit — a very long sentence — that card alone scrolls, and nothing forbids it. */

function cardExample(e, quoted = false) {
  return `
    <div class="card-ex${isOwn(e) ? " own" : ""}${isClip(e) ? " clip-ex" : ""}">
      <p class="t">${quoted ? '<span class="quote-mark" aria-hidden="true">“</span>' : ""}${spoken(e.text,
        (quoted ? '<span class="quote-mark" aria-hidden="true">”</span>' : "") + say(e.text))}</p>
      ${e.translation ? `<p class="tr">${spoken(e.translation, sayTranslation(e.translation))}</p>` : ""}
      ${isOwn(e) ? `<span class="own-tag">${ICON.met}your sentence</span>` : ""}
      ${isClip(e) ? clipLine(e) : ""}
    </div>`;
}

function cardsFor(x) {
  const cards = [];
  x.senses.forEach((s, i) => {
    const items = orderedExamples(s);
    const picture = s.images[0] || null;
    const anchored = picture && Number.isInteger(picture.anchor) ? picture.anchor : null;
    /* A picture goes on the card of the sentence it was drawn from — a clip's included, so a clip
       and its picture share a card. A picture drawn from the sense alone opens the sense. */
    const spotOn = (c) => (anchored === null ? c === 0 : Boolean(items[c]) && items[c].at === anchored);
    /* A card is for reading: the picture if it exists, the page's frame while one is being drawn,
       and otherwise nothing — pictures are asked for on the page. */
    const visualAt = (c) => !spotOn(c) ? ""
      : picture && picture.drawing ? `<div class="card-frame">${pictureFrame(picture)}</div>`
      : picture ? `<div class="card-pic" role="img"><img src="${picture.src}" alt=""></div>`
      : "";
    const glossLines = s.glosses.map((g) =>
      `<p class="card-gloss"><span class="lg">${esc(g.lang)}</span>${g.terms.map(esc).join(" · ")}</p>`).join("");
    const count = Math.max(items.length, 1);
    for (let c = 0; c < count; c++) {
      const item = items[c];
      const visual = visualAt(c);
      /* Only words: an epigraph between two ivy leaves. No sentence either: the leaves alone. */
      const quoted = !visual && Boolean(item);
      const bare = !visual && !item;
      cards.push({
        group: `s${i}`,
        // A domain names a sense well enough alone; otherwise its emoji and its number, as the map shows it.
      chip: s.domain ? esc(senseName(s)) : [s.emoji, String(i + 1)].filter(Boolean).join(" "),
        html: `
          <div class="card-sense">
            <p class="card-def">${spoken(esc(s.definition), say(s.definition))}</p>
            ${glossLines}
          </div>
          <div class="card-main${quoted ? " quoted" : ""}${bare ? " bare" : ""}">
            ${visual}
            ${quoted ? `<span class="card-ornament above" aria-hidden="true">${ICON.hedera}</span>` : ""}
            ${item ? cardExample(item.e, quoted) : ""}
            ${quoted ? `<span class="card-ornament below" aria-hidden="true">${ICON.hedera}</span>` : ""}
            ${bare ? `<span class="card-ornament pair" aria-hidden="true">${ICON.hedera}${ICON.hedera}</span>` : ""}
          </div>
          ${count > 1 ? `<span class="card-pos">${c + 1} / ${count}</span>` : ""}`
      });
    }
  });
  if (x.notes.length) cards.push({ group: "notes", chip: `${ICON.pencil} Notes`,
    html: `<h2 class="card-title">Notes</h2><div class="card-main top">${notesList(x)}</div>` });
  const met = looseAttestations(x);
  if (met.length) cards.push({ group: "met", chip: `${ICON.met} Met it`,
    html: `<h2 class="card-title">Where you met it</h2><div class="card-main top">${met.map(attestationBlock).join("")}</div>` });
  if (FORMS[x.lemma]) cards.push({ group: "forms", chip: "Forms",
    html: `<h2 class="card-title">Forms</h2><div class="card-main top">${formsBody(x)}</div>` });
  cards.push({ group: "dict", chip: "Dictionaries",
    html: `<h2 class="card-title">Other dictionaries</h2><div class="card-main top">${dictionaryBody(x)}</div>` });
  cards.push({ group: "details", chip: "Details",
    html: `<h2 class="card-title">Details</h2><div class="card-main top">${detailsBody(x)}</div>` });
  return cards;
}

function renderCards(x) {
  const cards = cardsFor(x);
  state.card = Math.max(0, Math.min(state.card, cards.length - 1));
  const groups = [...new Map(cards.map((c, i) => [c.group, { at: cards.findIndex((d) => d.group === c.group), chip: c.chip }])).entries()];
  const current = cards[state.card].group;
  return `
    <div class="cards">
      <header class="cards-head">
        <div class="cards-word">
          <span class="cw-emoji">${x.emoji || "\u{1F4C4}"}</span>
          <div class="cw-line" data-length="${x.headword.length > 24 ? "long" : x.headword.length > 14 ? "mid" : "short"}"><h1 class="cw-headword">${headwordHtml(x)}</h1>${say(x.headword, "always head")}${writeButton(x)}</div>
          ${x.reading ? `<span class="reading">${readingHtml(x)}</span>` : ""}
        </div>
        <nav class="cards-nav" aria-label="Senses and sections">
          ${groups.map(([group, g], index) => `${!group.startsWith("s") && index > 0 && groups[index - 1][0].startsWith("s") ? '<span class="cards-sep" aria-hidden="true"></span>' : ""}<button class="cards-chip${group === current ? " on" : ""}${group.startsWith("s") ? "" : " aside"}"
            data-go="${g.at}" data-group="${group}">${g.chip}</button>`).join("")}
        </nav>
      </header>
      <div class="cards-stage">
        <div class="cards-track" id="cardsTrack">
          ${cards.map((c, i) => `<article class="card" data-group="${c.group}" aria-label="Card ${i + 1} of ${cards.length}">${c.html}</article>`).join("")}
        </div>
      </div>
      <div class="cards-edges">
        <button class="cards-edge prev" data-step="-1" aria-label="Previous card">${ICON.back}</button>
        <button class="cards-edge next" data-step="1" aria-label="Next card">${ICON.back}</button>
      </div>
    </div>`;
}

/* Arrows beside the column only where the margin really has room for them, measured against `.main`,
   which clips; otherwise a pair at the foot of the card. */
function placeEdges() {
  const cards = $(".cards"), main = $("#main");
  if (!cards || !main) return;
  const inner = cards.getBoundingClientRect(), outer = main.getBoundingClientRect();
  cards.classList.toggle("edges-beside", inner.left - outer.left >= 100 && outer.right - inner.right >= 100);
}
window.addEventListener("resize", placeEdges);

function wireCards() {
  const track = $("#cardsTrack");
  if (!track) return;
  placeEdges();
  track.scrollLeft = state.card * track.clientWidth;
  let frame = 0;
  track.addEventListener("scroll", () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => syncCard(track));
  });
  syncCard(track);
}

function syncCard(track) {
  const at = Math.round(track.scrollLeft / Math.max(track.clientWidth, 1));
  const card = track.children[at];
  if (!card) return;
  state.card = at;
  const nav = $(".cards-nav");
  nav.querySelectorAll(".cards-chip").forEach((chip) => {
    const on = chip.dataset.group === card.dataset.group;
    chip.classList.toggle("on", on);
    if (on) nav.scrollTo({ left: chip.offsetLeft - (nav.clientWidth - chip.offsetWidth) / 2, behavior: "smooth" });
  });
  $(".cards-edge.prev").disabled = at === 0;
  $(".cards-edge.next").disabled = at === track.children.length - 1;
}

/* A story is the same deck: a snapping track that follows the finger, with the counter and the arrows
   kept in step with it. Everything is redrawn on a reveal, so where the reader was is put back. */
function wireStories() {
  const track = $("#storyTrack");
  if (!track) return;
  placeEdges();
  track.scrollLeft = state.storyAt * track.clientWidth;
  let frame = 0;
  track.addEventListener("scroll", () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => syncStory(track));
  });
  syncStory(track);
}

function syncStory(track) {
  const at = Math.round(track.scrollLeft / Math.max(track.clientWidth, 1));
  const moved = at !== state.storyAt;
  state.storyAt = at;
  /* A swipe while it reads moves the voice to that part; the deck following the voice is not a
     swipe. Reaching the second part by hand is a read, as reaching it by ear is. */
  if (moved && reader.storyId === state.storyOpen) {
    if (reader.following !== null) { if (at === reader.following) reader.following = null; }
    else if (reader.playing && at < partsOf(state.storyOpen).length) storyPlay(state.storyOpen, at);
  }
  if (at >= 1 && at < partsOf(state.storyOpen).length) noteStoryPart(state.storyOpen, at);
  $(".story-bar-count").textContent = `${at + 1} / ${track.children.length}`;
  $(".cards-edge.prev").disabled = at === 0;
  $(".cards-edge.next").disabled = at === track.children.length - 1;
}

function goStory(at) {
  const track = $("#storyTrack");
  if (!track) return;
  const to = Math.max(0, Math.min(at, track.children.length - 1));
  track.scrollTo({ left: to * track.clientWidth, behavior: "smooth" });
}

/* The words of a story on one line: as many whole words as fit, then `\u00b7 \u2026` — `FitWords` in the
   application. Each word, the separator and the ellipsis are measured once in a hidden copy that
   inherits the line's font, and the line is set again whenever the window changes size. */
function fitStoryWords() {
  document.querySelectorAll(".story-words[data-words]").forEach((line) => {
    const words = line.dataset.words.split("|");
    const text = line.querySelector(".fit-text");
    let ruler = line.querySelector(".fit-ruler");
    if (!ruler) {
      ruler = document.createElement("span");
      ruler.className = "fit-ruler";
      ruler.setAttribute("aria-hidden", "true");
      ruler.innerHTML = [...words, " \u00b7 ", "\u2026"].map((piece) => `<span>${esc(piece)}</span>`).join("");
      line.appendChild(ruler);
    }
    const widths = [...ruler.children].map((one) => one.getBoundingClientRect().width);
    const [separator, ellipsis] = widths.slice(words.length);
    const across = (n) => widths.slice(0, n).reduce((sum, w) => sum + w, 0) + Math.max(n - 1, 0) * separator;
    let shown = words.length;
    if (across(shown) > line.clientWidth) {
      shown = 1;
      for (let n = words.length - 1; n >= 1; n -= 1) {
        if (across(n) + separator + ellipsis <= line.clientWidth) { shown = n; break; }
      }
    }
    text.textContent = words.slice(0, shown).join(" \u00b7 ") + (shown < words.length ? " \u00b7 \u2026" : "");
  });
}
window.addEventListener("resize", fitStoryWords);

function goCard(at) {
  const track = $("#cardsTrack");
  if (!track) return;
  const to = Math.max(0, Math.min(at, track.children.length - 1));
  track.scrollTo({ left: to * track.clientWidth, behavior: "smooth" });
}

/* Cards is the default where a word is glanced at — a phone, a tablet, anything without hover — and
   Page where there is a mouse. Settings will own this; here it follows the preview frame. */
function currentView() {
  if (state.view) return state.view;
  const touch = document.body.classList.contains("phone") || document.body.classList.contains("tablet")
    || window.matchMedia("(hover: none)").matches;
  return touch ? "cards" : "page";
}

/* ── YAML projection ─────────────────────────────────────────────────── */

function yamlFor(x) {
  const q = (v) => {
    if (v === null || v === undefined) return "null";
    const s = String(v);
    return /^[\w .,;:’'ºª/()-]+$/u.test(s) && !/^(true|false|null|yes|no)$/i.test(s) && !/^[\d.]+$/.test(s) && !s.includes(": ")
      ? s : JSON.stringify(s);
  };
  const L = [];
  L.push(`# ${x.headword} — ${langOf(x.language).name}`);
  L.push(`id: ${x.id}`);
  L.push(`language: ${x.language}`);
  L.push(`headword: ${q(x.headword)}`);
  L.push(`lemma: ${q(x.lemma)}`);
  if (x.reading) L.push(`reading: ${q(x.reading)}`);
  L.push(`pos: ${x.pos}`);
  if (x.gender) L.push(`gender: ${x.gender}`);
  L.push(`register: ${x.register || "null"}`);
  if (x.dialect) L.push(`dialect: ${x.dialect}`);
  L.push(`emoji: ${q(x.emoji)}`);
  L.push(`status: ${x.status}`);
  L.push(`topics: [${x.topics.join(", ")}]`);
  L.push(`shortGloss: ${x.shortGloss ? q(x.shortGloss) : "null            # null = derived from sense 1"}`);
  if (x.notes.length) {
    L.push("notes:");
    x.notes.forEach((n) => L.push(`  - ${q(strip(n))}`));
  } else L.push("notes: []");
  L.push("senses:");
  x.senses.forEach((s, i) => {
    L.push(`  - order: ${i}`);
    L.push(`    definition: ${q(s.definition)}`);
    L.push(`    definitionLang: ${s.definitionLang}`);
    if (s.domain) L.push(`    domain: ${s.domain}`);
    if (s.emoji) L.push(`    emoji: ${q(s.emoji)}`);
    L.push("    glosses:");
    s.glosses.forEach((g) => L.push(`      - { lang: ${g.lang}, terms: [${g.terms.map(q).join(", ")}] }`));
    L.push("    examples:");
    s.examples.forEach((e) => {
      L.push(`      - text: ${q(strip(e.text))}`);
      if (e.translation) L.push(`        translation: ${q(strip(e.translation))}`);
      L.push(`        origin: ${e.origin}`);
      if (e.modelId) L.push(`        modelId: ${e.modelId}`);
    });
  });
  if (x.attestations.length) {
    L.push("attestations:");
    x.attestations.forEach((a) => {
      L.push(`  - text: ${q(a.text)}          # verbatim, never rewritten`);
      if (a.translation) L.push(`    translation: ${q(a.translation)}`);
      L.push(`    sourceKind: ${a.sourceKind}`);
      if (a.sourceTitle) L.push(`    sourceTitle: ${q(a.sourceTitle)}`);
      if (a.sourceUrl) L.push(`    sourceUrl: ${a.sourceUrl}`);
      L.push(`    capturedAt: ${q(a.capturedAt)}`);
    });
  }
  return L.join("\n");
}

const YAML_TEMPLATE = `# New entry — fill in what you know, leave the rest.
language: es
headword: ""
lemma: ""
pos: noun            # noun verb adj adv pron det num prep conj particle phrase idiom expression
gender: null         # masculine feminine — Spanish nouns only
register: neutral    # neutral formal colloquial slang vulgar
emoji: ""
status: inbox
topics: []           # e.g. [food, travel]
shortGloss: null     # null = derived from the first gloss below
notes: []
senses:
  - order: 0
    definition: ""             # in the target language
    definitionLang: es
    glosses:
      - { lang: en, terms: [""] }
    examples:
      - text: ""
        translation: ""
        origin: manual
attestations: []     # the sentence you actually met it in, verbatim
`;

function highlight(yaml) {
  return esc(yaml)
    .replace(/(#.*)$/gm, '<span class="y-com">$1</span>')
    .replace(/^(\s*)(-?\s*)([A-Za-z_][\w]*)(:)/gm, '$1<span class="y-dash">$2</span><span class="y-key">$3</span>$4')
    .replace(/(:\s)(&quot;[^&]*?&quot;)/g, '$1<span class="y-str">$2</span>')
    .replace(/(:\s)(-?\d+(?:\.\d+)?)$/gm, '$1<span class="y-num">$2</span>');
}


function renderYaml(x) {
  const yaml = yamlFor(x);
  return `
    <div class="code-wrap">
      <div class="code-head">
        <span class="label">${esc(x.headword)}.yaml</span>
        <span class="spacer"></span>
        <span class="label">read-only — press Edit to change</span>
      </div>
      ${editorSurface("view", yaml)}
    </div>`;
}

/* Set in Settings in the application; here they are prototype switches so both looks can be seen.
   Wrapping is the default: these documents are mostly prose, and a definition running off the right
   edge could previously be neither read nor scrolled to. */
let editorWrap = true;
let editorNumbers = false;

/* The application edits with CodeMirror, which needs a bundler this prototype deliberately does not
   have. So this is a *picture* of that editor — the same palette, the same mono measure, the same
   gutter — and not an editable one. Typing is the one thing you cannot try here; everything the
   prototype exists to show, you can. */
function editorSurface(id, text) {
  const lines = text.split("\n");
  return `
    <div class="code-scroll${editorWrap ? " wrap" : ""}${editorNumbers ? " numbered" : ""}" id="${id}Surface">
      <div class="cm-mock">
        ${editorNumbers ? `<div class="cm-mock-gutter">${lines.map((_, i) => `<span>${i + 1}</span>`).join("")}</div>` : ""}
        <div class="cm-mock-content">${lines.map((line) => `<div class="cm-mock-line">${highlight(line) || "&nbsp;"}</div>`).join("")}</div>
      </div>
    </div>`;
}

/* keeps the gutter, the highlight layer and the textarea in lockstep */
/* Nothing to keep in step: the surface is a picture, so it reports its own text and no more. */
function wireSurface(id) {
  const surface = document.getElementById(`${id}Surface`);
  return { get value() { return [...surface.querySelectorAll(".cm-mock-line")].map((n) => n.textContent).join("\n"); } };
}

function renderEdit(x) {
  const yaml = yamlFor(x);
  return `
    <section class="composer" aria-label="Edit ${esc(x.headword)}">
      <div class="composer-head">
        <h2>${esc(x.headword)}</h2>
        <span class="label">${esc(x.headword)}.yaml</span>
        <span class="spacer"></span>
        <button class="icon-btn" id="closeEdit" aria-label="Close">${ICON.close}</button>
      </div>
      <div class="composer-body fill">
        <div class="code-wrap">${editorSurface("edit", yaml)}</div>
      </div>
      <div class="composer-actions">
        <div id="validation"></div>
        <div class="composer-buttons">
          <span class="spacer"></span>
          <button class="tb-btn" id="cancelEdit">Cancel</button>
          <button class="tb-btn primary" id="saveEdit">Save</button>
        </div>
      </div>
    </section>`;
}

/* ── validation stub ─────────────────────────────────────────────────── */

function validate(text) {
  const problems = [];
  const lines = text.split("\n");
  const has = (k) => new RegExp(`^${k}:`, "m").test(text);
  ["language", "headword", "pos", "senses"].forEach((k) => { if (!has(k)) problems.push({ line: null, msg: `required key <code>${k}</code> is missing` }); });
  const hw = text.match(/^headword:\s*(.*)$/m);
  if (hw && /^(""|''|null)?\s*(#.*)?$/.test(hw[1].trim())) problems.push({ line: lines.findIndex((l) => l.startsWith("headword:")) + 1, msg: "<code>headword</code> is empty" });
  const pos = text.match(/^pos:\s*([\w-]+)/m);
  if (pos && !["noun", "verb", "adj", "adv", "pron", "det", "num", "prep", "conj", "particle", "phrase", "idiom", "expression"].includes(pos[1]))
    problems.push({ line: lines.findIndex((l) => l.startsWith("pos:")) + 1, msg: `<code>${esc(pos[1])}</code> is not a valid part of speech` });
  lines.forEach((l, i) => { if (/\t/.test(l)) problems.push({ line: i + 1, msg: "tab character — YAML needs spaces" }); });
  const def = text.match(/definition:\s*(.*)$/m);
  if (def && /^(""|''|)\s*(#.*)?$/.test(def[1].trim())) problems.push({ line: lines.findIndex((l) => /definition:/.test(l)) + 1, msg: "the first sense has an empty <code>definition</code>" });
  return problems;
}

function showValidation(target, problems) {
  const box = $(target);
  if (!box) return;
  box.innerHTML = problems.length
    ? `<div class="validation bad"><b>${problems.length} problem${problems.length === 1 ? "" : "s"} — nothing was saved</b>
        <ul>${problems.map((p) => `<li>${p.line ? `line ${p.line}: ` : ""}${p.msg}</li>`).join("")}</ul></div>`
    : '<div class="validation ok"><b>Valid.</b> The entry matches the Acervo schema.</div>';
  return problems.length === 0;
}

/* ── add sheet ───────────────────────────────────────────────────────── */

let addTab = "capture";
/* What the last Process produced. Null until something has been proposed — the Article tab has
   nothing to render before that, and says so rather than showing an empty entry. */
let addDraft = null;

/* The server reports on health what it builds entries with, and whether it can. In the application
   that is a fetch; here it is `?capture=off`, so the refusal can be seen. Off is not a mode anyone
   chooses — it is a provider whose key is missing — and the point of drawing it is that the button
   is dead *with a reason* rather than live and failing when it is finally pressed. */
let captureBlocked = null;
/* The vocabularies a capture could go in, while it asks which. A capture goes into the vocabulary in
   view when the word is in its language, and into the only one of the word's language otherwise; it
   asks only when there are several of that language and the one in view is not among them.
   `?add=capture&which=1` shows the question. */
let captureWhich = null;

/* Photo capture (docs/features/photo-capture.md), drawn on the one photo the prototype has. Never
   where Add opens: the camera turns on only when asked, and here nothing turns on at all — "Take a
   photo" and "Choose an image" both land on the fixture, already read. `?add=photo&photo=read`
   opens there. */
let photoStage = "idle";
let photoKeep = true;
let photoSource = "book";
/* The camera case: a square photo, exactly as the square viewfinder framed it. */
const PHOTO = {
  src: "img/met-photo-square.jpg",
  sentence: "Esta gigantesca operación, llevada a cabo en el mayor secreto, había sido ordenada por el rey de Francia Felipe IV el Hermoso y dirigida por su consejero Guillermo de Nogaret.",
  headword: "llevar a cabo",
  gloss: "to carry out",
  /* Where "llevada a cabo" and its sentence are on the page, in the photo's own 0–1 coordinates —
     what the server's reading gives the interface to hit-test and draw. */
  words: [[[0.205, 0.267], [0.412, 0.267], [0.412, 0.311], [0.205, 0.311]]],
  bands: [
    [[0.664, 0.217], [0.94, 0.217], [0.94, 0.262], [0.664, 0.262]],
    [[0.069, 0.267], [0.94, 0.267], [0.94, 0.311], [0.069, 0.311]],
    [[0.069, 0.317], [0.94, 0.317], [0.94, 0.362], [0.069, 0.362]],
    [[0.069, 0.366], [0.475, 0.366], [0.475, 0.41], [0.069, 0.41]]
  ],
  uncertain: []
};
/* The chosen-image case: taller than the square, so it fills the width and scrolls inside it. The
   blurred word at its foot is marked as uncertain rather than hidden. */
const SCREEN = {
  ...PHOTO,
  src: "img/met-photo.jpg",
  words: [[[0.205, 0.388], [0.412, 0.388], [0.412, 0.421], [0.205, 0.421]]],
  bands: [
    [[0.664, 0.35], [0.94, 0.35], [0.94, 0.384], [0.664, 0.384]],
    [[0.069, 0.388], [0.94, 0.388], [0.94, 0.421], [0.069, 0.421]],
    [[0.069, 0.425], [0.94, 0.425], [0.94, 0.459], [0.069, 0.459]],
    [[0.069, 0.462], [0.475, 0.462], [0.475, 0.495], [0.069, 0.495]]
  ],
  uncertain: [[[0.62, 0.955], [0.8, 0.955], [0.8, 0.985], [0.62, 0.985]]]
};
const points = (polygon) => polygon.map(([x, y]) => `${x},${y}`).join(" ");

function photoOverlay(regions) {
  return `<svg viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">
    ${(regions.uncertain || []).map((p) => `<polygon class="photo-uncertain" points="${points(p)}"/>`).join("")}
    ${regions.bands.map((p) => `<polygon class="photo-sentence" points="${points(p)}"/>`).join("")}
    ${regions.words.map((p) => `<polygon class="photo-word" points="${points(p)}"/>`).join("")}
  </svg>`;
}

function renderPhotoTab() {
  if (photoStage === "idle") return `
      <div class="composer-body">
        <div class="photo-start">
          <div class="photo-start-buttons">
            <button class="tb-btn primary" id="photoTake">Take a photo</button>
            <button class="tb-btn" id="photoChoose">Choose an image</button>
          </div>
          <p class="hint">Or paste or drop a screenshot here. The whole picture is read, and every word on it can be tapped. The camera only turns on when you ask it to.</p>
        </div>
      </div>
      <div class="composer-actions"><div class="composer-buttons"><span class="spacer"></span>
        <button class="tb-btn primary" disabled>Add</button></div></div>`;
  const shown = photoStage === "screenshot" ? SCREEN : PHOTO;
  const chips = [["book", "Book"], ["sign", "Sign"], ["web", "Screen"], ["unknown", "Other"]]
    .map(([kind, label]) => `<button class="cards-chip${photoSource === kind ? " on" : ""}" data-photo-source="${kind}" aria-pressed="${photoSource === kind}">${label}</button>`).join("");
  return `
      <div class="composer-body">
        <div class="photo-window" id="photoWindow"><div class="photo-square" id="photoSquare"><div class="photo-frame">
          <img src="${shown.src}" alt="The photo being read" draggable="false">
          ${photoOverlay({ words: shown.words, bands: shown.bands, uncertain: shown.uncertain })}
        </div></div></div>
        ${photoStage === "screenshot" ? `<p class="hint photo-scroll-hint" id="photoHint">Swipe up or down to see the rest. The square on screen is what is kept.</p>` : ""}
        <div class="photo-sheet">
          <div class="photo-meaning" aria-live="polite"><strong lang="es">${PHOTO.headword}</strong><span> — ${PHOTO.gloss}</span></div>
          <label class="label" for="photoSentence">The sentence, as it will be kept</label>
          <textarea id="photoSentence" class="capture-area photo-sentence-text" lang="es" rows="3">${PHOTO.sentence}</textarea>
          <div class="photo-options">
            <div class="photo-sources" role="group" aria-label="Where you met it">${chips}</div>
            <label class="config-switch">
              <input type="checkbox" id="photoKeep" ${photoKeep ? "checked" : ""}>
              <span><strong>Keep the photo</strong><span>With the sentence, so you can see where on the page you met the word.</span></span>
            </label>
          </div>
        </div>
      </div>
      <div class="composer-actions"><div class="composer-buttons">
        <button class="tb-btn" id="photoAnother">Another photo</button>
        <span class="spacer"></span>
        <button class="tb-btn primary" id="photoAdd">Add</button>
      </div></div>`;
}

function renderSheet() {
  const host = $("#composer");
  host.innerHTML = `
    <section class="composer" aria-label="Add a word">
      <div class="composer-head">
        <h2>Add<span class="head-rest"> a word</span></h2>
        <span class="spacer"></span>
        <div class="seg">
          <button data-tab="capture" class="${addTab === "capture" ? "on" : ""}">Text</button>
          <button data-tab="photo" class="${addTab === "photo" ? "on" : ""}">Photo</button>
          <button data-tab="article" class="${addTab === "article" ? "on" : ""}">Article</button>
          <button data-tab="yaml" class="${addTab === "yaml" ? "on" : ""}">YAML</button>
        </div>
        <button class="icon-btn" id="closeSheet" aria-label="Close">${ICON.close}</button>
      </div>
        ${addTab === "capture" ? `
      <div class="composer-body">
          <label class="label" for="captureText">Paste a word, or the sentence you met it in</label>
          <textarea class="capture-area" id="captureText" style="margin-top:8px" placeholder="Se pican las verduras en dados de un centímetro y se reservan."></textarea>

          <label class="label" for="captureWord" style="margin-top:14px">Which word? <span class="opt">optional</span></label>
          <input class="capture-word" id="captureWord" placeholder="picar">

          <p class="hint">Share the whole sentence — the word is picked out for you unless you name it above, and the sentence is kept as the place you met it. The entry is built for review and lands in <b>Inbox</b>. Nothing is generated in this prototype.</p>

          <details class="fold capture-fold">
            <summary><span class="caret">${ICON.caret}</span><span class="label">Where it came from, and what to ask for</span></summary>
            <div class="fold-body capture-details">
              <label class="label" for="captureUrl">Source link</label>
              <input id="captureUrl" placeholder="https://example.com/receta">
              <label class="label" for="captureTitle">Where it came from</label>
              <input id="captureTitle" placeholder="Receta — pisto manchego">
              <label class="label" for="captureNote">Anything to ask the generator</label>
              <input id="captureNote" placeholder="contrast it with picante">
            </div>
          </details>
      </div>
      <div class="composer-actions">
        ${captureBlocked ? `<div class="validation bad" role="alert">
          <b>This server cannot build entries right now.</b>
          <span>It is set to ${captureBlocked.provider} with the model ${captureBlocked.model},
            and ${captureBlocked.reason}. You can still write the entry yourself.</span>
        </div>` : ""}
        ${captureWhich ? `<div class="which-vocab" role="group" aria-labelledby="whichTitle">
          <p id="whichTitle">This looks like ${esc(langOf(captureWhich[0].code).name)}. Which of your ${esc(langOf(captureWhich[0].code).name)} vocabularies does it go in?</p>
          <div class="which-list">${captureWhich.map((v) => `<button class="tb-btn" data-which="${v.id}">
            <span aria-hidden="true">${v.flag}</span><span>${esc(shownName(v))}</span></button>`).join("")}</div>
        </div>` : ""}
        <div class="composer-buttons">
          <span class="spacer"></span>
          <button class="tb-btn" id="switchYaml">Write YAML instead</button>
          <button class="tb-btn primary" id="processBtn" ${captureBlocked ? "disabled" : ""}>Process</button>
        </div>
      </div>`
        : addTab === "photo" ? renderPhotoTab()
        : addTab === "article" ? `
      <div class="composer-body">
        ${addDraft
          ? `<div class="article-preview">${renderArticle(addDraft, { meta: false })}</div>`
          : `<p class="empty">Nothing to preview yet — process a capture, or write the document yourself.</p>`}
      </div>
      <div class="composer-actions">
        <div class="composer-buttons">
          <span class="spacer"></span>
          <button class="tb-btn" id="closeSheet2">Cancel</button>
          <button class="tb-btn" id="switchYaml">Edit YAML</button>
          <button class="tb-btn primary" id="saveDraft" ${addDraft && !state.review ? "" : "disabled"}>Save</button>
        </div>
      </div>`
        : `
      <div class="composer-body fill">
        <div class="code-wrap">
          <div class="code-head"><span class="label">new-entry.yaml</span></div>
          ${editorSurface("new", YAML_TEMPLATE)}
        </div>
      </div>
      <div class="composer-actions">
        <div id="newValidation"></div>
        <div class="composer-buttons">
          <span class="spacer"></span>
          <button class="tb-btn" id="closeSheet2">Cancel</button>
          <button class="tb-btn primary" id="saveNew">Validate &amp; save</button>
        </div>
      </div>`}
    </section>`;
  wireSheet();
}

/* The photo an attestation kept, opened whole with the word and its sentence drawn again —
   `AttestationPhoto.tsx` `PhotoViewer`. */
function openPhotoViewer(src) {
  document.body.insertAdjacentHTML("beforeend", `<div class="modal-backdrop" id="photoViewerBackdrop">
    <section class="settings photo-viewer" role="dialog" aria-modal="true" aria-labelledby="photo-viewer-title">
      <header><h2 id="photo-viewer-title">Where you met it</h2>
        <button class="close" id="photoViewerClose" aria-label="Close">×</button></header>
      <div class="settings-body"><div class="photo-window"><div class="photo-square"><div class="photo-frame">
        <img src="${esc(src)}" alt="The photo this word was captured from">
        ${src === PHOTO.src ? photoOverlay({ words: PHOTO.words, bands: PHOTO.bands }) : ""}
      </div></div></div></div>
    </section></div>`);
}

function openSheet(tab) { addTab = tab || "capture"; addDraft = null; captureWhich = null; state.loops = false; state.map = false; state.add = true; render(); }
function closeSheet()   { state.add = false; $("#composer").innerHTML = ""; render(); }

/* ── toast ───────────────────────────────────────────────────────────── */

let toastTimer;
/* One optional action, as the application's toast has: Undo is the only thing that uses it. */
function toast(msg, action) {
  const t = $("#toast");
  t.textContent = msg; t.classList.add("show");
  if (action) {
    const b = el(`<button class="toast-action">${esc(action.label)}</button>`);
    b.onclick = () => { t.classList.remove("show"); action.run(); };
    t.appendChild(b);
  }
  clearTimeout(toastTimer);
  /* As long as the sentence takes to read, as the application's does: a refusal is a whole sentence. */
  const reading = Math.min(12000, Math.max(2200, 1000 + 75 * msg.length));
  toastTimer = setTimeout(() => t.classList.remove("show"), action ? Math.max(7000, reading) : reading);
}

/* ── loops ────────────────────────────────────────────────────────────────
   A loop is a rendered track over a handful of your words. The surface is an ordinary music
   player — a seekable line with a tick per word, elapsed and total, the three transport buttons,
   and two switches: play it again, and go on to the next one. The words stand where the artwork or
   the lyrics would.

   Where the lyrics would be is every line the loop says, as cards: one per group of lines, as the
   generator grouped them — a word and its translation, an example and what it means, a remark.

   THE ONE RULE THAT IS NOT A MUSIC PLAYER'S: within a card, nothing after its first line is drawn
   before it has been said — a translation, a quiz's answer, an example's meaning. A short bar stands
   where the line will be. The reveal is a pure function of the clock, so dragging backwards
   withholds it again — there is no latch to fall out of step with where the track actually is.

   The controls are a footer of a column that owns its height, never a sticky element inside a
   scroller: the words scroll and the player cannot move, so pause is always where you left it.

   There is no audio here and there will not be: the prototype has no bundler and no files. A fake
   clock stands in for the element, advanced by `requestAnimationFrame`, and everything is driven
   from it exactly as it is driven from `timeupdate` in the application. Which is the point of
   drawing this at all — how the reveal *feels* is not a question a still picture can answer.

   The application's counterparts are `LoopView.tsx`, `LoopPlayer.tsx`, `MadeBar.tsx` and
   `LoopDialog.tsx`, and `loopCards` / `loopMomentAt` in `selectors.ts` are the derivation this
   repeats. */

const player = { loopId: null, at: 0, playing: false, speed: 1, frame: null, last: 0, scrubbing: false,
                 repeat: false, autoplay: false };
/* Which of the two players the bar, the rail, the chip and the lock screen speak for: the one
   started last. They stop each other, so there is never more than one sounding. */
let listening = null;   // "loop" | "story" | null

function loopsIn(vocab) { return LOOPS.filter((l) => l.vocabularyId === vocab).sort((a, b) => a.position - b.position); }
function loopItemsOf(id) { return LOOP_ITEMS.filter((r) => r.loopId === id).sort((a, b) => a.position - b.position); }
function loopCuesOf(id) { return LOOP_CUES.filter((r) => r.loopId === id).sort((a, b) => a.position - b.position); }

/* A format in words, the generator's where it gave them — `selectors.ts` `formatLabel`. */
function formatLabel(id) {
  const named = LOOP_SCHEMA.formats.find((format) => format.id === id);
  if (named) return named.label;
  const words = id.replace(/-/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}
const loopIsReady = (loop) => Boolean(loop.audioRef);
const loopOf = (id) => LOOPS.find((l) => l.id === id) || null;

/* A name derived from the words it teaches, because there is no title column: as many as fit, then
   a count of what is left, so two loops over the same words in a different order still read apart. */
function loopTitle(loop, limit = 3) {
  const rows = loopItemsOf(loop.id);
  if (!rows.length) return "Empty loop";
  const named = rows.slice(0, limit).map((r) => r.sourceText);
  const rest = rows.length - named.length;
  return rest > 0 ? `${named.join(", ")} +${rest}` : named.join(", ");
}

const clock = (s) => {
  const whole = Math.max(0, Math.floor(s || 0));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
};

/* A loop's lines as the cards the player draws: one per group, and a line said several times — a
   drill's word — is one row of it. `loopCards` in `selectors.ts`. */
function loopCards(cues) {
  const cards = [];
  cues.forEach((cue) => {
    let card = cards[cards.length - 1];
    if (!card || card.group !== cue.group) {
      card = { group: cue.group, section: cue.section, kind: cue.kind, loopItemId: cue.loopItemId, start: cue.startSeconds, lines: [] };
      cards.push(card);
    }
    const same = card.lines.find((one) => one.text === cue.text && one.language === cue.language);
    if (same) same.starts.push(cue.startSeconds);
    else card.lines.push({ text: cue.text, language: cue.language, role: cue.role, heard: cue.startSeconds, starts: [cue.startSeconds] });
  });
  return cards;
}

/* What the player marks at one instant. The gap after a card belongs to it until the next begins,
   so a card does not go dark while its bed plays on; and `sounding` is the line most recently said
   rather than the one making sound this millisecond, because a word is half a second long every
   few and a mark that blinked for half a second would be unreadable. */
function loopMomentAt(cards, at) {
  let card = -1;
  cards.forEach((one, index) => { if (at >= one.start) card = index; });
  if (card < 0) return { card, sounding: -1 };
  let sounding = -1;
  let latest = -Infinity;
  cards[card].lines.forEach((line, index) => {
    line.starts.forEach((start) => { if (start <= at && start >= latest) { latest = start; sounding = index; } });
  });
  return { card, sounding };
}

/* The word a loop is on, for the bar: the card's, else the last word whose block has begun. */
function loopWordAt(rows, cards, at) {
  const card = cards[loopMomentAt(cards, at).card];
  const own = card && card.loopItemId ? rows.find((row) => row.id === card.loopItemId) : null;
  if (own) return own;
  let latest = null;
  rows.forEach((row) => { if (at >= row.startSeconds) latest = row; });
  return latest;
}

/* ── the fake transport ── */
function loopLoad(id, { play = false, at = 0 } = {}) {
  player.loopId = id;
  player.at = at;
  listening = "loop";
  /* A play is a start from the top, never a resume: what Least played counts. */
  if (play && at === 0) PLAY_COUNTS[id] = playsOf(id) + 1;
  if (play) loopPlay(); else loopPause();
}

function loopPlay() {
  const loop = loopOf(player.loopId);
  if (!loop || !loopIsReady(loop)) return;
  if (reader.playing) storyPause();
  listening = "loop";
  player.playing = true;
  player.last = performance.now();
  if (!player.frame) player.frame = requestAnimationFrame(loopFrame);
  paintLoops();
}

function loopPause() {
  player.playing = false;
  if (player.frame) { cancelAnimationFrame(player.frame); player.frame = null; }
  paintLoops();
}

function loopFrame(now) {
  const loop = loopOf(player.loopId);
  const total = loop ? loop.durationSeconds : 0;
  if (!player.scrubbing) player.at = Math.min(total, player.at + ((now - player.last) / 1000) * player.speed);
  player.last = now;
  paintLoops();
  if (player.at >= total) { loopEnded(); return; }
  player.frame = requestAnimationFrame(loopFrame);
}

/* What happens at the end, in this order: play it again, else play the next one, else stop. Both
   switches are off by default — a loop that ends is a loop that ends. */
function loopEnded() {
  if (player.repeat) { PLAY_COUNTS[player.loopId] = playsOf(player.loopId) + 1; player.at = 0; player.last = performance.now(); player.frame = requestAnimationFrame(loopFrame); return; }
  if (player.autoplay) {
    const next = loopNeighbour(1);
    if (next) { loopLoad(next.id, { play: true }); render(); return; }
  }
  loopPause();
}

/* The queue is the list the loop was started from, in the order it is shown — starred first, the
   chosen order, the search — and never an archived one. */
function loopNeighbour(by) {
  const queue = madeList("loop").rows.filter(loopIsReady);
  const at = queue.findIndex((loop) => loop.id === player.loopId);
  return at < 0 ? null : queue[at + by] || null;
}

function loopSeek(seconds) {
  const loop = loopOf(player.loopId);
  if (!loop) return;
  player.at = Math.max(0, Math.min(loop.durationSeconds, seconds));
  paintLoops();
}

/* Previous behaves the way every player's does: back to the top of this card unless you press it
   just after one started, which means you meant the one before. */
function loopStep(by) {
  const loop = loopOf(player.loopId);
  if (!loop) return;
  const cards = loopCards(loopCuesOf(loop.id));
  const index = loopMomentAt(cards, player.at).card;
  if (by < 0 && index >= 0 && player.at - cards[index].start > 3) { loopSeek(cards[index].start); return; }
  const want = index + by;
  if (want < 0) { loopSeek(0); return; }
  if (want >= cards.length) { loopSeek(loop.durationSeconds); return; }
  loopSeek(cards[want].start);
}

/* ── drawing ── */

function seekBar(loop, rows) {
  const ticks = rows.map((row) => `<span class="seek-tick" style="left:${(row.startSeconds / loop.durationSeconds) * 100}%"></span>`).join("");
  return `
    <div class="seek" id="seek" role="slider" aria-label="Where you are in the loop"
         aria-valuemin="0" aria-valuemax="${Math.round(loop.durationSeconds)}" tabindex="0">
      <span class="seek-track"></span>${ticks}
      <span class="seek-fill"></span><span class="seek-knob"></span>
    </div>
    <div class="seek-times"><span class="at">0:00</span><span>${clock(loop.durationSeconds)}</span></div>`;
}

/* A style in words, the generator's where it gave them — `selectors.ts` `styleLabel`. */
function styleLabel(styleId) {
  if (!styleId) return "No music yet";
  const named = LOOP_SCHEMA.families.find((family) => family.id === styleId);
  if (named) return named.label;
  const words = styleId.replace(/-/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}
const bedOfLoop = (loop) => BEDS.find((bed) => bed.styleId === loop.styleId && bed.seed === loop.seed);
const bedAbout = (bed) => {
  const source = loopOf(bed.sourceLoopId);
  const kept = new Date(bed.createdAt).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  return source ? `kept ${kept} · from “${loopTitle(source)}”` : `kept ${kept}`;
};

function playerBlock(loop) {
  const rows = loopItemsOf(loop.id);
  const kept = Boolean(bedOfLoop(loop));
  return `<div class="player">
    ${seekBar(loop, rows)}
    <div class="transport">
      <button class="switch${player.repeat ? " on" : ""}" data-switch="repeat"
              aria-pressed="${player.repeat}" aria-label="Play this loop again when it ends">${ICON.repeat}</button>
      <button data-step="-1" aria-label="Previous line">${ICON.prev}</button>
      <button class="big" id="playPause" aria-label="Play">${ICON.play}</button>
      <button data-step="1" aria-label="Next line">${ICON.next}</button>
      <button class="switch${player.autoplay ? " on" : ""}" data-switch="autoplay"
              aria-pressed="${player.autoplay}" aria-label="Go on to the next loop when this one ends">${ICON.continue}</button>
    </div>
    <div class="player-bed">
      ${state.remaking === loop.id ? '<span class="bed-status label">Making new music · 38% · Rendering the music bed</span>'
        : loop.fallbackFrom ? `<span class="bed-status label">${esc(fallbackNote(loop))}</span>` : ""}
      <span class="bed-line">
        <button class="bed-name label" id="bedName" aria-haspopup="dialog"
                ${state.remaking === loop.id ? "disabled" : ""}>${esc(styleLabel(loop.styleId))}${ICON.down}</button>
        <button class="bed-star${kept ? " on" : ""}" id="bedStar" aria-pressed="${kept}"
                aria-label="${kept ? "No longer keep this music" : "Keep this music"}" title="${kept ? "Kept — offered when you make a loop" : "Keep this music"}">${keepGlyph(kept)}</button>
        <span class="label bed-about"><span class="bed-dot">· </span><span>${esc(formatLabel(loop.format))}</span><span class="bed-dot"> · </span><span>${rows.length} words</span></span>
      </span>
    </div>
  </div>`;
}

/* The mark for kept music, outlined or filled. */
const keepGlyph = (kept) => (kept ? ICON.keepOn : ICON.keep);

/* What a format needs, said as what the owner would set up, and where — `LoopFormat.tsx`. */
const NEEDS = {
  writer: { what: "a writing model", where: "Settings › Providers" },
  multilingual_voice: { what: "a loop voice that can mix languages", where: "Settings › Loops" }
};

function fallbackNote(loop) {
  const asked = LOOP_SCHEMA.formats.find((format) => format.id === loop.fallbackFrom);
  const needs = (asked ? asked.requires : []).map((need) => NEEDS[need].what);
  return `${formatLabel(loop.format)} instead of ${formatLabel(loop.fallbackFrom)}${needs.length ? ` — it needs ${needs.join(" and ")}` : ""}`;
}

const SECTIONS = { quiz: "Quiz", review: "Review" };

/* One card per group of lines. The card being played *is* the big type — there is no second, larger
   copy of it above, so there is one thing to look at and one column to read down. */
function lyricBlock(loop) {
  const cards = loopCards(loopCuesOf(loop.id));
  return `<div class="lyric" id="lyric">${cards.map((card, index) => {
    const entering = SECTIONS[card.section] && (index === 0 || cards[index - 1].section !== card.section);
    return `${entering ? `<div class="lyric-divider label">${SECTIONS[card.section]}</div>` : ""}
    <button class="lyric-row" data-seek="${card.start}" data-card="${index}">${card.lines.map((line, number) => `
      <span class="lyric-line ${line.role === "native" ? "lyric-source" : "lyric-target"}${line.text.length > 28 ? " long" : ""}"
            data-heard="${number === 0 ? -1 : line.heard}" data-text="${esc(line.text)}">
        <span class="lyric-lang" aria-hidden="true">${esc(line.language.split("-")[0].toUpperCase())}</span>${number === 0
          ? `<span class="lyric-said">${esc(line.text)}</span>` : '<span class="lyric-held"></span>'}</span>`).join("")}
    </button>`;
  }).join("")}</div>`;
}

function loopSub(loop) {
  if (!loopIsReady(loop)) return '<span class="doing">Being made…</span>';
  return `${esc(formatLabel(loop.format))} · ${loopItemsOf(loop.id).length} words · ${clock(loop.durationSeconds)}`;
}

/* ── the made lists: loops and stories ──────────────────────────────────────
   One shape for both lists, as `SwipeRow` is one row for both. **Starred lead, archived fold**: every
   order draws the starred ones first, then the rest, then a folded rule over the archived ones,
   greyed — the set-aside fold of the word list, reused rather than invented. The order is one of
   four — Recent, Hardest, Rarest, Least played — remembered per surface on the device.

   Search, while one of these surfaces is open, searches **the words in its loops or stories**
   instead of closing the surface, and every row it keeps says which of its words matched, so a loop
   never turns up with no visible reason. The derivations are `selectors.ts` `madeRows` in the
   application; every count and every figure here is read from the fixtures, as the application
   reads them from the replica. */

/* Least played rather than most: the order is there for variety — what has had its turn least. */
const MADE_SORTS = [["recent", "Recent"], ["hard", "Hardest"], ["rare", "Rarest"], ["least", "Least played"]];
/* `rarity=offline` in the link stands in for a session that has not reached the server yet: how
   rare a word is is asked of it once a session, not replicated. */
const RARITY_OFF = new URLSearchParams(location.search).get("rarity") === "offline";
const archOpen = (() => {
  const read = (key) => { try { return localStorage.getItem(key) === "on"; } catch { return false; } };
  return { loop: read("acervo-loops-archive-open"), story: read("acervo-stories-archive-open") };
})();

const playsOf = (id) => PLAY_COUNTS[id] || 0;

/* Anki's difficulty and wordfreq's Zipf figure for one word: from the word itself where it has a
   review state, else from `WORD_FACTS`. Null is "nothing to sort by", which sorts last. */
function factOf(lexemeId) {
  const own = LEXEMES.find((x) => x.id === lexemeId);
  const extra = WORD_FACTS[lexemeId] || {};
  return {
    difficulty: own && own.study ? own.study.difficulty : (extra.difficulty ?? null),
    zipf: RARITY_OFF ? null : (extra.zipf ?? null)
  };
}
const meanOf = (values) => {
  const known = values.filter((v) => v !== null && v !== undefined);
  return known.length ? known.reduce((a, b) => a + b, 0) / known.length : null;
};

/* What a loop or a story was made from, in one shape: the word as it was said, what it means, and
   — for a story — the forms the text used, which are what a search finds. */
function madeWords(kind, id) {
  return kind === "loop"
    ? loopItemsOf(id).map((row) => ({ lexemeId: row.lexemeId, source: row.sourceText, target: row.targetText, forms: [] }))
    : wordsOf(id).map((word) => ({ lexemeId: word.lexemeId, source: word.sourceText,
        target: word.gloss || word.translationForms[0] || "", forms: [...word.forms, ...word.translationForms] }));
}

/* The word as you hold it — headword, lemma, reading and glosses — so a search for another form or
   another gloss of a word still finds the loop it is in. Not its definitions: this searches the
   *words* in loops, and a definition that happens to contain the letters is not a reason a loop
   matched. */
function haystackOf(lexemeId) {
  const x = LEXEMES.find((one) => one.id === lexemeId);
  if (!x) return "";
  return fold([x.headword, x.lemma, searchableReading(x), x.shortGloss || "",
    ...x.senses.flatMap((s) => s.glosses.flatMap((g) => g.terms))].join(" "));
}
function madeMatches(kind, id, q) {
  return madeWords(kind, id).filter((word) =>
    fold([word.source, word.target, ...word.forms].join(" ")).includes(q) || haystackOf(word.lexemeId).includes(q));
}

function madeList(kind) {
  const all = kind === "loop" ? loopsIn(state.vocab) : storiesIn(state.vocab);
  const q = fold(state.query.trim());
  const matches = new Map();
  const rows = !q ? all : all.filter((one) => {
    const hit = madeMatches(kind, one.id, q);
    if (hit.length) matches.set(one.id, hit);
    return hit.length > 0;
  });
  const mean = (one, field) => meanOf(madeWords(kind, one.id).map((word) => factOf(word.lexemeId)[field]));
  const recent = (a, b) => b.createdAt.localeCompare(a.createdAt);
  const by = (score, highFirst) => (a, b) => {
    const x = score(a), y = score(b);
    if (x === null && y === null) return recent(a, b);
    if (x === null) return 1;
    if (y === null) return -1;
    return (highFirst ? y - x : x - y) || recent(a, b);
  };
  const sort = state.madeSort[kind];
  const orders = {
    recent,
    hard: by((one) => mean(one, "difficulty"), true),
    rare: by((one) => mean(one, "zipf"), false),
    least: (a, b) => (playsOf(a.id) - playsOf(b.id)) || recent(a, b)
  };
  const sorted = rows.slice().sort(orders[sort]);
  /* Said under the orders when the one chosen has nothing to sort by, rather than leaving a list
     that looks unsorted. */
  const blind = (field) => !all.some((one) => mean(one, field) !== null);
  const note = sort === "hard" && blind("difficulty") ? "Hardest needs Anki’s review history, and none has come back yet."
    : sort === "rare" && RARITY_OFF ? "How rare a word is comes from the server, which can’t be reached right now."
    : "";
  const live = sorted.filter((one) => !one.archived);
  return { rows: [...live.filter((one) => one.starred), ...live.filter((one) => !one.starred)],
           archived: sorted.filter((one) => one.archived), matches, q, note };
}

/* The head of a made list, drawn as the word list's is: the title and a count on the left — or, while
   searching, how many the search kept — and the orders on the right. Make is not here: it is the top
   bar's Add while this surface is open, as the search box there is this surface's search. */
function madeHead(kind, list) {
  const found = list.rows.length + list.archived.length;
  const many = kind === "loop" ? (n) => (n === 1 ? "loop" : "loops") : (n) => (n === 1 ? "story" : "stories");
  const sub = list.q ? `${found} ${many(found)} with “${esc(state.query.trim())}”`
    : `${list.rows.length} in ${esc(shownName(vocabOf(state.vocab)))}${list.archived.length ? ` · ${list.archived.length} archived` : ""}`;
  return `<div class="list-head made-head">
      <div>
        <h1><span class="ic">${kind === "loop" ? ICON.note : "\u{1F4D6}"}</span>${kind === "loop" ? "Loops" : "Stories"}</h1>
        <p class="label sub">${sub}</p>
      </div>
      <div class="sortbar">${MADE_SORTS.map(([id, label]) =>
        `<button class="sort-btn${state.madeSort[kind] === id ? " on" : ""}" data-made-sort="${kind}:${id}">${label}</button>`).join("")}</div>
    </div>
    ${list.note ? `<p class="made-note">${esc(list.note)}</p>` : ""}`;
}

/* Which of a row's words the search matched: the word and what it means, the matched letters
   marked by a background and nothing else. A word found through its definition is named plainly. */
function matchLine(hits) {
  if (!hits || !hits.length) return "";
  const q = fold(state.query.trim());
  const mark = (text) => {
    const at = fold(text).indexOf(q);
    return at < 0 ? esc(text) : `${esc(text.slice(0, at))}<mark>${esc(text.slice(at, at + q.length))}</mark>${esc(text.slice(at + q.length))}`;
  };
  return `<span class="made-match">${hits.slice(0, 3).map((word) =>
    `<span class="made-hit"><span lang="${state.lang}">${mark(word.source)}</span> · ${mark(word.target)}</span>`).join("")}${
    hits.length > 3 ? `<span class="made-hit more">+${hits.length - 3}</span>` : ""}</span>`;
}

/* The archived ones: a folded rule at the foot, opened by hand or by any search. */
function archivedFold(kind, list, rowOf) {
  if (!list.archived.length) return "";
  const n = list.archived.length;
  return `<div class="aside-section made-archive">
    ${list.q ? `<div class="list-sep"><span class="label">Archived · ${n}</span></div>`
      : `<button type="button" class="list-sep fold" data-arch-fold="${kind}" aria-expanded="${archOpen[kind]}">
          <span class="caret">${ICON.caret}</span><span class="label">Archived · ${n}</span></button>`}
    ${list.q || archOpen[kind] ? list.archived.map((one) => rowOf(one, list.matches.get(one.id))).join("") : ""}
  </div>`;
}

/* A row's actions, in this order on both lists: Star, Archive, Delete. */
function madeActions(kind, one) {
  const noun = kind === "loop" ? "loop" : "story";
  return [
    { label: one.starred ? "Unstar" : "Star", menu: one.starred ? `Unstar this ${noun}` : `Star this ${noun}`, tone: "pick", attrs: `data-made-star="${kind}:${one.id}"` },
    { label: one.archived ? "Unarchive" : "Archive", menu: one.archived ? `Unarchive this ${noun}` : `Archive this ${noun}`, attrs: `data-made-archive="${kind}:${one.id}"` },
    { label: "Delete", menu: `Delete this ${noun}`, tone: "danger", attrs: `data-${noun}-delete="${one.id}"`, sep: true }
  ];
}
const starMark = (one) => one.starred ? `<span class="made-star" role="img" aria-label="Starred" title="Starred">${ICON.starOn}</span>` : "";

/* The kind of loop, as the make dialog draws it: the drill's arrows, the radio lesson's microphone,
   the story's open book. What it is drawn by is what was *made* — `format`, not `fallbackFrom`. */
function formatIcon(formatId) {
  const kind = loopKinds().find((one) => one.formats.some((format) => format.id === formatId));
  return kind ? kind.icon : ICON.note;
}

function loopSub(loop) {
  if (!loopIsReady(loop)) return '<span class="doing">Being made…</span>';
  const plays = playsOf(loop.id);
  return `${esc(formatLabel(loop.format))} · ${loopItemsOf(loop.id).length} words · ${clock(loop.durationSeconds)}${plays ? ` · <span class="nowrap">played ${plays}×</span>` : ""}`;
}

/* A loop is a `swipeRow`. Its badge is the kind of loop it is, until it is the one loaded: then it
   is the transport, as it always was. The row is never `disabled`: a loop that was never made is
   the one you most want rid of, and a disabled button answers no gesture at all. */
function loopRow(loop, hits) {
  const ready = loopIsReady(loop);
  const on = listening === "loop" && loop.id === player.loopId;
  const badge = !ready ? ICON.hourglass : on ? (player.playing ? ICON.pause : ICON.play) : formatIcon(loop.format);
  return swipeRow(`loop:${loop.id}`, `<button class="loop-row${on ? " on" : ""}${loop.archived ? " archived" : ""}" data-loop="${loop.id}" aria-disabled="${ready ? "false" : "true"}">
        <span class="loop-go${ready ? "" : " pending"}${ready && !on ? " kind" : ""}" title="${esc(formatLabel(loop.format))}">${badge}</span>
        <span class="loop-main">
          <span class="loop-title">${esc(loopTitle(loop))}${starMark(loop)}</span>
          <span class="loop-sub">${loopSub(loop)}</span>
          ${matchLine(hits)}
        </span>
      </button>`, madeActions("loop", loop));
}

/* ── stories ───────────────────────────────────────────────────────────────
   The same shape as loops: a list of made objects, each open, being made, or asked for and never
   made. The reader is a deck rather than a scroller — a part is a picture and a few sentences,
   which is about one screen, so a column of them is a page you scroll to see what a swipe shows
   whole. */
function storiesIn(vocab) {
  return STORIES.filter((one) => one.vocabularyId === vocab).sort((a, b) => a.position - b.position);
}
function storyOf(id) { return STORIES.find((one) => one.id === id) || null; }
function partsOf(id) {
  return STORY_PARTS.filter((one) => one.storyId === id).sort((a, b) => a.position - b.position);
}
function wordsOf(id) {
  return STORY_WORDS.filter((one) => one.storyId === id).sort((a, b) => a.position - b.position);
}
function storyTitle(story) {
  if (story.title) return story.title;
  const words = wordsOf(story.id);
  return words.length ? words.map((w) => w.sourceText).join(", ") : "Empty story";
}

/* Marks are **found rather than stored**: the writer reports the forms it wrote, and this locates
   them. A form it cannot find is simply not marked — degraded, never broken. */
function markWords(text, words, field = "forms") {
  const forms = [];
  words.forEach((word) => (word[field] || []).forEach((form) => { if (form.trim()) forms.push(form.trim()); }));
  if (!forms.length) return esc(text);
  forms.sort((a, b) => b.length - a.length);
  /* Each mark says which word it is, so a tap on it is answered from the words you hold. */
  const owner = new Map();
  words.forEach((word) => (word[field] || []).forEach((form) => owner.set(form.trim().toLowerCase(), word.lexemeId)));
  const pattern = new RegExp("(" + forms.map((f) => f.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "gi");
  return esc(text).replace(pattern, (form) => `<b class="story-mark" data-lexeme="${owner.get(form.toLowerCase()) || ""}">${form}</b>`);
}

function storyRow(story, hits) {
  const parts = partsOf(story.id);
  const written = parts.length > 0;
  const drawn = parts.filter((one) => one.imageRef).length;
  const words = wordsOf(story.id);
  const plural = (n, noun) => `${n} ${noun}${n === 1 ? "" : "s"}`;
  const names = words.map((w) => w.sourceText);
  const on = listening === "story" && reader.storyId === story.id;
  const plays = playsOf(story.id);
  const sub = written
    ? `<span class="story-words" data-words="${esc(names.join("|"))}" title="${esc(names.join(", "))}"><span class="fit-text">${esc(names.join(" · "))}</span></span>`
    : '<span class="warn">Never written</span>';
  const meta = written
    ? `<span class="story-meta"><span class="story-counts">${plural(parts.length, "part")} · ${plural(words.length, "word")}</span>${
      plays ? `<span class="story-plays">read ${plays}×</span>` : ""}${
      drawn < parts.length ? `<span class="warn">${drawn} of ${parts.length} drawn</span>` : ""}</span>`
    : "";
  /* The story's own emoji, until it is the one being read aloud: then the transport, as a loop's. */
  const badge = !written ? ICON.hourglass : on ? (reader.playing ? ICON.pause : ICON.play) : story.emoji;
  return swipeRow(`story:${story.id}`, `<button class="loop-row${on ? " on" : ""}${story.archived ? " archived" : ""}" data-story="${story.id}" aria-disabled="${!written}">
        <span class="loop-go${on ? "" : " story-go"}${written ? "" : " pending"}">${badge}</span>
        <span class="loop-main">
          <span class="loop-title">${esc(storyTitle(story))}${starMark(story)}</span>
          <span class="loop-sub">${sub}</span>
          ${matchLine(hits)}
        </span>
        ${meta}
      </button>`, madeActions("story", story), "story-shell");
}

/* ── reading a story aloud ─────────────────────────────────────────────────
   A story plays **part after part**: each part's passages in turn, then the next part, the deck
   following the voice when the screen is on; at the end, the next story in the list if "go on" is
   switched on, exactly as a loop goes on to the next loop. **Pause is pause, and leaving is not
   stop**: going back to the list, or to a word, leaves the story reading, with the bar at the foot
   (a phone) or the rail's foot (a tablet or a desktop) to pause it — the way a loop has always gone
   on while you read a word. Swiping to another part while it reads moves the voice there; a tap on
   a passage starts from it.

   One file per passage in the application, played in turn and never seeked. Here a fake clock
   stands in for each, its length the sentence's, at the harness's speed. `storyAudio.ts` is the
   counterpart. */
const reader = { storyId: null, part: 0, passage: 0, at: 0, playing: false, frame: null, last: 0,
                 repeat: false, autoplay: false, following: null, counted: null };

/* A part's passages: its sentences, as a directed voice's recording is cut. */
function passagesOf(part) {
  return part.text.match(/[^.!?…]+[.!?…]+["»”]?\s*/g) || [part.text];
}
const passageSeconds = (text) => Math.max(2.5, text.length * 0.065);
const writtenStories = () => madeList("story").rows.filter((one) => partsOf(one.id).length);

function storyPlay(storyId, part = 0, passage = 0) {
  if (player.playing) loopPause();
  if (reader.storyId !== storyId) reader.counted = null;
  listening = "story";
  Object.assign(reader, { storyId, part, passage, at: 0, playing: true, last: performance.now() });
  noteStoryPart();
  if (!reader.frame) reader.frame = requestAnimationFrame(storyFrame);
  followDeck();
  paintStory();
}
function storyResume() {
  if (!reader.storyId) return;
  if (player.playing) loopPause();
  listening = "story";
  reader.playing = true; reader.last = performance.now();
  if (!reader.frame) reader.frame = requestAnimationFrame(storyFrame);
  paintStory();
}
function storyPause() {
  reader.playing = false;
  if (reader.frame) { cancelAnimationFrame(reader.frame); reader.frame = null; }
  paintStory();
}
function storyStop() {
  storyPause();
  Object.assign(reader, { storyId: null, part: 0, passage: 0, at: 0 });
  if (listening === "story") listening = null;
}

/* A story counts as read once per opening, when it reaches its second part — by the voice or by a
   swipe — so an opening that goes no further than the first page is not a read. */
function noteStoryPart(storyId = reader.storyId, part = reader.part) {
  if (part < 1 || reader.counted === storyId) return;
  reader.counted = storyId;
  PLAY_COUNTS[storyId] = playsOf(storyId) + 1;
}

function storyFrame(now) {
  reader.at += ((now - reader.last) / 1000) * player.speed;
  reader.last = now;
  const parts = partsOf(reader.storyId);
  const passages = passagesOf(parts[reader.part]);
  if (reader.at >= passageSeconds(passages[reader.passage])) {
    reader.at = 0;
    if (reader.passage + 1 < passages.length) reader.passage += 1;
    else if (reader.part + 1 < parts.length) { reader.part += 1; reader.passage = 0; noteStoryPart(); followDeck(); }
    else { storyEnded(); return; }
  }
  paintStory();
  reader.frame = requestAnimationFrame(storyFrame);
}

/* The end, in the loop's order: read it again, else the next story, else stop where it ended. */
function storyEnded() {
  reader.frame = null;
  if (reader.repeat) { storyPlay(reader.storyId); return; }
  if (reader.autoplay) {
    const queue = writtenStories();
    const next = queue[queue.findIndex((one) => one.id === reader.storyId) + 1];
    if (next) {
      const showing = state.stories && state.storyOpen === reader.storyId;
      storyPlay(next.id);
      if (showing) { state.storyOpen = next.id; state.storyAt = 0; render(); }
      else render();
      return;
    }
  }
  reader.playing = false;
  render();
}

/* Previous and Next step a part, as a loop's step a card: back to the top of this one unless it has
   only just begun. */
function storyStep(by) {
  if (!reader.storyId) return;
  const parts = partsOf(reader.storyId);
  const fresh = reader.passage === 0 && reader.at < 3;
  const want = by < 0 ? (fresh ? reader.part - 1 : reader.part) : reader.part + 1;
  if (want < 0 || want >= parts.length) return;
  storyPlay(reader.storyId, want);
}

/* The deck follows the voice when it is on screen. `following` marks the scroll as the voice's,
   so the scroll it causes is not read back as a swipe that moves the voice. */
function followDeck() {
  if (!(state.stories && state.storyOpen === reader.storyId) || state.storyAt === reader.part) return;
  reader.following = reader.part;
  goStory(reader.part);
}

/* Everything the clock moves in a story, and nothing else, as `paintLoops` is for a loop. */
function paintStory() {
  const mine = state.stories && state.storyOpen === reader.storyId && reader.storyId;
  document.querySelectorAll(".story-seg").forEach((seg) => {
    const on = Boolean(mine) && Number(seg.dataset.part) === reader.part && Number(seg.dataset.passage) === reader.passage;
    if (seg.classList.contains("on") !== on) seg.classList.toggle("on", on);
  });
  const play = $("#storyPlay");
  if (play) {
    const here = mine && reader.playing;
    if (play.dataset.glyph !== String(here)) {
      play.dataset.glyph = String(here);
      play.innerHTML = here ? ICON.pause : ICON.play;
      play.setAttribute("aria-label", here ? "Pause" : "Read it aloud");
    }
  }
  if (mine) {
    const parts = partsOf(reader.storyId);
    document.querySelectorAll(".sp-part").forEach((bar, index) => {
      const passages = passagesOf(parts[index]);
      const total = passages.reduce((sum, text) => sum + passageSeconds(text), 0);
      const done = index < reader.part ? total : index > reader.part ? 0
        : passages.slice(0, reader.passage).reduce((sum, text) => sum + passageSeconds(text), 0) + reader.at;
      bar.firstElementChild.style.width = `${Math.min(100, (done / total) * 100)}%`;
    });
    const where = $(".sp-where");
    const text = `Part ${reader.part + 1} of ${parts.length} · ${parts[reader.part].heading}`;
    if (where && where.textContent !== text) where.textContent = text;
  }
  paintNow();
}

function renderStories() {
  const open = state.storyOpen ? storyOf(state.storyOpen) : null;
  if (open) {
    const parts = partsOf(open.id);
    const words = wordsOf(open.id);
    const pages = parts.length + 1;
    const at = Math.min(state.storyAt, pages - 1);
    /* A part's passages, each a place to start: the one sounding is tinted, and a tap on another
       (anywhere but on a word, which looks the word up) moves the voice there. The application reads
       them off the recording; this picture cuts each part at its sentences. */
    const loaded = reader.storyId === open.id;
    const passages = (part, index, language) => `<p class="story-text tappable" lang="${language}">${passagesOf(part).map((text, number) =>
      `<span class="story-seg${loaded && reader.part === index && reader.passage === number ? " on" : ""}" data-part="${index}" data-passage="${number}">${markWords(text, words)}</span>`).join("")}</p>`;
    const partPage = (part, index) => {
      const shown = Boolean(state.storyShown[part.id]);
      return `<article class="card story-card" aria-label="Part ${index + 1}">
        <div class="story-body">
          <div class="story-pic${part.imageRef ? " is-ready" : ""}">${part.imageRef
            ? `<img src="${part.imageRef}" alt="">`
            : `<span class="story-pic-note">${part.failureReason ? "No picture for this part" : "Drawing\u2026"}</span>`}</div>
          <div class="story-copy">
            <span class="card-ornament above" aria-hidden="true">${ICON.hedera}</span>
            <h3 class="story-head"><span class="story-no">${index + 1}</span> \u00b7 ${esc(part.heading)}</h3>
            ${passages(part, index, open.language)}
            <div class="story-tr-slot">${shown
              ? `<p class="story-tr"><span class="story-tr-head">${esc(part.headingTranslation)}. </span>${markWords(part.translation, words, "translationForms")}</p>
                <button class="story-hide" data-hide="${part.id}" aria-label="Hide the translation">Hide</button>`
              : `<button class="story-reveal" data-reveal="${part.id}">Tap to see the translation</button>`}</div>
            <span class="card-ornament below" aria-hidden="true">${ICON.hedera}</span>
          </div>
        </div>
      </article>`;
    };
    /* The last page: the words the story was made from, as the word list draws them. A word it could
       not work in is dimmed rather than dropped. */
    const wordsPage = `<article class="card story-card story-words-page" aria-label="Words in this story">
      <div class="story-body"><div class="story-copy">
        <span class="card-ornament above" aria-hidden="true">${ICON.hedera}</span>
        <h3 class="story-head">Words</h3>
        <div class="rows">${words.map((word) => `<div class="row${word.forms.length ? "" : " unused"}">
          <span class="plate" aria-hidden="true">${word.emoji || "\u{1F4C4}"}</span>
          <span><span class="word">${esc(word.sourceText)}</span><span class="gloss">${esc(word.gloss || "")}</span></span>
        </div>`).join("")}</div>
        <span class="card-ornament below" aria-hidden="true">${ICON.hedera}</span>
      </div></div>
    </article>`;
    return `<section class="loops stories reading">
      <div class="cards story-read">
        <div class="loops-back story-bar">
          <span class="story-bar-side">
            <button class="icon-btn" id="storyBack" aria-label="Back to the stories">${ICON.back}</button>
            <span class="label">Stories</span>
          </span>
          <span class="story-bar-title">${esc(storyTitle(open))}</span>
          <span class="story-bar-end">
            <span class="story-bar-count">${at + 1} / ${pages}</span>
            ${madeStarButton("story", open)}
          </span>
        </div>
        <div class="cards-stage">
          <div class="cards-track" id="storyTrack">${parts.map(partPage).join("")}${wordsPage}</div>
        </div>
        <div class="cards-edges">
          <button class="cards-edge prev" data-story-step="-1" aria-label="The part before">${ICON.back}</button>
          <button class="cards-edge next" data-story-step="1" aria-label="The next part">${ICON.back}</button>
        </div>
      </div>
      ${storyPlayerBlock(open, parts)}
    </section>`;
  }
  const list = madeList("story");
  return `<section class="loops stories">
    <div class="loops-back">
      <button class="icon-btn" id="storiesClose" aria-label="Back to the list">${ICON.back}</button>
      <span class="label">Your words</span><span class="spacer"></span>
    </div>
    ${madeHead("story", list)}
    <div class="loops-list">${list.rows.map((one) => storyRow(one, list.matches.get(one.id))).join("")}${
      list.q && !list.rows.length && !list.archived.length ? `<p class="ext-status">No story of yours uses “${esc(state.query.trim())}”.</p>` : ""}${
      archivedFold("story", list, storyRow)}</div>
  </section>`;
}

/* The star on an open loop or story, in its own top line: liking one is decided while hearing it. */
function madeStarButton(kind, one) {
  const noun = kind === "loop" ? "loop" : "story";
  return `<button class="icon-btn made-star-btn${one.starred ? " on" : ""}" data-made-star="${kind}:${one.id}" aria-pressed="${one.starred}"
    aria-label="${one.starred ? `Unstar this ${noun}` : `Star this ${noun}`}" title="${one.starred ? "Starred — unstar" : "Star"}">${one.starred ? ICON.starOn : ICON.star}</button>`;
}

/* The reader's own controls: a footer under the deck, the loop player's shape, so the thing reached
   for never moves. No scrubber — a passage is never seeked — but one segment per part, filling as it
   is read, and a tap on one goes there. The two switches are the loop's: read it again, and go on to
   the next story. */
function storyPlayerBlock(story, parts) {
  const loaded = reader.storyId === story.id;
  const total = parts.reduce((sum, part) => sum + passagesOf(part).reduce((n, text) => n + passageSeconds(text), 0), 0);
  return `<div class="player story-player">
    <div class="sp-parts">${parts.map((part, index) =>
      `<button class="sp-part" data-sp-part="${index}" aria-label="Part ${index + 1}: ${esc(part.heading)}"><span class="sp-fill" style="width:${loaded && index < reader.part ? 100 : 0}%"></span></button>`).join("")}</div>
    <div class="transport">
      <button class="switch${reader.repeat ? " on" : ""}" data-sp-switch="repeat"
              aria-pressed="${reader.repeat}" aria-label="Read this story again when it ends">${ICON.repeat}</button>
      <button data-sp-step="-1" aria-label="The part before">${ICON.prev}</button>
      <button class="big" id="storyPlay" aria-label="Read it aloud">${ICON.play}</button>
      <button data-sp-step="1" aria-label="The next part">${ICON.next}</button>
      <button class="switch${reader.autoplay ? " on" : ""}" data-sp-switch="autoplay"
              aria-pressed="${reader.autoplay}" aria-label="Go on to the next story when this one ends">${ICON.continue}</button>
    </div>
    <p class="label sp-where">${loaded ? `Part ${reader.part + 1} of ${parts.length} · ${esc(parts[reader.part].heading)}`
      : `${parts.length} parts · ${clock(total)}`}</p>
  </div>`;
}

function openStories() {
  clearQuery();
  state.stories = true; state.loops = false; state.map = false;
  state.openId = null; state.openExt = null; state.add = false;
  render();
}

/* ── the map ──────────────────────────────────────────────────────────────
   One language's senses, laid out by meaning (docs/features/meaning-map.md). `map.js` is the
   component and knows nothing of this file; what is here is the host: which data, the header, the
   peek, find, and the way back from an article. The data is the owner's real map when
   `map-data.local.js` has been generated, and the committed sample otherwise (see README). */

const MAP_STYLES = ["atlas", "constellation", "clouds"];
const MAP_LABELS = ["model", "words", "terms"];
let meaningMap = null;
/* Where the map was left, per language: coming back from an article puts it back exactly there. */
const mapCameras = {};
/* Languages whose map has already grown into place this session. It grows once; after that it is
   simply there, which is what "opens straight away" means for the second visit. */
const mapGrown = new Set();

const mapSource = () => (state.mapSample || !window.MAP_LOCAL ? "sample" : "local");
const mapData = () => {
  const all = mapSource() === "sample" ? window.MAP_SAMPLE : window.MAP_LOCAL;
  return mapOf(all, vocabOf(state.vocab));
};
/* The fixtures hold one map per language, drawn from the owner's own words, so they stand for the
   first vocabulary of each language; any other has no map in the prototype. */
const mapOf = (all, v) => (all && VOCABULARIES.find((x) => x.code === v.code) === v && all[v.code]) || null;
const fold = (s) => String(s).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const count = (n) => n.toLocaleString("en-GB");
/* What a shortcut is called on this machine, for the zoom buttons' titles. */
const MOD = /Mac|iPhone|iPad/.test(navigator.platform) ? "\u2318" : "Ctrl+";

function openMap() {
  state.map = true; state.loops = false; state.stories = false;
  state.openId = null; state.openExt = null; state.add = false;
  render();
}
function closeMap() {
  state.map = false; state.mapSel = -1;
  teardownMap();
  render();
}
function teardownMap() {
  const bar = $(".topbar .map-bar");
  if (bar) bar.remove();
  if (!meaningMap) return;
  meaningMap.destroy();
  meaningMap = null;
}

function mapShell(d) {
  const name = shownName(vocabOf(state.vocab));
  /* `data-map-vocab`, not `data-vocab`: the document's click handler reads any `[data-vocab]` ancestor
     as a pick from the vocabulary menu, and every tap on the map chose the vocabulary again. */
  return `<section class="map" data-map-vocab="${state.vocab}" data-src="${mapSource()}" data-state="${state.mapState || ""}">
    <canvas class="map-canvas" role="img" aria-label="A map of your ${esc(name)} words, arranged by meaning"></canvas>
    <div class="map-top">
      <button class="icon-btn" id="mapClose" aria-label="Back to your words">${ICON.back}</button>
      <div class="map-title"><h2>Map</h2>${d ? `<span class="map-count label">${count(d.senses)} meaning${d.senses === 1 ? "" : "s"} · ${count(d.words)} word${d.words === 1 ? "" : "s"}</span>` : ""}</div>
      <div class="map-find">${ICON.search}
        <input id="mapFind" type="search" placeholder="Find a word on the map" autocomplete="off" spellcheck="false" aria-label="Find a word on the map">
        <ol class="map-hits" id="mapHits" hidden></ol>
      </div>
      <!-- The map's own vocabulary switcher: the top bar that holds the global one is hidden here, and
           which vocabulary a map is of is the one thing that must never be in doubt. Its items are
           ordinary [data-vocab] buttons, so the document's handler does exactly what the global menu
           does. -->
      <div class="map-lang">
        <button class="tb-btn lang-btn" id="mapLangBtn" aria-haspopup="menu" aria-label="Vocabulary: ${esc(name)}">
          <span class="flag">${vocabOf(state.vocab).flag}</span><span class="code">${state.lang.toUpperCase()}</span></button>
        <div class="menu map-lang-menu" id="mapLangMenu">
          <div class="label menu-label">Vocabulary</div>
          ${VOCABULARIES.map((x) => `<button data-vocab="${x.id}" class="${x.id === state.vocab ? "on" : ""}">
            <span>${x.flag}</span><span>${esc(shownName(x))}</span>
            <span class="cnt">${count(mapOf(mapSource() === "sample" ? window.MAP_SAMPLE : window.MAP_LOCAL, x)?.words || 0)}</span>
          </button>`).join("")}
        </div>
      </div>
    </div>
    <div class="map-tools">
      <button class="map-tool" id="mapFit" aria-label="Show the whole map" title="Show the whole map  ${MOD}0">${ICON.fit}</button>
      <button class="map-tool pointer-only" id="mapIn" aria-label="Zoom in" title="Zoom in  ${MOD}+   \u00b7   ${MOD} + scroll">${ICON.plus}</button>
      <button class="map-tool pointer-only" id="mapOut" aria-label="Zoom out" title="Zoom out  ${MOD}\u2212">${ICON.minus}</button>
    </div>
    <aside class="map-peek" id="mapPeek" hidden aria-live="polite"></aside>
    <div class="map-note" id="mapNote" hidden></div>
  </section>`;
}

/* The surface is built once and then kept: re-rendering it would throw away the camera in the middle
   of a pinch. It is rebuilt only when what it shows changes — another language, the other fixture, or
   one of the prototype's states. */
function renderMap() {
  const d = mapData();
  let root = $("#composer .map");
  const stale = !root || root.dataset.mapVocab !== state.vocab || root.dataset.src !== mapSource() ||
    root.dataset.state !== (state.mapState || "");
  if (stale) {
    teardownMap();
    $("#composer").innerHTML = mapShell(d);
    root = $("#composer .map");
    mountMapBar(root);
    startMap(root, d);
  }
  paintPeek();
}

/* The map's row goes into the top bar itself, so the bar keeps its own box, surface and rule and the
   row is its contents — search, Add and sync are hidden while it is there (`acervo.css`). Its Back and
   vocabulary menu are wired here, for every state of the map, the first draw and "no map yet" included. */
function mountMapBar(root) {
  const bar = el('<div class="map-bar"></div>');
  bar.appendChild($(".map-top", root));
  $(".topbar").appendChild(bar);
  bar.addEventListener("click", (ev) => {
    if (ev.target.closest("#mapClose")) { closeMap(); return; }
    if (ev.target.closest("#mapLangBtn")) { $("#mapLangMenu").classList.toggle("open"); return; }
    if (!ev.target.closest(".map-lang")) $("#mapLangMenu").classList.remove("open");
  });
}

function startMap(root, d) {
  const note = $("#mapNote", root);
  // With no map there is nothing to fit, zoom or find in.
  if (state.mapState || !d) { $(".map-tools", root).hidden = true; $(".topbar .map-find").hidden = true; }
  if (state.mapState === "offline" || !d) {
    note.hidden = false;
    note.className = "map-note center";
    note.innerHTML = `<h3>No map yet</h3><p>Your server draws the map, and this device has not reached it
      since you added words to this vocabulary. It will appear here the first time it can.</p>`;
    return;
  }
  if (state.mapState === "drawing") {
    note.hidden = false;
    note.className = "map-note center";
    note.innerHTML = `<div class="map-drawing" aria-hidden="true"><span></span><span></span><span></span></div>
      <h3>Drawing your map</h3><p>The first time takes about a minute, while every meaning is read.
      After that the map opens at once.</p>`;
    /* In the application this ends when the artifact arrives; here, after a moment, it grows. */
    setTimeout(() => { if (state.map && state.mapState === "drawing") { state.mapState = null; mapGrown.delete(state.vocab); render(); } }, 2600);
    return;
  }
  meaningMap = MeaningMap($(".map-canvas", root), {
    onSelect: (point, i) => { state.mapSel = i; paintPeek(); if (i >= 0) meaningMap.reveal(i); },
    onCamera: (cam) => { mapCameras[state.vocab] = cam; },
    onRegion: () => {}
  });
  meaningMap.setStyle(state.mapStyle);
  meaningMap.setLabels(state.mapLabels);
  const returning = mapCameras[state.vocab];
  meaningMap.setData(d, returning ? { camera: returning } : { animate: mapGrown.has(state.vocab) ? null : "grow" });
  mapGrown.add(state.vocab);
  if (state.mapSel >= 0 && d.points[state.mapSel]) meaningMap.select(state.mapSel);
  paintChosen(d);
  if (!d.regions.length) {
    note.hidden = false;
    note.className = "map-note";
    note.textContent = `Regions appear once a vocabulary has about 150 meanings. ${esc(shownName(vocabOf(state.vocab)))} has ${count(d.senses)}.`;
  }
  wireMap(root, d);
}

function wireMap(root, d) {
  const find = $("#mapFind");
  const hits = $("#mapHits");
  let matches = [];
  const paintHits = () => {
    const q = fold(find.value.trim());
    if (!q) { matches = []; hits.hidden = true; meaningMap.highlight(null); return; }
    const scored = [];
    d.points.forEach((p, i) => {
      const h = fold(p.headword);
      const at = h.indexOf(q);
      const g = fold(p.glossAll || "").indexOf(q);
      if (at < 0 && g < 0) return;
      scored.push({ i, score: (at === 0 ? 0 : at > 0 ? 1 : 2) - p.rank * 0.1 });
    });
    scored.sort((a, b) => a.score - b.score);
    matches = scored.map((x) => x.i);
    meaningMap.highlight(new Set(matches));
    hits.hidden = false;
    hits.innerHTML = matches.length
      ? matches.slice(0, 8).map((i, k) => {
          const p = d.points[i];
          return `<li><button data-map-go="${i}" class="${k === 0 ? "on" : ""}"><span>${p.emoji}</span>
            <span lang="${d.language}">${esc(p.headword)}${p.of > 1 ? ` <span class="label">${p.order + 1}/${p.of}</span>` : ""}</span>
            <span class="hit-gloss">${esc(p.gloss || "")}</span></button></li>`;
        }).join("")
      : `<li class="hit-none">Nothing on this map matches “${esc(find.value.trim())}”.</li>`;
  };
  find.addEventListener("input", paintHits);
  find.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && matches.length) { ev.preventDefault(); goTo(matches[0]); find.blur(); }
    if (ev.key === "Escape") { ev.stopPropagation(); find.value = ""; paintHits(); find.blur(); }
  });
  const onClick = (ev) => {
    const go = ev.target.closest("[data-map-go]");
    if (go) { goTo(Number(go.dataset.mapGo)); return; }
    if (ev.target.closest("#mapFit")) { meaningMap && meaningMap.fit(true); return; }
    if (ev.target.closest("#mapIn")) { meaningMap && meaningMap.zoomBy(1.8); return; }
    if (ev.target.closest("#mapOut")) { meaningMap && meaningMap.zoomBy(1 / 1.8); return; }
    if (ev.target.closest("#peekClose")) { state.mapSel = -1; meaningMap.select(-1); paintPeek(); return; }
    if (ev.target.closest("#peekOpen")) { openFromMap(d.points[state.mapSel]); return; }
    if (ev.target.closest("#peekPick")) { togglePointPick(d.points[state.mapSel]); return; }
    if (!ev.target.closest(".map-find")) hits.hidden = true;
  };
  // The surface and the row in the top bar: Find's hits live in the bar, the peek in the surface.
  root.addEventListener("click", onClick);
  $(".topbar .map-bar").addEventListener("click", onClick);
  find.addEventListener("focus", () => { if (find.value.trim()) hits.hidden = false; });
}

/* The peek is painted first, so the camera knows what it will cover before it decides where the sense
   should land. */
function goTo(i) {
  state.mapSel = i;
  $("#mapHits").hidden = true;
  paintPeek();
  meaningMap.select(i, { fly: true });
}

/* What a tap shows: enough to know the sense, and the way on. The same word's other senses are one
   tap each, and the map flies there along the arc it has drawn, which is the whole reason a map of
   senses beats a map of words. */
function paintPeek() {
  const peek = $("#mapPeek");
  if (!peek) return;
  const d = mapData();
  paintChosen(d);
  const p = d && state.mapSel >= 0 ? d.points[state.mapSel] : null;
  $("#composer .map").classList.toggle("peeking", Boolean(p));
  if (!p) {
    peek.hidden = true; peek.innerHTML = "";
    if (meaningMap) meaningMap.setInsets({ left: 0, bottom: 0 });
    return;
  }
  const siblings = d.points.map((q, i) => [q, i]).filter(([q]) => q.w === p.w);
  const vocab = vocabOf(state.vocab);
  peek.hidden = false;
  peek.innerHTML = `
    <div class="peek-head">
      <span class="peek-plate" aria-hidden="true">${p.emoji || "\u{1F4C4}"}</span>
      <div class="peek-id">
        <div class="peek-word" lang="${d.language}">${esc(p.headword)}</div>
        <div class="peek-meta label">${esc(p.pos)}${p.domain ? ` · ${esc(p.domain)}` : ""}</div>
      </div>
      ${p.pic ? `<img class="peek-pic" src="${p.pic}" alt="">` : ""}
      <button class="icon-btn peek-close" id="peekClose" aria-label="Close">${ICON.close}</button>
    </div>
    ${siblings.length > 1 ? `<div class="peek-senses"><span class="label">Meaning ${p.order + 1} of ${p.of}</span>
      ${siblings.map(([q, i]) => `<button class="peek-sib${i === state.mapSel ? " on" : ""}" data-map-go="${i}"
        aria-label="Meaning ${q.order + 1}">${q.emoji} ${q.order + 1}</button>`).join("")}</div>` : ""}
    <p class="peek-def" lang="${d.definitionLang}">${esc(p.definition)}</p>
    ${p.glossAll ? `<p class="peek-gloss" lang="${(vocab.glossLangs || [])[0] || ""}">${esc(p.glossAll)}</p>` : ""}
    ${p.nb.length ? `<div class="peek-near"><span class="label">Near</span>${p.nb.map((j) => {
      const q = d.points[j];
      return `<button class="peek-chip" data-map-go="${j}" lang="${d.language}">${q.emoji} ${esc(q.headword)}</button>`;
    }).join("")}</div>` : ""}
    <div class="peek-actions">
      <button class="tb-btn peek-pick${isPicked(pointKey(p)) ? " on" : ""}" id="peekPick" aria-pressed="${isPicked(pointKey(p))}"
        title="${isPicked(pointKey(p)) ? "In your selection \u2014 remove it" : "Add to selection"}">${isPicked(pointKey(p)) ? `${ICON.selected}<span>Selected</span>` : `${ICON.select}<span>Select</span>`}</button>
      <button class="tb-btn primary peek-open" id="peekOpen">Open the article ${ICON.forward}</button>
    </div>`;
  /* Tell the camera what the peek covers, so a sense it flies to lands in the part still visible. */
  if (meaningMap) {
    const phone = $("#composer .map").clientWidth <= 720 && peek.offsetWidth >= $("#composer .map").clientWidth - 2;
    meaningMap.setInsets(phone ? { left: 0, bottom: peek.offsetHeight } : { left: peek.offsetWidth + 12, bottom: 0 });
  }
}

/* Every sense of a selected word wears the selection's mark: selection is of words, and a map is
   of senses. Indices, because the map component knows nothing of lexemes. */
function paintChosen(d) {
  if (!meaningMap || !d) return;
  const keys = new Set(picks[state.vocab] || []);
  const chosen = new Set();
  if (keys.size) d.points.forEach((p, i) => { if (keys.has(pointKey(p))) chosen.add(i); });
  meaningMap.choose(chosen);
}
function togglePointPick(p) {
  const key = pointKey(p);
  if (key.startsWith("map:")) pickedFromMap[key] = { headword: p.headword, emoji: p.emoji, gloss: p.gloss };
  togglePick(key);
}

/* The article, when the prototype has one for this word; otherwise a note. The way back is remembered
   either way, and the camera is already remembered per language. */
function openFromMap(p) {
  if (!p) return;
  const want = fold(p.headword);
  const hit = LEXEMES.find((x) => x.vocabularyId === state.vocab &&
    (fold(x.headword) === want || fold(x.lemma) === want));
  if (!hit) {
    toast(`In the application this opens “${p.headword}”. The prototype has articles for only a few words.`);
    return;
  }
  state.mapReturn = true;
  state.map = false;
  teardownMap();
  state.openId = hit.id; state.mode = "read";
  render();
}

/* The harness's Update: the layout the device had, then the one that arrived, as the application
   will animate it — the words already on the map glide to where they now belong, and the new ones
   appear after, with a ring. */
function playMapUpdate() {
  const d = mapData();
  if (!meaningMap || !d || !d.before) { toast("This map has no earlier layout to update from"); return; }
  const previous = new Map(d.before.points.map(([i, x, y]) => [d.points[i].id, [x, y]]));
  state.mapSel = -1; paintPeek();
  const arrived = meaningMap.setData(d, { animate: "update", previous, camera: meaningMap.getCamera() });
  paintChosen(d);
  const note = $("#mapNote");
  note.hidden = false;
  note.className = "map-note arrived";
  note.textContent = `${arrived} new meaning${arrived === 1 ? "" : "s"} since you last opened the map`;
  clearTimeout(playMapUpdate.timer);
  playMapUpdate.timer = setTimeout(() => { note.hidden = true; }, 4200);
}

function renderLoops() {
  const open = state.loopOpen ? loopOf(state.loopOpen) : null;
  if (open) {
    return `<section class="loops">
      <div class="loops-back">
        <button class="icon-btn" id="loopBack" aria-label="Back to the loops">${ICON.back}</button>
        <span class="label">Loops</span><span class="spacer"></span>
        ${madeStarButton("loop", open)}
      </div>
      <div class="loop-play">${lyricBlock(open)}${playerBlock(open)}</div>
    </section>`;
  }
  const list = madeList("loop");
  return `<section class="loops">
    <div class="loops-back">
      <button class="icon-btn" id="loopsClose" aria-label="Back to the list">${ICON.back}</button>
      <span class="label">Your words</span><span class="spacer"></span>
    </div>
    ${madeHead("loop", list)}
    <div class="loops-list">${list.rows.map((one) => loopRow(one, list.matches.get(one.id))).join("")}${
      list.q && !list.rows.length && !list.archived.length ? `<p class="ext-status">No loop of yours uses “${esc(state.query.trim())}”.</p>` : ""}${
      archivedFold("loop", list, loopRow)}</div>
  </section>`;
}

/* The bar at the foot for a phone or a tablet, and the chip in the top bar for a desktop. Two skins
   of one thing, so what they say can never disagree; `acervo.css` picks which is drawn. */
function renderLoopBar() {
  const loops = loopsIn(state.vocab).filter((one) => !one.archived);
  if (!nowLoaded()) {
    /* Split in two, and **no `+`**: both surfaces carry their own Make button in their own header,
       and a bar whose job is to be a way in should not also be a way to start something. */
    return `<button class="madebar-half" id="openLoops">
        <span class="madebar-ic">${ICON.note}</span>
        <span class="loopbar-title">Loops</span>
        <span class="loopbar-sub">${loops.length}</span>
      </button>
      <button class="madebar-half" id="openStories">
        <span class="madebar-ic">\u{1F4D6}</span>
        <span class="loopbar-title">Stories</span>
        <span class="loopbar-sub">${storiesIn(state.vocab).filter((one) => !one.archived).length}</span>
      </button>
      <button class="madebar-half" id="openMap">
        <span class="madebar-ic">${ICON.map}</span>
        <span class="loopbar-title">Map</span>
        <span class="loopbar-sub">${(() => { const d = mapData(); return d ? count(d.senses) : "\u2014"; })()}</span>
      </button>`;
  }
  /* Playing — a loop or a story, whichever was started last: the transport, what it is and how far
     it has got, the next one in the list it was started from, and close. */
  const next = nowNext();
  const noun = listening === "story" ? "story" : "loop";
  return `<span class="loopbar-line" style="width:0"></span>
    <button class="loopbar-play" id="barPlay" aria-label="Play"><span class="glyph">${ICON.play}</span></button>
    <button class="loopbar-main" id="barOpen">
      <span class="loopbar-title"></span>
      <span class="loopbar-sub"></span>
    </button>
    <button class="icon-btn loopbar-next" id="barNext" aria-label="The next ${noun}" title="${next ? `Next: ${esc(nowTitleOf(next))}` : `No ${noun} after this one`}"${next ? "" : " disabled"}>${ICON.next}</button>
    <button class="icon-btn loopbar-close" id="barClose" aria-label="Stop and close" title="Stop and close">${ICON.close}</button>`;
}

/* ── now playing, everywhere it is shown ──
   One thing is playing at a time, and three places say what it is, each for one device shape: the
   bar at the foot of a phone, the card at the foot of the rail on a tablet or a desktop, and — only
   while an article has hidden the rail on a tablet — a chip in the top bar, which has the room for
   a title that the article's own bar does not. Each is hidden while the thing playing is open in its
   own player, which already carries every control. */
function nowLoaded() {
  return listening === "loop" ? Boolean(player.loopId) : listening === "story" ? Boolean(reader.storyId) : false;
}
function nowPlaying() { return listening === "loop" ? player.playing : listening === "story" ? reader.playing : false; }
function nowOwnOpen() {
  return (listening === "loop" && state.loops && state.loopOpen === player.loopId)
    || (listening === "story" && state.stories && state.storyOpen === reader.storyId);
}
function nowNext() {
  if (listening === "loop") return loopNeighbour(1);
  if (listening === "story") {
    const queue = writtenStories();
    return queue[queue.findIndex((one) => one.id === reader.storyId) + 1] || null;
  }
  return null;
}
const nowTitleOf = (one) => (one.id.startsWith("st") ? storyTitle(one) : loopTitle(one));

/* What is said about it: for a loop the word being taught and the clock, for a story its title and
   the part. `short` is the chip's and the rail's, which have room for one figure. */
function nowText() {
  if (listening === "story") {
    const story = storyOf(reader.storyId);
    const parts = partsOf(reader.storyId);
    const seconds = (part) => passagesOf(part).reduce((sum, text) => sum + passageSeconds(text), 0);
    const total = parts.reduce((sum, part) => sum + seconds(part), 0);
    const done = parts.slice(0, reader.part).reduce((sum, part) => sum + seconds(part), 0)
      + passagesOf(parts[reader.part]).slice(0, reader.passage).reduce((sum, text) => sum + passageSeconds(text), 0) + reader.at;
    return { title: storyTitle(story), sub: `Story · part ${reader.part + 1} of ${parts.length}`,
             short: `${reader.part + 1} / ${parts.length}`, fraction: total ? done / total : 0 };
  }
  const loop = loopOf(player.loopId);
  const current = loopWordAt(loopItemsOf(loop.id), loopCards(loopCuesOf(loop.id)), player.at);
  return { title: current ? current.sourceText : loopTitle(loop, 2), sub: `${clock(player.at)} / ${clock(loop.durationSeconds)}`,
           short: clock(player.at), fraction: loop.durationSeconds ? player.at / loop.durationSeconds : 0 };
}

function paintNow() {
  const playing = nowPlaying();
  ["#barPlay", "#chipPlay", "#railPlay"].forEach((id) => {
    const button = $(id);
    if (button && button.dataset.glyph !== String(playing)) {
      button.dataset.glyph = String(playing);
      button.querySelector(".glyph").innerHTML = playing ? ICON.pause : ICON.play;
      button.setAttribute("aria-label", playing ? "Pause" : "Play");
    }
  });
  if (!nowLoaded()) return;
  const t = nowText();
  const set = (sel, text) => document.querySelectorAll(sel).forEach((node) => { if (node.textContent !== text) node.textContent = text; });
  set(".loopbar-title, .loop-chip-word, .rail-now-title", t.title);
  set(".loopbar-sub", t.sub);
  set(".loop-chip-at, .rail-now-sub", t.short);
  const percent = `${Math.max(0, Math.min(1, t.fraction)) * 100}%`;
  const line = $(".loopbar-line"); if (line) line.style.width = percent;
  const ring = $("#railPlay"); if (ring) ring.style.setProperty("--at", percent);
}

function toggleNow() {
  if (listening === "loop") { player.playing ? loopPause() : loopPlay(); }
  else if (listening === "story") { reader.playing ? storyPause() : storyResume(); }
  if (state.loops || state.stories) render();
}
function nextNow() {
  const next = nowNext();
  if (!next) return;
  if (listening === "loop") {
    const showing = state.loops && state.loopOpen === player.loopId;
    loopLoad(next.id, { play: true });
    if (showing) state.loopOpen = next.id;
  } else {
    const showing = state.stories && state.storyOpen === reader.storyId;
    storyPlay(next.id);
    if (showing) { state.storyOpen = next.id; state.storyAt = 0; }
  }
  render();
}
function stopNow() {
  if (listening === "loop") { loopPause(); player.loopId = null; player.at = 0; listening = null; }
  else if (listening === "story") storyStop();
}
/* Opens what is playing in its own player: the loop, or the story at the part being read. */
function openNow() {
  if (listening === "story") {
    clearQuery();
    state.stories = true; state.loops = false; state.map = false;
    state.openId = null; state.openExt = null; state.add = false;
    state.storyOpen = reader.storyId; state.storyAt = reader.part;
    render();
    return;
  }
  state.loopOpen = player.loopId;
  openLoops();
}
/* The chip in the top bar: play/pause, and what it is, which opens it. */
function nowChip(prefix) {
  return `<span class="tb-btn loop-chip playing">
    <button class="loop-chip-play" id="${prefix}Play" aria-label="Play"><span class="glyph">${ICON.play}</span></button>
    <button class="loop-chip-what" id="${prefix}Open">
      <span class="loop-chip-word"></span><span class="loop-chip-at"></span>
    </button></span>`;
}

/* The selection bar. It says how many words are selected and which, as many whole words as fit and
   then "+N", and offers the two things a selection is for today. Its text opens the list of every
   selected word, where one can be taken out without finding it again among a thousand.

   Drawn over the list, the map and an article — reading is when words are gathered — and never over
   Add, the loops or the stories, whose own Make buttons offer the selection. Over an article it is a
   wide window's only: on a phone the word has the whole screen and its foot is the ask dock's, so
   `acervo.css` hides it there, and it steps aside at any width while a conversation is open. */
function selectionShown() {
  return picked().length > 0 && !state.add && !state.loops && !state.stories;
}
/* Whether the bar can be seen over an article — the same width the stylesheet decides it by. */
const selBarOverArticle = () => $(".viewport").clientWidth > 720;
function renderSelBar() {
  const words = picked();
  if (!words.length) return "";
  return `<button class="selbar-what" id="selList" aria-haspopup="menu" aria-expanded="${state.selList}"
      aria-label="Your selection: ${wordsCount(words.length)}. Show them">
      <span class="selbar-badge" aria-hidden="true">${ICON.selected}</span>
      <span class="selbar-text">
        <span class="selbar-title">${wordsCount(words.length)} selected</span>
        <span class="selbar-words" lang="${state.lang}" data-words="${esc(words.map((w) => w.headword).join("|"))}"><span class="fit-text">${esc(words.map((w) => w.headword).join(" · "))}</span></span>
      </span>
    </button>
    <button class="tb-btn selbar-make" id="selLoop" aria-label="Make a loop from these words">${ICON.note}<span>Loop</span></button>
    <button class="tb-btn selbar-make" id="selStory" aria-label="Make a story from these words"><span class="selbar-ic" aria-hidden="true">\u{1F4D6}</span><span>Story</span></button>
    <button class="icon-btn selbar-clear" id="selClear" aria-label="Forget the selection" title="Forget the selection">${ICON.close}</button>
    ${state.selList ? `<div class="menu open sel-menu" role="menu" aria-label="Selected words">
      <div class="label menu-label">Your selection · ${esc(shownName(vocabOf(state.vocab)))}</div>
      <div class="sel-items">${words.map((w) => `<div class="sel-item">
        <button class="sel-open" data-sel-open="${w.key}" role="menuitem">
          <span class="plate" aria-hidden="true">${w.emoji || "\u{1F4C4}"}</span>
          <span class="sel-id"><span class="sel-word" lang="${state.lang}">${esc(w.headword)}</span><span class="sel-gloss">${esc(w.gloss || "")}</span></span>
        </button>
        <button class="sel-drop" data-sel-drop="${w.key}" aria-label="Remove ${esc(w.headword)} from the selection" title="Remove from the selection">${ICON.close}</button>
      </div>`).join("")}</div>
      <div class="menu-sep"></div>
      <button role="menuitem" id="selClear2">Clear the selection</button>
    </div>` : ""}`;
}

/* The words line gives up whole words rather than the end of one, as a story row's does, and says
   how many it left out: "+3" rather than "· …", because here the number is the point. */
function fitSelWords() {
  const line = $(".selbar-words[data-words]");
  if (!line) return;
  const words = line.dataset.words.split("|");
  const text = line.querySelector(".fit-text");
  let ruler = line.querySelector(".fit-ruler");
  if (!ruler) {
    ruler = document.createElement("span");
    ruler.className = "fit-ruler";
    ruler.setAttribute("aria-hidden", "true");
    ruler.innerHTML = [...words, " · ", `  +${words.length}`].map((piece) => `<span>${esc(piece)}</span>`).join("");
    line.appendChild(ruler);
  }
  const widths = [...ruler.children].map((one) => one.getBoundingClientRect().width);
  const [separator, more] = widths.slice(words.length);
  const across = (n) => widths.slice(0, n).reduce((sum, w) => sum + w, 0) + Math.max(n - 1, 0) * separator;
  let shown = words.length;
  if (across(shown) > line.clientWidth) {
    shown = 1;
    for (let n = words.length - 1; n >= 1; n -= 1) {
      if (across(n) + more <= line.clientWidth) { shown = n; break; }
    }
  }
  text.innerHTML = esc(words.slice(0, shown).join(" · ")) +
    (shown < words.length ? ` <span class="fit-more">+${words.length - shown}</span>` : "");
}
window.addEventListener("resize", fitSelWords);

function wireSelBar(root) {
  root.addEventListener("click", (ev) => {
    if (ev.target.closest("#selList")) { state.selList = !state.selList; render(); return; }
    if (ev.target.closest("#selClear") || ev.target.closest("#selClear2")) { clearPicks(); return; }
    if (ev.target.closest("#selLoop")) { state.selList = false; render(); openLoopDialog("selection"); return; }
    if (ev.target.closest("#selStory")) { state.selList = false; render(); openStoryDialog("selection"); return; }
    const drop = ev.target.closest("[data-sel-drop]");
    if (drop) { togglePick(drop.dataset.selDrop); return; }
    const open = ev.target.closest("[data-sel-open]");
    if (open) {
      const entry = pickEntry(open.dataset.selOpen);
      state.selList = false;
      if (!entry || !entry.article) { toast(`In the application this opens “${entry ? entry.headword : "it"}”. The prototype has articles for only a few words.`); render(); return; }
      if (state.map) { state.mapReturn = true; state.map = false; teardownMap(); }
      state.openId = entry.article; state.mode = "read"; state.card = 0;
      render();
    }
  });
}
wireSelBar($("#selbar"));
/* A press anywhere else puts the list away, as the article's menu does. */
document.addEventListener("pointerdown", (ev) => {
  if (state.selList && !ev.target.closest(".selbar")) { state.selList = false; paintSelBar(); }
});

/* Only the bar, so closing its list under a press elsewhere does not rebuild what was pressed. */
function paintSelBar() {
  const shown = selectionShown();
  const bar = $("#selbar");
  bar.innerHTML = shown ? renderSelBar() : "";
  bar.style.display = shown ? "" : "none";
  $(".app").classList.toggle("selecting", shown);
  $(".app").classList.toggle("asking", Boolean(state.openId) && state.ask !== "dock");
  /* On a phone the Made bar gives way to it; a loop that is playing keeps its bar, under this one,
     because hiding what is sounding would be worse than a second row. Over an article, an external
     entry or Add neither is drawn, as in the application (`MadeBar.tsx`): that column's foot is the
     ask dock's. */
  const elsewhere = Boolean(state.openId || state.openExt || state.add);
  $("#loopbar").style.display = elsewhere || (shown && !nowLoaded()) ? "none" : "";
  /* Split in three only while nothing plays, as `MadeBar.tsx` draws it; the player is one row. */
  $("#loopbar").classList.toggle("madebar", !nowLoaded());
  if (shown) fitSelWords();
}

/* Shown by `acervo.css` only on a tablet-sized window whose rail an article has hidden. A desktop
   reads the rail's card instead. */
function renderLoopChip() {
  return nowLoaded() ? nowChip("chip") : "";
}

/* Everything that moves with the clock, and nothing else: re-rendering the surface sixty times a
   second would lose the scroll position, the focus and the animation all at once. Each write is
   guarded by a comparison, so a frame in which nothing changed touches no DOM. */
function paintLoops() {
  const loop = player.loopId ? loopOf(player.loopId) : null;
  const button = $("#playPause");
  if (button && button.dataset.glyph !== String(player.playing)) {
    button.dataset.glyph = String(player.playing);
    button.innerHTML = player.playing ? ICON.pause : ICON.play;
    button.setAttribute("aria-label", player.playing ? "Pause" : "Play");
  }
  paintNow();
  if (!loop) return;

  const fraction = loop.durationSeconds ? player.at / loop.durationSeconds : 0;
  const percent = `${Math.max(0, Math.min(1, fraction)) * 100}%`;
  const fill = $(".seek-fill"); if (fill) fill.style.width = percent;
  const knob = $(".seek-knob"); if (knob) knob.style.left = percent;
  const at = $(".seek-times .at"); if (at && at.textContent !== clock(player.at)) at.textContent = clock(player.at);

  const rows = loopItemsOf(loop.id);
  const cards = loopCards(loopCuesOf(loop.id));
  const moment = loopMomentAt(cards, player.at);
  document.querySelectorAll(".lyric-row").forEach((element, i) => {
    const want = i === moment.card ? "now" : i < moment.card ? "past" : "next";
    if (element.dataset.state !== want) {
      element.dataset.state = want;
      element.classList.toggle("now", want === "now");
      element.classList.toggle("past", want === "past");
      if (want === "now") element.scrollIntoView({ block: "center", behavior: "smooth" });
    }
    element.querySelectorAll(".lyric-line").forEach((line, number) => {
      /* Said or not said, asked of the clock every frame — which is what makes a backwards drag put
         the answer away again rather than leaving it up because it was once shown. */
      const said = player.at >= Number(line.dataset.heard);
      if (line.dataset.said !== String(said)) {
        line.dataset.said = String(said);
        line.lastElementChild.outerHTML = said
          ? `<span class="lyric-said">${esc(line.dataset.text)}</span>`
          : '<span class="lyric-held"></span>';
      }
      /* Which line is sounding: colour, and nothing else. No weight, no size, no offset — so a
         screen left running for four minutes never reflows under the eye that glances at it. */
      line.classList.toggle("saying", i === moment.card && number === moment.sounding);
    });
  });

}

/* ── make a loop, make a story ──
   `MakeDialog.tsx`, `WordPicker.tsx`, `ChoiceCarousel.tsx`, `LoopFormat.tsx`: one frame for both, the
   button in a footer that never scrolls away, the words shown before they are sent, and every long
   catalogue a carousel of pictures with All as a grid in place of the body. */
const MAKE_ICON = {
  dice: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="3.5"/><g fill="currentColor" stroke="none"><circle cx="8.6" cy="8.6" r="1.35"/><circle cx="15.4" cy="8.6" r="1.35"/><circle cx="12" cy="12" r="1.35"/><circle cx="8.6" cy="15.4" r="1.35"/><circle cx="15.4" cy="15.4" r="1.35"/></g></svg>',
  shuffle: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h3c2.2 0 3.3 1.2 4.5 3.4l1 1.8c1.2 2.2 2.3 3.8 4.5 3.8H20"/><path d="M4 17h3c1.3 0 2.2-.5 3-1.4M14 8.4c.8-.9 1.7-1.4 3-1.4h3"/><path d="M17.5 4.5L20 7l-2.5 2.5M17.5 14.5L20 17l-2.5 2.5"/></svg>',
  peak: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 19.5l6.5-11.5 3.6 6.2 2.4-3.7 5.5 9z"/><path d="M7.4 11.7l2.1 1.3 1.6-1.2"/></svg>',
  gem: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 4.5h11l3.5 5L12 20 3 9.5z"/><path d="M3 9.5h18M9.5 4.5 8 9.5l4 10.5 4-10.5-1.5-5"/></svg>',
  sparkle: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M11 3.5l1.9 5.1 5.1 1.9-5.1 1.9L11 17.5l-1.9-5.1L4 10.5l5.1-1.9z"/><path d="M18 14.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/></svg>',
  grid: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/></svg>',
  redraw: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M20 12a8 8 0 1 1-2.34-5.66"/><path d="M20 4v5h-5"/></svg>',
  picture: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M4 16.5l4.5-4 3.5 3 3-2.5 5 4"/></svg>',
  drill: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11.5V10a4 4 0 0 1 4-4h11.5M16.5 3l3 3-3 3M20 12.5V14a4 4 0 0 1-4 4H4.5M7.5 21l-3-3 3-3"/></svg>',
  mic: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3.5" width="6" height="10.5" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0"/><path d="M12 18v2.5M8.5 20.5h7"/></svg>',
  tale: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 7C10 5.5 7.5 5 4 5v12.5c3.5 0 6 .5 8 2 2-1.5 4.5-2 8-2V5c-3.5 0-6 .5-8 2z"/><path d="M12 7v12.5"/><path d="M6.5 9h3M6.5 12h3M14.5 9h3M14.5 12h3"/></svg>'
};
const ORDERS = [
  { id: "random", label: "Random", icon: "shuffle" },
  { id: "hard", label: "Hard", icon: "peak" },
  { id: "rare", label: "Rare", icon: "gem" },
  { id: "newest", label: "Newest", icon: "sparkle" }
];
const MAKE = {
  loop: { max: 24, least: 4, initial: 12, usable: (x) => Boolean(x.primaryGloss), why: "no single term to say", label: "Make the loop", title: "Make a loop" },
  story: { max: 8, least: 1, initial: 3, usable: () => true, why: "", label: "Make the story", title: "Make a story" },
  /* The player's New music — `LoopMusicDialog.tsx`: the loop dialog's music alone, for the loop open. */
  music: { label: "Make new music", title: "New music" }
};
/* The prototype's stand-in for the rarity figures the server answers (`GET /words/rarity`). */
const zipfOf = (x) => (x.headword.length * 7919) % 50 / 10;

/* Every candidate in the order a draw takes them: words in no loop (or story) yet first, then the
   order chosen — `drawOrder` in `selectors.ts`. Hard orders by Anki and uses use only to break ties. */
function drawOrder(kind, order, seed) {
  const used = new Map();
  const rows = kind === "loop" ? LOOP_ITEMS.map((i) => [i.loopId, i.lexemeId]) : STORY_WORDS.map((w) => [w.storyId, w.lexemeId]);
  for (const [, id] of new Map(rows.map(([owner, id]) => [`${owner}:${id}`, [owner, id]])).values()) used.set(id, (used.get(id) || 0) + 1);
  const pool = LEXEMES.filter((x) => x.vocabularyId === state.vocab && x.status !== "aside" && MAKE[kind].usable(x)
    && (state.topic === "all" || x.topics.includes(state.topic)));
  let s = seed;
  const shuffled = pool.map((x) => { s = (s * 1103515245 + 12345) % 2147483648; return [s, x]; }).sort((a, b) => a[0] - b[0]).map(([, x]) => x);
  const u = (x) => used.get(x.id) || 0;
  const by = {
    random: (a, b) => u(a) - u(b),
    newest: (a, b) => u(a) - u(b) || String(b.createdAt).localeCompare(String(a.createdAt)),
    rare: (a, b) => u(a) - u(b) || zipfOf(a) - zipfOf(b),
    hard: (a, b) => ((b.study?.difficulty ?? -1) - (a.study?.difficulty ?? -1)) || u(a) - u(b)
  };
  return { ordered: shuffled.sort(by[order]), unused: pool.filter((x) => !u(x)).length };
}

function makeChip(w, button) {
  const body = `<span aria-hidden="true">${w.emoji || "\u{1F4C4}"}</span>${esc(w.headword)}`;
  return button
    ? `<button type="button" class="make-chip" lang="${state.lang}" data-swap="${w.id}" aria-label="Remove ${esc(w.headword)}" title="Remove — the next word takes its place">${body}<span class="make-chip-x">${ICON.close}</span></button>`
    : `<span class="make-chip${w.skip ? " skip" : ""}" lang="${state.lang}"${w.skip ? ` title="Left out: ${esc(w.skip)}"` : ""}>${body}</span>`;
}

/* The words block: the orders, the count, and the chips that will be sent. */
function wordPicker(kind, draw) {
  const rule = MAKE[kind];
  const selection = picked();
  const fromSelection = draw.choice === "selection" && selection.length;
  const pills = ORDERS.map((o) => `<button type="button" role="radio" data-order="${o.id}" aria-checked="${draw.choice === o.id}" class="word-order${draw.choice === o.id ? " on" : ""}">${MAKE_ICON[o.icon]}${o.label}</button>`).join("")
    + (selection.length ? `<button type="button" role="radio" data-order="selection" aria-checked="${Boolean(fromSelection)}" aria-label="Selection · ${selection.length}" class="word-order${fromSelection ? " on" : ""}">${ICON.selected}Selection<span class="word-order-count">${selection.length}</span></button>` : "");
  const hard = LEXEMES.some((x) => x.study?.reps > 0);
  const caption = draw.choice === "hard" ? (hard ? "Words Anki says you find hardest." : "Needs your review history from Anki, which has none yet.")
    : draw.choice === "rare" ? `Words least common in everyday ${langOf(state.lang).name}.` : "";
  let chips = "", note = "", count = "";
  if (fromSelection) {
    let used = 0;
    const words = selection.map((w) => {
      if (!rule.usable({ primaryGloss: w.loopable })) return { ...w, id: w.key, skip: rule.why };
      used += 1;
      return { ...w, id: w.key, skip: used > rule.max ? `a ${kind} takes at most ${rule.max}` : "" };
    });
    draw.ids = words.filter((w) => !w.skip).map((w) => w.id);
    chips = words.map((w) => makeChip(w, false)).join("");
    const skipped = words.filter((w) => w.skip);
    note = skipped.length ? `<p class="word-note">Left out, ${esc(skipped[0].skip)}: ${skipped.map((w) => `<i lang="${state.lang}">${esc(w.headword)}</i>`).join(", ")}.</p>` : "";
  } else {
    const { ordered, unused } = drawOrder(kind, draw.choice, draw.seed);
    const most = Math.max(Math.min(rule.max, ordered.length), Math.min(rule.least, ordered.length));
    const least = Math.min(rule.least, most);
    draw.count = Math.min(Math.max(draw.count, least), most);
    const fresh = ordered.filter((x) => !draw.passed.has(x.id));
    const words = [...fresh, ...ordered.filter((x) => draw.passed.has(x.id))].slice(0, draw.count);
    draw.ids = words.map((x) => x.id);
    chips = words.map((x) => makeChip(x, true)).join("")
      + (ordered.length > draw.count ? `<button type="button" class="make-chip other" data-redraw>${MAKE_ICON.redraw}Other words</button>` : "");
    const pool = draw.choice === "hard" ? `hardest first, from ${ordered.length}`
      : unused >= draw.count ? `of ${unused} not in a ${kind} yet`
        : unused ? `${unused} not in a ${kind} yet, then the least used` : `all have been in a ${kind}: the least used first`;
    const tally = `<span class="word-tally"><output>${wordsCount(draw.count)}${kind === "loop" ? `<small> · about ${Math.max(1, Math.round(draw.count * 40 / 60))} min</small>` : ""}</output><small class="word-pool">${pool}</small></span>`;
    count = kind === "loop"
      ? `<div class="word-count"><input type="range" data-count min="${least}" max="${most}" value="${draw.count}" aria-label="How many words">${tally}</div>`
      : `<div class="word-count"><span class="seg word-count-seg" role="radiogroup" aria-label="How many words">${Array.from({ length: most - least + 1 }, (_, i) => least + i)
        .map((n) => `<button type="button" role="radio" data-count-to="${n}" aria-checked="${n === draw.count}" class="${n === draw.count ? "on" : ""}">${n}</button>`).join("")}</span>${tally}</div>`;
  }
  return `<div class="word-picker">
    <div class="word-orders" role="radiogroup" aria-label="Which words">${pills}</div>
    ${caption ? `<p class="word-caption${draw.choice === "hard" && !hard ? " warn" : ""}">${caption}</p>` : ""}
    ${count}<div class="make-words">${chips}</div>${note}</div>`;
}

/* A catalogue entry's picture, or its emoji or initial when it has none yet (`art.tsx`). */
function art(group, id, label, emoji = "") {
  const stand = `<span class="choice-stand-in${emoji ? " emoji" : ""}"${group ? " hidden" : ""} aria-hidden="true">${emoji || esc(label.charAt(0).toUpperCase())}</span>`;
  return group ? `<img class="choice-img" src="img/art/${group}/${id}.webp" alt="" loading="lazy" onerror="this.hidden=true;this.nextElementSibling.hidden=false">${stand}` : stand;
}
const iconArt = (svg) => `<span class="choice-stand-in icon" aria-hidden="true">${svg}</span>`;

/* `MusicPlay.tsx`: ▶ for music heard on its own — a style's sample, a saved piece's music. Here the
   playback is simulated: a moment of loading, then the ring fills over the sample's 24 seconds. */
const RING = 2 * Math.PI * 16;
const hearing = { id: null, loading: false, started: 0, seconds: 24, frame: 0, timer: 0 };
function musicPlay(id, label, size = "large") {
  const on = hearing.id === id, loading = on && hearing.loading, playing = on && !loading;
  const ring = loading ? `<circle class="arc" cx="18" cy="18" r="16" stroke-dasharray="${(RING * 0.28).toFixed(1)} ${RING.toFixed(1)}"/>`
    : playing ? `<circle class="fill" cx="18" cy="18" r="16" stroke-dasharray="0 ${RING.toFixed(1)}"/>` : "";
  return `<button type="button" class="music-play ${size}${loading ? " loading" : ""}${playing ? " playing" : ""}" data-hear="${esc(id)}" data-label="${esc(label)}" aria-label="${on ? "Stop" : `Hear ${esc(label)}`}"><svg class="music-play-ring" viewBox="0 0 36 36" aria-hidden="true">${ring}</svg>${playing ? ICON.pause : ICON.play}</button>`;
}
function drawHearing() {
  for (const button of document.querySelectorAll("[data-hear]")) {
    button.outerHTML = musicPlay(button.dataset.hear, button.dataset.label, button.classList.contains("small") ? "small" : "large");
  }
}
function stopHearing() {
  cancelAnimationFrame(hearing.frame); clearTimeout(hearing.timer);
  hearing.id = null; hearing.loading = false;
  drawHearing();
}
function hear(id) {
  if (hearing.id === id) return stopHearing();
  cancelAnimationFrame(hearing.frame); clearTimeout(hearing.timer);
  Object.assign(hearing, { id, loading: true });
  drawHearing();
  hearing.timer = setTimeout(() => {
    if (hearing.id !== id) return;
    Object.assign(hearing, { loading: false, started: performance.now() });
    drawHearing();
    const tick = () => {
      const share = (performance.now() - hearing.started) / (hearing.seconds * 1000);
      if (share >= 1) return stopHearing();
      const fill = document.querySelector(`[data-hear="${CSS.escape(id)}"] .fill`);
      if (fill) fill.setAttribute("stroke-dasharray", `${(RING * share).toFixed(1)} ${RING.toFixed(1)}`);
      hearing.frame = requestAnimationFrame(tick);
    };
    hearing.frame = requestAnimationFrame(tick);
  }, 450);
}

/* `ChoiceCarousel` and `ChoiceGrid`: the choice in the middle of a row of pictures, larger than its
   neighbours, its name and sentence under the row; and the whole catalogue as a grid. `action` is a
   control on the middle picture only — music's ▶ — or nothing. */
function carousel(name, choices, value, idle = "", action = null) {
  const at = choices.findIndex((c) => c.id === value);
  const chosen = choices[at];
  const middle = at >= 0 ? at : Math.floor((choices.length - 1) / 2);
  const items = choices.map((c, i) => {
    const control = action && i === middle ? action(c) : "";
    return `<div class="carousel-item${i === at ? " on" : ""}" data-choice="${esc(c.id)}">
      <button type="button" role="radio" aria-checked="${i === at}" tabindex="${i === Math.max(at, 0) ? 0 : -1}" aria-label="${esc(c.label)}"${i === at ? "" : ` title="${esc(c.label)}"`}><span class="choice-art">${c.art}</span></button>${control ? `<span class="carousel-action">${control}</span>` : ""}</div>`;
  }).join("");
  return `<div class="carousel"><div class="carousel-frame">
      <div class="carousel-row" data-row="${esc(name)}"><div class="carousel-track" role="radiogroup" aria-label="${esc(name)}" data-strip="${esc(name)}">${items}</div></div>
      <button type="button" class="carousel-step prev" data-step="-1" data-strip="${esc(name)}" aria-label="Previous: ${esc(name)}"${at <= 0 ? " hidden" : ""}>${ICON.back}</button>
      <button type="button" class="carousel-step next" data-step="1" data-strip="${esc(name)}" aria-label="Next: ${esc(name)}"${at >= choices.length - 1 ? " hidden" : ""}>${ICON.forward}</button>
    </div><div class="carousel-caption${choices.some((c) => c.about) ? " described" : ""}" aria-hidden="true">${chosen
      ? `<strong>${esc(chosen.label)}</strong>${chosen.about ? `<span>${esc(chosen.about)}</span>` : ""}` : `<span>${esc(idle)}</span>`}</div></div>`;
}
function choiceGrid(name, choices, value) {
  return `<div class="choice-grid" role="radiogroup" aria-label="${esc(name)}" data-strip="${esc(name)}">${choices.map((c) => `<div class="choice${c.id === value ? " on" : ""}" data-choice="${esc(c.id)}">
    <button type="button" role="radio" aria-checked="${c.id === value}"><span class="choice-art">${c.art}</span>
      <span class="choice-name">${esc(c.label)}</span>${c.about ? `<span class="choice-about">${esc(c.about)}</span>` : ""}</button></div>`).join("")}</div>`;
}
/* `centred`: the default choice in the middle of a carousel's list, so it opens with both sides filled. */
const centred = (list) => { const half = Math.floor((list.length - 1) / 2); return [...list.slice(1, half + 1), list[0], ...list.slice(half + 1)]; };
const allLink = (name, count) => `<button type="button" class="make-more" data-all="${esc(name)}" aria-label="All ${count}: ${esc(name)}">All ${count} ›</button>`;

/* A carousel's pictures sized by their distance from the middle, as `ChoiceCarousel` writes them;
   returns the one nearest the middle. The row is Embla's, as in the application. */
function paintCarousel(embla) {
  const box = embla.rootNode().getBoundingClientRect();
  const centre = box.left + box.width / 2;
  let nearest = 0, least = Infinity;
  embla.slideNodes().forEach((slide, i) => {
    const rect = slide.getBoundingClientRect();
    const dist = Math.abs(rect.left + rect.width / 2 - centre) / (rect.width || 1);
    if (dist < least) { least = dist; nearest = i; }
    slide.style.setProperty("--scale", (dist <= 1 ? 1.2 - 0.2 * dist : Math.max(0.72, 1 - 0.16 * (dist - 1))).toFixed(3));
    slide.style.setProperty("--fade", (dist <= 1 ? 1 : Math.max(0.35, 1 - 0.32 * (dist - 1))).toFixed(3));
    slide.style.setProperty("--off", Math.min(1, dist).toFixed(3));
  });
  return nearest;
}

/* `LoopMusic.tsx`: Surprise me and the styles as a carousel; saved music as a section of its own. */
function musicTiles() {
  return [
    { id: "surprise", label: "Surprise me", about: "New music, in any style", art: iconArt(MAKE_ICON.dice) },
    ...LOOP_SCHEMA.families.map((f) => ({ id: f.id, label: f.label, about: f.description, art: art("music", f.id, f.label) }))
  ];
}
/* `SavedCards` and `SavedMusic`: the two most recent in their section, All for every one in place
   of the body; a chosen piece beyond the two takes the second place. */
function savedCards(beds, value) {
  return `<div class="music-favourites" role="radiogroup" aria-label="Saved music" data-strip="Music style">${beds.map((bed) => {
    const id = `bed:${bed.id}`, on = id === value, label = styleLabel(bed.styleId);
    return `<div class="favourite${on ? " on" : ""}" data-choice="${id}">
      <button type="button" role="radio" aria-checked="${on}" aria-label="${esc(label)}, ${esc(bedAbout(bed))}">
        <span class="favourite-art">${art("music", bed.styleId, label)}</span>
        <span class="favourite-text"><span class="favourite-name">${keepGlyph(true)}${esc(label)}</span><span class="favourite-about">${esc(bedAbout(bed))}</span></span>
      </button>${musicPlay(id, label, "small")}<button type="button" class="favourite-remove" data-unkeep="${esc(bed.id)}" aria-label="Remove ${esc(label)} from saved music" title="Remove from saved music"><span aria-hidden="true">${ICON.close}</span></button></div>`;
  }).join("")}</div>`;
}
function savedMusic(d, beds = BEDS) {
  if (!beds.length) return "";
  const chosen = beds.find((bed) => `bed:${bed.id}` === d.music);
  const shown = chosen && beds.indexOf(chosen) >= 2 ? [beds[0], chosen] : beds.slice(0, 2);
  return makeSection("Saved music", savedCards(shown, d.music), beds.length > 2 ? allLink("Saved music", beds.length) : "");
}

/* The kinds of loop as three tiles — `LoopFormat.tsx` `KindChoices`. */
const DRILL = ["classic", "alternating", "echo", "review"];
const VARIANTS = { classic: "Pause to recall", alternating: "Straight through", echo: "Say it back", review: "Meaning first" };
function loopKinds() {
  const kinds = [];
  for (const f of LOOP_SCHEMA.formats) {
    if (DRILL.includes(f.id)) {
      let drill = kinds.find((k) => k.id === "drill");
      if (!drill) kinds.push(drill = { id: "drill", label: "Drill", icon: MAKE_ICON.drill, formats: [] });
      drill.formats.push(f);
    } else kinds.push({ id: f.id, label: f.label, icon: { "radio-lesson": MAKE_ICON.mic, story: MAKE_ICON.tale }[f.id] || ICON.note, formats: [f] });
  }
  return kinds;
}
function formatMissing(format) {
  return format.requires.filter((need) =>
    (need === "writer" && !LOOP_SCHEMA.writerAvailable) || (need === "multilingual_voice" && !LOOP_SCHEMA.mixesLanguages));
}
function kindChoices(d) {
  const format = LOOP_SCHEMA.formats.find((f) => f.id === d.format);
  const kinds = loopKinds();
  const kind = kinds.find((k) => k.formats.includes(format));
  const usable = (f) => !formatMissing(f).length || Boolean(f.fallback);
  const variants = kind.formats.filter(usable);
  const missing = formatMissing(format);
  const note = !missing.length ? "" : ` <span class="format-note warn">${format.fallback
    ? `Falls back to ${esc(formatLabel(format.fallback))} here: it needs ${missing.map((n) => NEEDS[n].what).join(" and ")}.`
    : `Needs ${missing.map((n) => NEEDS[n].what).join(" and ")}.`}</span>`;
  const switches = Object.entries(format.switches);
  const summary = [kind.formats.length > 1 ? VARIANTS[format.id] : "",
    ...switches.map(([name, spec]) => { const v = d.switches[name] ?? spec.default; return spec.choices ? `${v}×` : v ? spec.label : ""; })].filter(Boolean).join(" · ");
  return `<div class="kind-choice">
    <div class="kind-tiles" role="radiogroup" aria-label="Kind of loop">${kinds.map((k) => {
      const ok = k.formats.some(usable);
      return `<button type="button" role="radio" data-kind="${k.id}" aria-checked="${k === kind}" class="kind-tile${k === kind ? " on" : ""}"${ok ? "" : " disabled"}>${k.icon}<span class="kind-text"><span class="kind-name">${esc(k.label)}</span>${ok ? "" : `<span class="kind-needs">Needs ${formatMissing(k.formats[0]).map((n) => NEEDS[n].what).join(" and ")}</span>`}</span></button>`;
    }).join("")}</div>
    <p class="kind-about">${esc(format.description)}${note}</p>
    ${variants.length > 1 || switches.length ? `<details class="kind-options"${d.optionsOpen ? " open" : ""}><summary><span>Options</span><span class="kind-summary">${esc(summary)}</span></summary>
      <div class="format-switches">
        ${variants.length > 1 ? `<div class="format-switch"><span>${esc(kind.label)}</span><span class="seg" role="radiogroup" aria-label="Kind of drill">${variants.map((f) =>
          `<button type="button" role="radio" data-format="${f.id}" aria-checked="${f === format}" class="${f === format ? "on" : ""}">${esc(VARIANTS[f.id] || f.label)}</button>`).join("")}</span></div>` : ""}
        ${switches.map(([name, spec]) => spec.choices
          ? `<div class="format-switch"><span>${esc(spec.label)}</span><span class="seg" role="radiogroup" aria-label="${esc(spec.label)}">${spec.choices.map((c) =>
            `<button type="button" role="radio" data-switch="${name}" data-value="${c}" aria-checked="${(d.switches[name] ?? spec.default) === c}" class="${(d.switches[name] ?? spec.default) === c ? "on" : ""}">${esc(c)}</button>`).join("")}</span></div>`
          : `<label class="format-switch"><input type="checkbox" data-toggle="${name}"${(d.switches[name] ?? spec.default) ? " checked" : ""}><span>${esc(spec.label)}</span></label>`).join("")}
      </div></details>` : ""}
  </div>`;
}

const makeSection = (label, body, aside = "", note = "") => `<section class="make-section" aria-label="${esc(label)}"><div class="make-label"><span>${esc(label)}${note ? `<span class="make-note"> · ${esc(note)}</span>` : ""}</span>${aside}</div>${body}</section>`;

/* One make dialog, drawn again from its state on every change, as the application re-renders. */
function openMakeDialog(kind, from = "scope") {
  const rule = MAKE[kind];
  const d = {
    choice: from === "selection" && picked().length ? "selection" : "random", count: rule.initial, seed: Date.now() % 100000,
    passed: new Set(), ids: [], browsing: null, format: state.loopFormat || "classic", switches: {}, optionsOpen: false,
    music: kind === "music" ? loopOf(state.loopOpen).styleId : state.loopMusic || "surprise", storyKind: "auto", style: "auto", guidance: "", parts: state.storyParts || 4
  };
  const node = el(`<div class="modal-backdrop"><section class="settings make-dialog" role="dialog" aria-modal="true" tabindex="-1"></section></div>`);
  document.body.appendChild(node);
  const frame = $(".make-dialog", node);
  const kinds = () => [{ id: "auto", label: "Surprise me", art: iconArt(MAKE_ICON.dice) },
    ...STORY_TYPES.map((t) => ({ id: t.id, label: t.label, art: art("kinds", t.id, t.label, t.emoji) }))];
  /* One order whatever the kind; what To suit the story picks from is named under it. */
  const suits = () => {
    const type = STORY_TYPES.find((t) => t.id === d.storyKind);
    if (!type) return "A style to suit whichever kind is written";
    const names = type.styles.map((id) => STORY_STYLES.find((st) => st.id === id)?.label).filter(Boolean);
    return `For ${type.label}: ${names.slice(0, 3).join(", ")}${names.length > 3 ? ` and ${names.length - 3} more` : ""}`;
  };
  const pictures = () => [{ id: "auto", label: "To suit the story", about: suits(), art: iconArt(MAKE_ICON.picture) },
    ...STORY_STYLES.map((st) => ({ id: st.id, label: st.label, art: art("styles", st.id, st.label) }))];
  /* What New music offers leaves out the piece the loop is already playing. */
  const beds = () => {
    if (kind !== "music") return BEDS;
    const loop = loopOf(state.loopOpen);
    return BEDS.filter((bed) => !(bed.styleId === loop.styleId && bed.seed === loop.seed));
  };
  const catalogues = () => kind !== "story"
    ? { "Music style": [musicTiles(), "music"] }
    : { "Kind of story": [kinds(), "storyKind"], "Picture style": [pictures(), "style"] };
  // Each carousel's Embla and how to steer it, so a tap, an arrow or a key glides the row.
  const rows = {};
  const strip = (name, idle) => {
    const [choices, key] = catalogues()[name];
    const action = name === "Music style" ? (c) => (c.id === "surprise" ? "" : musicPlay(`style:${c.id}`, c.label)) : null;
    return makeSection(name, carousel(name, centred(choices), d[key], idle, action), allLink(name, choices.length),
      name === "Music style" ? "composed new for each loop" : "");
  };
  const paint = () => {
    const cats = catalogues();
    for (const one of Object.values(rows)) one.embla.destroy();
    for (const name of Object.keys(rows)) delete rows[name];
    const body = d.browsing === "Saved music" ? savedCards(beds(), d.music)
      : d.browsing ? choiceGrid(d.browsing, cats[d.browsing][0], d[cats[d.browsing][1]])
      : kind === "music" ? savedMusic(d, beds()) + strip("Music style", "Saved music chosen above")
      : makeSection("Words", wordPicker(kind, d)) + (kind === "loop"
        ? makeSection("Kind of loop", kindChoices(d)) + savedMusic(d) + strip("Music style", "Saved music chosen above")
        : makeSection("Parts", `<div class="word-count"><span class="seg word-count-seg story-parts" role="radiogroup" aria-label="How many parts">${[4, 5, 6].map((n) =>
            `<button type="button" role="radio" data-parts="${n}" aria-checked="${n === d.parts}" class="${n === d.parts ? "on" : ""}">${n}</button>`).join("")}</span><span class="word-tally"><output>${d.parts} parts</output><small class="word-pool">a picture each</small></span></div>`)
          + strip("Kind of story") + strip("Picture style")
          + `<textarea class="make-guidance" aria-label="Anything else? (optional)" rows="${d.guidance ? 3 : 1}" maxlength="1000" placeholder="Anything else? Set it on a night train, tell it from the dog’s side…">${esc(d.guidance)}</textarea>`);
    frame.innerHTML = `<header>${d.browsing ? `<button type="button" class="make-back" data-back aria-label="Back to ${rule.title}">${ICON.back}</button>` : ""}
        <h2>${esc(d.browsing || rule.title)}</h2><button class="close" aria-label="Close">×</button></header>
      <div class="make-body">${body}</div>
      <footer class="make-footer"><button class="tb-btn primary make-go"${d.ids.length || kind === "music" ? "" : " disabled"}>${rule.label}${kind === "music" ? "" : `<span class="make-go-count"> · ${wordsCount(d.ids.length)}</span>`}</button></footer>`;
    for (const row of frame.querySelectorAll(".carousel-row")) placeRow(row);
  };
  /* Each carousel: opened on its choice, sized as it moves. Whatever a finger, a wheel or the momentum
     after them brings to the middle is chosen as it passes, in place; a tap, an arrow or a key glides
     the row to its choice. Once the row settles the dialog is drawn again from what was chosen. */
  const placeRow = (row) => {
    const name = row.dataset.row;
    const [choices, key] = catalogues()[name];
    const order = centred(choices);
    const at = order.findIndex((c) => c.id === d[key]);
    const embla = EmblaCarousel(row, { align: "center", containScroll: false, skipSnaps: true, duration: 22,
      startIndex: at >= 0 ? at : Math.floor((order.length - 1) / 2),
      watchDrag: (_, ev) => !ev.target.closest(".carousel-action") }, [EmblaCarouselWheelGestures()]);
    let moved = false, steering = false;
    const mark = (i) => {
      const c = order[i];
      if (!c || c.id === d[key]) return;
      d[key] = c.id;
      embla.slideNodes().forEach((slide, j) => {
        slide.classList.toggle("on", j === i);
        slide.querySelector("button").setAttribute("aria-checked", String(j === i));
      });
      const box = row.closest(".carousel");
      box.querySelector(".carousel-caption").innerHTML = `<strong>${esc(c.label)}</strong>${c.about ? `<span>${esc(c.about)}</span>` : ""}`;
      box.querySelector(".carousel-step.prev").hidden = i <= 0;
      box.querySelector(".carousel-step.next").hidden = i >= order.length - 1;
    };
    const steer = (i) => {
      const to = Math.max(0, Math.min(order.length - 1, i));
      moved = true; steering = true;
      mark(to);
      embla.scrollTo(to);
    };
    embla.on("scroll", () => { const n = paintCarousel(embla); if (moved && !steering) mark(n); });
    /* While a sample plays, the row coming to rest on another style plays that one; on Surprise me, it stops. */
    const follow = (c) => {
      if (name !== "Music style" || !hearing.id?.startsWith("style:") || !c) return;
      if (c.id === "surprise") stopHearing();
      else if (hearing.id !== `style:${c.id}`) hear(`style:${c.id}`);
    };
    embla.on("settle", () => { steering = false; if (moved) { mark(embla.selectedScrollSnap()); paint(); follow(order[embla.selectedScrollSnap()]); } });
    embla.on("pointerDown", () => { moved = true; steering = false; });
    row.addEventListener("wheel", () => { moved = true; steering = false; }, { passive: true });
    row.addEventListener("keydown", (ev) => {
      const now = Math.max(0, order.findIndex((c) => c.id === d[key]));
      const to = { ArrowRight: now + 1, ArrowLeft: now - 1, Home: 0, End: order.length - 1 }[ev.key];
      if (to === undefined) return;
      ev.preventDefault();
      steer(to);
      embla.slideNodes()[Math.max(0, Math.min(order.length - 1, to))].querySelector("button").focus({ preventScroll: true });
    });
    paintCarousel(embla);
    rows[name] = { embla, steer, order, key };
  };
  const shut = () => {
    if (hearing.id) stopHearing();
    for (const one of Object.values(rows)) one.embla.destroy();
    node.remove(); document.removeEventListener("keydown", onKey, true);
  };
  const onKey = (ev) => {
    if (ev.key !== "Escape") return;
    ev.preventDefault(); ev.stopPropagation();
    if (d.browsing) { d.browsing = null; paint(); } else shut();
  };
  document.addEventListener("keydown", onKey, true);
  node.onmousedown = (ev) => { if (ev.target === node) shut(); };
  frame.oninput = (ev) => {
    if (ev.target.matches("[data-count]")) { d.count = Number(ev.target.value); paint(); }
    if (ev.target.matches(".make-guidance")) d.guidance = ev.target.value;
  };
  frame.onchange = (ev) => { if (ev.target.dataset.toggle) { d.switches[ev.target.dataset.toggle] = ev.target.checked; d.optionsOpen = true; paint(); } };
  frame.onclick = (ev) => {
    const t = ev.target.closest("button, [data-choice] button, summary");
    if (!t) return;
    if (t.matches("summary")) { d.optionsOpen = !t.parentElement.open; return; }
    if (t.matches(".close")) return shut();
    if (t.matches("[data-back]")) { d.browsing = null; return paint(); }
    if (t.matches(".make-go") && kind === "music") {
      shut(); state.remaking = state.loopOpen; render();
      return toast("Making new music — it takes a few minutes (prototype only)");
    }
    if (t.matches(".make-go")) { if (kind === "loop") state.loopMusic = d.music; shut(); return toast(`Asked for a ${kind} from ${wordsCount(d.ids.length)} — prototype only, nothing was made`); }
    if (t.dataset.hear) return hear(t.dataset.hear);
    if (t.dataset.unkeep) {
      const at = BEDS.findIndex((bed) => bed.id === t.dataset.unkeep);
      const [bed] = BEDS.splice(at, 1);
      if (hearing.id === `bed:${bed.id}`) stopHearing();
      if (d.music === `bed:${bed.id}`) d.music = "surprise";
      paint();
      return toast("Removed from saved music", { label: "Undo", run: () => { BEDS.splice(at, 0, bed); paint(); } });
    }
    if (t.dataset.order) { d.choice = t.dataset.order; d.passed = new Set(); return paint(); }
    if (t.dataset.swap) { d.passed.add(t.dataset.swap); return paint(); }
    if (t.matches("[data-redraw]")) { d.ids.forEach((id) => d.passed.add(id)); return paint(); }
    if (t.dataset.parts) { d.parts = state.storyParts = Number(t.dataset.parts); return paint(); }
    if (t.dataset.countTo) { d.count = Number(t.dataset.countTo); return paint(); }
    if (t.dataset.kind) { const k = loopKinds().find((x) => x.id === t.dataset.kind); d.format = k.formats[0].id; d.switches = {}; state.loopFormat = d.format; return paint(); }
    if (t.dataset.format) { d.format = t.dataset.format; state.loopFormat = d.format; d.optionsOpen = true; return paint(); }
    if (t.dataset.switch) { d.switches[t.dataset.switch] = t.dataset.value; d.optionsOpen = true; return paint(); }
    if (t.dataset.all) { d.browsing = t.dataset.all; return paint(); }
    if (t.dataset.step) {
      const one = rows[t.dataset.strip];
      const at = one.order.findIndex((c) => c.id === d[one.key]);
      return one.steer((at >= 0 ? at : one.embla.selectedScrollSnap()) + Number(t.dataset.step));
    }
    const tile = t.closest("[data-choice]");
    if (tile && tile.closest(".carousel-track")) {
      const one = rows[tile.closest("[data-strip]").dataset.strip];
      return one.steer(one.order.findIndex((c) => c.id === tile.dataset.choice));
    }
    if (tile) {
      const strip = tile.closest("[data-strip]").dataset.strip;
      if (tile.dataset.choice.startsWith("bed:") && hearing.id?.startsWith("style:")) stopHearing();
      d[catalogues()[strip][1]] = tile.dataset.choice;
      d.browsing = null;
      return paint();
    }
  };
  paint();
  frame.focus();
}
const openLoopDialog = (from = "scope") => openMakeDialog("loop", from);
const openStoryDialog = (from = "scope") => openMakeDialog("story", from);
const openMusicDialog = () => openMakeDialog("music");

/* ── wiring ──
   Delegated from the pane, the bar and the top bar, so a re-render never leaves a dead handler. */
function wireLoops() {
  const seek = $("#seek");
  if (seek) {
    const to = (ev) => {
      const loop = loopOf(player.loopId);
      const box = seek.getBoundingClientRect();
      const x = (ev.touches ? ev.touches[0].clientX : ev.clientX) - box.left;
      loopSeek((Math.max(0, Math.min(1, x / box.width))) * loop.durationSeconds);
    };
    const move = (ev) => { ev.preventDefault(); to(ev); };
    const up = () => {
      player.scrubbing = false;
      removeEventListener("pointermove", move); removeEventListener("pointerup", up);
    };
    seek.onpointerdown = (ev) => {
      player.scrubbing = true; to(ev);
      addEventListener("pointermove", move); addEventListener("pointerup", up);
    };
    seek.onkeydown = (ev) => {
      if (ev.key === "ArrowRight") loopSeek(player.at + 5);
      else if (ev.key === "ArrowLeft") loopSeek(player.at - 5);
    };
  }
  paintLoops();
}

function openLoops() {
  clearQuery();
  state.loops = true; state.stories = false; state.map = false; state.openId = null; state.openExt = null; state.add = false;
  render();
}

/* Opening or leaving a surface starts its search afresh: the box searches words in one place and the
   words in loops or stories in the other, and a query carried across would mean something else. */
function clearQuery() {
  state.query = "";
  $("#q").value = "";
  $("#search").classList.remove("searching");
}

$("#main").addEventListener("click", (ev) => {
  const madeSort = ev.target.closest("[data-made-sort]");
  if (madeSort) {
    const [kind, sort] = madeSort.dataset.madeSort.split(":");
    state.madeSort[kind] = sort;
    render();
    return;
  }
  const archFold = ev.target.closest("[data-arch-fold]");
  if (archFold) {
    const kind = archFold.dataset.archFold;
    archOpen[kind] = !archOpen[kind];
    try { localStorage.setItem(kind === "loop" ? "acervo-loops-archive-open" : "acervo-stories-archive-open", archOpen[kind] ? "on" : "off"); } catch { /* a preference */ }
    render();
    return;
  }
  const madeStar = ev.target.closest("[data-made-star]");
  if (madeStar) {
    const [kind, id] = madeStar.dataset.madeStar.split(":");
    const one = kind === "loop" ? loopOf(id) : storyOf(id);
    one.starred = !one.starred;
    state.rowMenu = null;
    render();
    toast(one.starred ? "Starred — it leads the list" : "Unstarred");
    return;
  }
  const madeArchive = ev.target.closest("[data-made-archive]");
  if (madeArchive) {
    const [kind, id] = madeArchive.dataset.madeArchive.split(":");
    const one = kind === "loop" ? loopOf(id) : storyOf(id);
    const flip = () => { one.archived = !one.archived; render(); };
    state.rowMenu = null;
    flip();
    toast(one.archived ? "Archived — it waits at the foot of the list" : "Unarchived", { label: "Undo", run: flip });
    return;
  }
  /* The reader's footer. Before anything is loaded, Previous and Next only turn the page. */
  if (ev.target.closest("#storyPlay")) {
    const open = state.storyOpen;
    if (reader.storyId === open) { reader.playing ? storyPause() : storyResume(); }
    else storyPlay(open, Math.min(state.storyAt, partsOf(open).length - 1));
    return;
  }
  const spStep = ev.target.closest("[data-sp-step]");
  if (spStep) {
    const by = Number(spStep.dataset.spStep);
    if (reader.storyId === state.storyOpen) storyStep(by); else goStory(state.storyAt + by);
    return;
  }
  const spSwitch = ev.target.closest("[data-sp-switch]");
  if (spSwitch) {
    const key = spSwitch.dataset.spSwitch;
    reader[key] = !reader[key];
    spSwitch.classList.toggle("on", reader[key]);
    spSwitch.setAttribute("aria-pressed", String(reader[key]));
    return;
  }
  const spPart = ev.target.closest("[data-sp-part]");
  if (spPart) {
    const at = Number(spPart.dataset.spPart);
    if (reader.storyId === state.storyOpen && reader.playing) storyPlay(state.storyOpen, at); else goStory(at);
    return;
  }
  /* A tap on a passage, anywhere but on a word (the look-up has those first), reads from it. */
  const passage = ev.target.closest(".story-seg[data-passage]");
  if (passage) { storyPlay(state.storyOpen, Number(passage.dataset.part), Number(passage.dataset.passage)); return; }
  const row = ev.target.closest(".lyric-row");
  if (row) { loopSeek(Number(row.dataset.seek)); if (!player.playing) loopPlay(); return; }
  const step = ev.target.closest("[data-step]");
  if (step) { loopStep(Number(step.dataset.step)); return; }
  const flip = ev.target.closest("[data-switch]");
  if (flip) {
    player[flip.dataset.switch] = !player[flip.dataset.switch];
    flip.classList.toggle("on", player[flip.dataset.switch]);
    flip.setAttribute("aria-pressed", String(player[flip.dataset.switch]));
    return;
  }
  if (ev.target.closest("#playPause")) { player.playing ? loopPause() : loopPlay(); return; }
  if (ev.target.closest("#bedName")) { openMusicDialog(); return; }
  if (ev.target.closest("#bedStar")) {
    const loop = loopOf(state.loopOpen);
    const kept = bedOfLoop(loop);
    if (kept) BEDS.splice(BEDS.indexOf(kept), 1);
    else BEDS.unshift({ id: `bd${Date.now()}`, styleId: loop.styleId, seed: loop.seed, sourceLoopId: loop.id, createdAt: "2026-09-23" });
    toast(kept ? "No longer a favourite" : "Kept — offered next time you make a loop");
    render();
    return;
  }
  const open = ev.target.closest("[data-loop]");
  if (open) {
    state.loopOpen = open.dataset.loop;
    if (open.dataset.loop !== player.loopId) loopLoad(open.dataset.loop, { play: true });
    else if (!player.playing) loopPlay();
    render();
    return;
  }
  const drop = ev.target.closest("[data-loop-delete]");
  if (drop) {
    const id = drop.dataset.loopDelete;
    if (listening === "loop" && player.loopId === id) stopNow();
    const items = new Set(LOOP_ITEMS.filter((row) => row.loopId === id).map((row) => row.id));
    LOOPS.splice(LOOPS.findIndex((row) => row.id === id), 1);
    for (let index = LOOP_ITEMS.length - 1; index >= 0; index -= 1) {
      if (items.has(LOOP_ITEMS[index].id)) LOOP_ITEMS.splice(index, 1);
    }
    state.rowMenu = null;
    if (state.loopOpen === id) state.loopOpen = null;
    render();
    return;
  }
  const dropStory = ev.target.closest("[data-story-delete]");
  if (dropStory) {
    const id = dropStory.dataset.storyDelete;
    if (listening === "story" && reader.storyId === id) stopNow();
    STORIES.splice(STORIES.findIndex((row) => row.id === id), 1);
    state.rowMenu = null;
    render();
    toast("Deleted everywhere \u2014 the pictures are gone too");
    return;
  }
  /* A word's row actions. Selecting re-renders the list, which also puts a swiped row back where it
     was, so the mark it now wears is the first thing seen. */
  const pick = ev.target.closest("[data-pick]");
  if (pick) { state.rowMenu = null; togglePick(pick.dataset.pick); return; }
  const asideWord = ev.target.closest("[data-word-aside]");
  if (asideWord) { setAside([asideWord.dataset.wordAside], true); return; }
  const backWord = ev.target.closest("[data-word-back]");
  if (backWord) { setAside([backWord.dataset.wordBack], false); return; }
  if (ev.target.closest("#asideFold")) {
    asideOpen = !asideOpen;
    try { localStorage.setItem("acervo-list-aside-open", asideOpen ? "on" : "off"); } catch { /* a preference */ }
    render();
    return;
  }
  const dropWord = ev.target.closest("[data-word-delete]");
  if (dropWord) {
    const id = dropWord.dataset.wordDelete;
    LEXEMES.splice(LEXEMES.findIndex((row) => row.id === id), 1);
    Object.keys(picks).forEach((vocab) => { picks[vocab] = picks[vocab].filter((key) => key !== id); });
    state.rowMenu = null;
    render();
    toast("Deleted everywhere \u2014 the entry is kept as a tombstone");
    return;
  }
  if (ev.target.closest("#loopBack")) { state.loopOpen = null; render(); return; }
  if (ev.target.closest("#loopsClose")) { clearQuery(); state.loops = false; state.loopOpen = null; render(); }
  if (ev.target.closest("#storiesClose")) { clearQuery(); state.stories = false; state.storyOpen = null; render(); return; }
  if (ev.target.closest("#storyBack")) { state.storyOpen = null; state.storyAt = 0; render(); return; }
  const storyStep = ev.target.closest("[data-story-step]");
  if (storyStep) { goStory(state.storyAt + Number(storyStep.dataset.storyStep)); return; }
  const reveal = ev.target.closest("[data-reveal]");
  if (reveal) { state.storyShown[reveal.dataset.reveal] = true; render(); return; }
  const hide = ev.target.closest("[data-hide]");
  if (hide) { delete state.storyShown[hide.dataset.hide]; render(); return; }
  const storyRowEl = ev.target.closest("[data-story]");
  if (storyRowEl) {
    const id = storyRowEl.dataset.story;
    if (partsOf(id).length) {
      if (reader.storyId !== id) reader.counted = reader.counted === id ? null : reader.counted;
      state.storyOpen = id;
      state.storyAt = reader.storyId === id ? reader.part : 0;
      render();
    }
    return;
  }
  if (state.rowMenu) { state.rowMenu = null; render(); }
});

/* A right-click on any row with actions — a word, a loop or a story — opens its menu under the
   pointer. The list is `#pane` and the surfaces are `#composer`; both are inside `#main`. */
$("#main").addEventListener("contextmenu", (ev) => {
  const item = ev.target.closest("[data-row-menu]");
  if (!item) return;
  ev.preventDefault();
  const box = item.getBoundingClientRect();
  state.rowMenu = item.dataset.rowMenu;
  state.rowMenuAt = { x: ev.clientX - box.left, y: ev.clientY - box.top };
  render();
});

function wireLoopControls(root) {
  root.addEventListener("click", (ev) => {
    const hit = (sel) => ev.target.closest(sel);
    if (hit("#barPlay, #chipPlay, #railPlay")) { toggleNow(); return; }
    if (hit("#barNext, #railNext")) { nextNow(); return; }
    /* Stops it and forgets it as the one playing; the loop or story itself is untouched. */
    if (hit("#barClose")) { stopNow(); render(); return; }
    if (hit("#openStories")) { openStories(); return; }
    if (hit("#openMap")) { openMap(); return; }
    if (hit("#openLoops")) { state.loopOpen = null; openLoops(); return; }
    if (hit("#barOpen, #chipOpen, #railOpen")) openNow();
  });
}
wireLoopControls($("#loopbar"));
wireLoopControls($("#loopChip"));
wireLoopControls($("#rail"));

/* ── render ──────────────────────────────────────────────────────────── */

function render() {
  // The sheet belongs to the text it was opened over, and that text is about to be drawn again.
  forgetLook();
  /* Reading a word on a phone or tablet does not need the topic strip, and it cost a whole row. A
     loop does not need it either: a topic files a *word*, and nothing on that surface is filed. */
  $("#main").classList.remove("cards-on");
  renderRail();
  renderLangButton();
  const main = $("#pane");
  const x = state.openId ? LEXEMES.find((y) => y.id === state.openId) : null;

  // A composer owns the height and scrolls itself, so the region around it must not also scroll.
  // The loops surface is one of those: its controls are a footer that must not drift.
  const composing = state.add || state.loops || state.stories || state.map || Boolean(x && state.mode === "edit");
  $("#main").classList.toggle("composing", composing);
  /* The loops bar is a row of `.app`, so `.app` is what carries whether it is wanted: over the list
     and nowhere else. `.main` keeps its own `composing` because it is the thing that stops scrolling. */
  $(".app").classList.toggle("composing", composing);
  // Not `&& !composing`: the loops surface *is* a composing surface — it owns its height so its
  // controls cannot drift — and excluding it here left the rail on screen behind the player.
  $(".app").classList.toggle("loops-open", state.loops || state.stories || state.map);
  $(".app").classList.toggle("adding", Boolean(state.add));
  // The map's own row is the top one: search, Add and sync are one Back away, and on a map the height
  // they took is worth more than they are.
  $(".app").classList.toggle("map-open", state.map);
  $(".app").classList.toggle("article-open", Boolean((state.openId || state.openExt) && !state.add));
  $(".app").classList.toggle("now-loaded", nowLoaded());
  $(".app").classList.toggle("own-player", nowLoaded() && nowOwnOpen());
  $("#q").placeholder = state.loops ? "Search your loops…" : state.stories ? "Search your stories…" : "Search your words…";
  /* Add makes what the surface holds: a word on the list, a loop on Loops, a story on Stories. */
  const making = state.loops ? "Make a loop" : state.stories ? "Make a story" : "Add";
  $("#addBtn .wide-only").textContent = making;
  $("#addBtn").setAttribute("aria-label", making === "Add" ? "Add a word" : making);
  $("#loopbar").innerHTML = renderLoopBar();
  $("#loopChip").innerHTML = renderLoopChip();
  paintSelBar();
  paintLoops();
  $("#paneWrap").style.display = composing ? "none" : "";
  $("#composer").style.display = composing ? "" : "none";
  if (!state.map) teardownMap();
  if (state.map) {
    // A surface of its own, as Loops and Stories are: it replaces the list and owns the height.
    renderMap();
    document.title = "Map — Acervo";
    return;
  }
  if (state.stories) {
    // Its own surface for the reason the loops one is: a thing you go to, needing the whole column.
    $("#composer").innerHTML = renderStories();
    fitStoryWords();
    wireStories();
    document.title = "Stories — Acervo";
    return;
  }
  if (state.loops) {
    // Its own surface rather than a sheet over the list: a player is a place you go to, and the
    // words it shows need the whole column.
    $("#composer").innerHTML = renderLoops();
    wireLoops();
    document.title = "Loops — Acervo";
    return;
  }
  if (state.add) { renderSheet(); document.title = "Add a word — Acervo"; return; }
  if (x && state.mode === "edit") {
    $("#composer").innerHTML = renderEdit(x);
    wireEditor();
    document.title = `${x.headword} — Acervo`;
    return;
  }
  $("#composer").innerHTML = "";

  const ext = state.openExt ? externalOf(state.openExt) : null;
  if (ext) {
    // An external entry replaces the list the way one of yours does, and reads in the same column.
    $("#artBar").style.display = "";
    $("#artBar").innerHTML = `<button class="icon-btn" id="backBtn" aria-label="Back to the list">${ICON.back}</button>`
      + '<span class="label">Other dictionaries</span><span class="spacer"></span>';
    main.innerHTML = renderExternalArticle(ext);
    document.title = `${ext.word} — Acervo`;
    return;
  }

  if (!x) {
    $("#artBar").style.display = "none";
    main.innerHTML = renderList();
  } else {
    // A word still filling in is read on the page, where the reserved slots keep it still.
    const filling = Boolean(fillingOf(x));
    const view = state.mode === "read" ? (filling ? "page" : currentView()) : null;
    const cardsOff = filling ? ' disabled title="Cards open when pictures and clips are ready"' : "";
    $("#artBar").style.display = "";
    $("#artBar").innerHTML = `
      <button class="icon-btn" id="backBtn" aria-label="Back to the list">${ICON.back}</button>
      <span class="label art-where">${esc(state.topic === "all" ? "All words" : state.topic === "inbox" ? "Inbox" : topicOf(state.topic).name)}</span>
      ${view === "cards" ? `<div class="art-title"><span class="art-title-word" data-length="${x.headword.length > 24 ? "long" : x.headword.length > 14 ? "mid" : "short"}">${esc(x.headword)}</span>${say(x.headword, "always head")}</div>` : ""}
      <span class="spacer"></span>
      <div class="seg art-views">
        <button data-view="page" class="${view === "page" ? "on" : ""}">Page</button>
        <button data-view="cards" class="${view === "cards" ? "on" : ""}"${cardsOff}>Cards</button>
        <button data-mode="yaml" class="${state.mode === "yaml" ? "on" : ""}">YAML</button>
      </div>
      ${state.mode === "yaml" ? `<button class="icon-btn" id="editBtn" aria-label="Edit as YAML" title="Edit as YAML">${ICON.pencil}</button>` : ""}
      ${x.status === "inbox" ? `<button class="icon-btn art-file" id="fileBtn" aria-label="File it" title="File it \u2014 out of the Inbox">${ICON.file}</button>` : ""}
      <button class="icon-btn art-pick${isPicked(x.id) ? " on" : ""}" id="pickBtn" aria-pressed="${isPicked(x.id)}"
        aria-label="${isPicked(x.id) ? "Remove from selection" : "Add to selection"}" title="${isPicked(x.id) ? "In your selection \u2014 remove it" : "Add to selection"}">${isPicked(x.id) ? ICON.selected : ICON.select}</button>
      <!-- Set aside and Delete live in the menu at every width; a phone folds the views, File it and
           the selection in too. -->
      <div class="art-more">
        <button class="icon-btn" id="moreBtn" aria-label="Article menu">${ICON.more}</button>
        <div class="menu" id="articleMenu">
          <button data-view="page" class="phone-only${view === "page" ? " on" : ""}">Page</button>
          <button data-view="cards" class="phone-only${view === "cards" ? " on" : ""}"${cardsOff}>Cards</button>
          <button data-mode="yaml" class="phone-only${state.mode === "yaml" ? " on" : ""}">YAML</button>
          <div class="menu-sep phone-only"></div>
          ${x.status === "inbox" ? '<button id="fileBtn2" class="phone-only">File it</button>' : ""}
          <button id="pickBtn2" class="phone-only">${isPicked(x.id) ? "Remove from selection" : "Add to selection"}</button>
          ${x.status === "aside" ? '<button id="backBtn2">Bring it back</button>' : '<button id="asideBtn2">Set it aside</button>'}
          <div class="menu-sep"></div>
          <button id="delBtn2" class="danger">Delete this word</button>
        </div>
      </div>`;
    $("#artBar").classList.toggle("carding", view === "cards");
    // Editing is a composer above, so only reading and the read-only projection get here.
    main.innerHTML = view === "cards" ? renderCards(x)
      : view === "page" ? renderArticle(x) : renderYaml(x);
    // The conversation belongs to Page: an edit that reorders senses needs every sense in view.
    $("#askSlot").innerHTML = view === "page" ? renderAsk(x) : "";
    $("#main").classList.toggle("cards-on", view === "cards");
    // At its largest the conversation takes the pane: the article is not drawn, rather than left as
    // a one-line strip above the sheet.
    $("#paneWrap").classList.toggle("ask-only", state.ask === "full" && view === "page");
    if (view === "cards") wireCards();
  }
  document.title = x ? `${x.headword} — Acervo` : "Acervo";
}

/* ── wiring ──────────────────────────────────────────────────────────── */

function wireEditor() {
  const area = wireSurface("edit");
  $("#closeEdit").onclick = () => { state.mode = "read"; render(); };
  $("#cancelEdit").onclick = () => { state.mode = "read"; render(); };
  $("#saveEdit").onclick = () => {
    const ok = showValidation("#validation", validate(area.value));
    if (ok) { toast("Saved — prototype only, nothing was written"); state.mode = "read"; setTimeout(render, 250); }
  };
}

function wireSheet() {
  $("#composer").querySelectorAll("[data-tab]").forEach((b) => { b.onclick = () => { addTab = b.dataset.tab; renderSheet(); }; });
  const close = () => closeSheet();
  const c1 = $("#closeSheet"), c2 = $("#closeSheet2");
  if (c1) c1.onclick = close;
  if (c2) c2.onclick = close;
  const sw = $("#switchYaml"); if (sw) sw.onclick = () => { addTab = "yaml"; renderSheet(); };
  const pb = $("#processBtn");
  // The real app calls the capture route and lands on the rendered proposal. Here there is nothing
  // to call, so a canned entry stands in for one — the point being the surface, not the generation.
  const land = (vocab) => {
    captureWhich = null;
    addDraft = LEXEMES[0];
    addTab = "article";
    renderSheet();
    toast(`Generation is not wired up in this prototype — a stand-in entry, for ${shownName(vocab)}`);
  };
  if (pb) pb.onclick = () => {
    const word = LEXEMES[0].language, here = vocabOf(state.vocab);
    const fits = VOCABULARIES.filter((v) => v.code === word);
    if (here.code === word || fits.length === 1) { land(here.code === word ? here : fits[0]); return; }
    captureWhich = fits;
    renderSheet();
  };
  $("#composer").querySelectorAll("[data-which]").forEach((b) => { b.onclick = () => land(vocabOf(b.dataset.which)); });
  const sd = $("#saveDraft");
  if (sd) sd.onclick = () => { toast("Saved to Inbox — prototype only"); setTimeout(closeSheet, 500); };
  const read = () => { photoStage = "read"; renderSheet(); };
  if ($("#photoTake")) $("#photoTake").onclick = () => { read(); toast("The camera is not wired up in this prototype — showing a photo"); };
  if ($("#photoChoose")) $("#photoChoose").onclick = () => { photoStage = "screenshot"; renderSheet(); };
  const square = $("#photoSquare");
  if (square) {
    const measure = () => {
      const tall = square.scrollHeight > square.clientHeight + 2;
      $("#photoWindow").classList.toggle("more-above", tall && square.scrollTop > 2);
      $("#photoWindow").classList.toggle("more-below", tall && square.scrollTop + square.clientHeight < square.scrollHeight - 2);
      if (square.scrollTop > 2) $("#photoHint")?.remove();
    };
    square.onscroll = measure;
    square.querySelector("img").onload = measure;
    measure();
  }
  if ($("#photoAnother")) $("#photoAnother").onclick = () => { photoStage = "idle"; renderSheet(); };
  if ($("#photoKeep")) $("#photoKeep").onchange = (event) => { photoKeep = event.target.checked; };
  $("#composer").querySelectorAll("[data-photo-source]").forEach((b) => {
    b.onclick = () => { photoSource = b.dataset.photoSource; renderSheet(); };
  });
  if ($("#photoAdd")) $("#photoAdd").onclick = () => {
    addDraft = LEXEMES[0];
    addTab = "article";
    renderSheet();
    toast("Generation is not wired up in this prototype — showing a stand-in entry");
  };
  if ($("#newArea")) {
    const na = wireSurface("new");
    $("#saveNew").onclick = () => {
      if (showValidation("#newValidation", validate(na.value))) { toast("Saved to Inbox — prototype only"); setTimeout(closeSheet, 500); }
    };
  }
}

document.addEventListener("focusin", (ev) => {
  // Focusing the composer opens the sheet to the half detent, which is where a phone starts.
  if (ev.target.closest(".ask-input") && state.ask === "dock") { state.ask = "open"; render(); }
});

document.addEventListener("click", (ev) => {
  const t = ev.target;
  const hit = (sel) => t.closest(sel);

  const fold = hit(".sec-toggle");
  if (fold) {
    const sec = fold.closest(".sec");
    const shut = !sec.classList.contains("folded");
    sec.classList.toggle("folded", shut);
    fold.setAttribute("aria-expanded", String(!shut));
    folded.set(sec.dataset.fold, shut);
    return;
  }
  const viewBtn = hit("[data-view]");
  if (viewBtn) { state.mode = "read"; state.view = viewBtn.dataset.view; render(); $("#main").scrollTop = 0; return; }
  const goBtn = hit("[data-go]");
  if (goBtn) { goCard(Number(goBtn.dataset.go)); return; }
  const stepBtn = hit("[data-step]");
  if (stepBtn) { goCard(state.card + Number(stepBtn.dataset.step)); return; }
  const kept = hit("[data-photo]");
  if (kept) { openPhotoViewer(kept.dataset.photo); return; }
  if (hit("#photoViewerClose") || (t.id === "photoViewerBackdrop")) { $("#photoViewerBackdrop")?.remove(); return; }
  if (hit("[data-picture]")) { toast("The picture dialog is out of scope for this spike"); return; }

  if (hit("[data-map-open]")) { openMap(); return; }
  const surface = hit("[data-surface]");
  if (surface) { if (surface.dataset.surface === "loops") { state.loopOpen = null; openLoops(); } else { state.storyOpen = null; openStories(); } return; }
  const topicBtn = hit("[data-topic]");
  if (topicBtn) { state.map = false; state.mapReturn = false; state.topic = topicBtn.dataset.topic; state.openId = null; state.query = ""; $("#q").value = ""; $("#search").classList.remove("searching"); render(); return; }

  const sortBtn = hit("[data-sort]");
  if (sortBtn) { state.sort = sortBtn.dataset.sort; render(); return; }

  const openBtn = hit("[data-open]");
  if (openBtn) { state.openId = openBtn.dataset.open; state.openExt = null; state.mode = "read"; state.card = 0; render(); $("#main").scrollTop = 0; return; }

  const extBtn = hit("[data-ext]");
  if (extBtn) { state.openExt = extBtn.dataset.ext; state.openId = null; render(); $("#main").scrollTop = 0; return; }

  /* The dock's three detents, so the design can actually be looked at at each of them. Focusing
     the composer opens it, the grabber steps it, and the close button returns it to a bar — the
     same transitions `AskDock.tsx` makes. Nothing here talks to a server. */
  if (hit(".ask-grab")) { state.ask = state.ask === "full" ? "open" : "full"; render(); return; }
  if (hit(".ask .icon-btn")) { state.ask = "dock"; render(); return; }
  if (hit(".ask-send")) { toast("One turn of conversation — not wired up in the prototype"); return; }
  if (hit("#discardBtn")) { state.review = false; render(); return; }
  if (hit("#acceptProposal")) { state.review = false; render(); return; }
  if (hit("#saveProposal")) { state.review = false; toast("Saved to the server — not wired up in the prototype"); render(); return; }
  // The card's Review button is what puts the article into the marked state.
  if (hit(".ask-card .tb-btn")) { state.review = true; state.ask = "dock"; render(); $("#main").scrollTop = 0; return; }
  if (hit(".ask-chip")) { state.askFocus = null; render(); return; }
  /* Show this meaning on the map: the map opens flown to it and with it selected, as Find would. The
     prototype's articles and its map are separate fixtures, so a word the map does not hold says so. */
  const showOnMap = hit("[data-map-show]");
  if (showOnMap) {
    const d = mapData();
    const want = fold(showOnMap.dataset.mapShow);
    const order = Number(showOnMap.dataset.mapOrder);
    const found = d ? d.points.findIndex((p) => fold(p.headword) === want && p.order === order) : -1;
    const i = found >= 0 ? found : d ? d.points.findIndex((p) => fold(p.headword) === want) : -1;
    if (i < 0) { toast("This word is not on the prototype's map"); return; }
    state.mapSel = i;
    mapGrown.add(state.vocab);
    openMap();
    meaningMap && meaningMap.select(i, { fly: true });
    return;
  }
  if (hit(".ask-anchor")) {
    const section = t.closest(".sec");
    const number = section ? section.querySelector(".num")?.textContent?.trim() : null;
    state.askFocus = number ? `sense ${Number(number)}` : "this block";
    state.ask = "open";
    render();
    return;
  }

  const jump = hit("[data-jump]");
  if (jump) { const target = document.getElementById(jump.dataset.jump);
              if (target) target.scrollIntoView({ behavior: "smooth", block: "start" }); return; }

  if (hit("#extAdd")) { toast("Builds an entry for this word — not wired up in the prototype"); return; }
  if (hit("#onlineBtn")) { state.onlineDone = true; render(); return; }

  if (hit("#scopeBtn")) { $("#scopeMenu").classList.toggle("open"); return; }
  const scopeItem = hit("[data-scope]");
  if (scopeItem) {
    state.scope[scopeItem.dataset.scope] = scopeItem.checked;
    scopeItem.closest("label").classList.toggle("on", scopeItem.checked);
    $("#scopeBtn").textContent = `yours +${Object.values(state.scope).filter(Boolean).length}`;
    render(); return;
  }
  if (!hit("#scopeMenu")) $("#scopeMenu").classList.remove("open");

  if (hit("#backBtn")) {
    state.openId = null; state.openExt = null;
    // Opened from the map: Back goes back to it, where it was left, with the peek still open.
    if (state.mapReturn) { state.mapReturn = false; state.map = true; }
    backToReading();
    render(); return;
  }

  const modeBtn = hit("[data-mode]");
  if (modeBtn) { state.mode = modeBtn.dataset.mode; render(); return; }

  if (hit("#editBtn")) { state.mode = "edit"; render(); return; }
  if (hit("#moreBtn")) { $("#articleMenu").classList.toggle("open"); return; }
  if (hit("#delBtn2")) { toast("Delete writes a tombstone — not wired up in the prototype"); return; }
  if (hit("#asideBtn2")) { setAside([state.openId], true); return; }
  if (hit("#backBtn2")) { setAside([state.openId], false); return; }
  /* Filing is wired up for real, unlike Delete: it is one field, and what it does to the rail and
     the counts is the whole thing worth looking at. */
  if (hit("#fileBtn") || hit("#fileBtn2")) { fileWords([state.openId]); return; }
  if (hit("#pickBtn") || hit("#pickBtn2")) { togglePick(state.openId); return; }
  if (hit("#fileAllBtn")) { fileWords(visible().rows.map((x) => x.id)); return; }

  if (hit("[data-add-picture]")) { toast("Opens the picture dialog — brief, Draw, or your own picture"); return; }
  if (hit("[data-write]")) { openWriting(LEXEMES.find((x) => x.id === state.openId)); return; }
  /* The IPA guide's panel (ipa.js): the transcription toggles it; ✕, the backdrop and Escape close it. */
  if (hit("[data-ipa-close]")) { closeIpa(); return; }
  if (hit("[data-ipa]")) {
    if (document.getElementById("ipaPanel")) closeIpa();
    else openIpa(LEXEMES.find((x) => x.id === state.openId) || { ipa: hit("[data-ipa]").textContent });
    return;
  }
  if (hit("#ipaPanel")) return;
  const say = hit("[data-say]");
  if (say) {
    say.classList.add("playing");
    setTimeout(() => say.classList.remove("playing"), 1100);
    toast(`${say.dataset.say}`);
    return;
  }
  if (hit("[data-clip]")) { toast("Opens the clip dialog — find another clip there, or remove this one"); return; }
  if (hit("[data-find-clip]")) { toast("Opens the clip dialog on its search"); return; }

  if (hit("#addBtn")) {
    if (state.loops) { openLoopDialog(); return; }
    if (state.stories) { openStoryDialog(); return; }
    openSheet("capture");
    return;
  }

  if (hit("#startClose")) { state.start = null; render(); return; }
  if (hit("#langBtn")) { $("#langMenu").classList.toggle("open"); return; }
  const vocabItem = hit("[data-vocab]");
  if (vocabItem) {
    state.vocab = vocabItem.dataset.vocab; state.topic = "all"; state.openId = null; state.mapSel = -1;
    $("#langMenu").classList.remove("open"); render(); return;
  }
  $("#langMenu").classList.remove("open");
});

$("#q").addEventListener("input", (ev) => {
  /* On the Loops or Stories surface the box searches the words in them, and an open player gives way
     to the list it answers with. Anywhere else it searches your words, as it always has. */
  if (state.loops || state.stories) { state.loopOpen = null; state.storyOpen = null; }
  else state.map = false;
  state.query = ev.target.value;
  state.openId = null;
  state.openExt = null;
  // ⏎ is the only thing that reaches an online source, so typing always puts that back.
  state.onlineDone = false;
  $("#search").classList.toggle("searching", state.query.trim().length > 0);
  
render();
});

document.addEventListener("keydown", (ev) => {
  if ((ev.metaKey || ev.ctrlKey) && ev.key === "k") {
    ev.preventDefault();
    // Search lives in the bar the map hides, so ⌘K leaves the map for it, as it leaves Loops.
    if (state.map) closeMap();
    $("#q").focus(); $("#q").select();
  }
  const typing = ev.target.closest && ev.target.closest("input, textarea, [contenteditable]");
  const reading = state.openId && !state.add && state.mode === "read";
  /* Select all selects the word, not the application around it: copying an article somewhere else
     is worth keeping, and the top bar, the Add button and the dock are not part of it. */
  if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "a" && reading && !typing) {
    ev.preventDefault();
    const target = currentView() === "cards" ? $("#cardsTrack").children[state.card] : $("#pane");
    const range = document.createRange();
    range.selectNodeContents(target);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    return;
  }
  if ((ev.key === "ArrowLeft" || ev.key === "ArrowRight") && state.stories && state.storyOpen && !typing) {
    ev.preventDefault();
    goStory(state.storyAt + (ev.key === "ArrowRight" ? 1 : -1));
    return;
  }
  if ((ev.key === "ArrowLeft" || ev.key === "ArrowRight") && reading && !typing && currentView() === "cards") {
    ev.preventDefault();
    goCard(state.card + (ev.key === "ArrowRight" ? 1 : -1));
    return;
  }
  // Innermost first: leave what you are composing before leaving the entry it belongs to.
  if (ev.key === "Escape") {
    if (look) { closeLook(); return; }
    if (state.rowMenu || state.selList) { state.rowMenu = null; state.selList = false; render(); return; }
    if (state.add) closeSheet();
    else if (state.mode === "edit") { state.mode = "read"; render(); }
    else if (state.openExt) { state.openExt = null; render(); }
    else if (state.openId) {
      state.openId = null;
      if (state.mapReturn) { state.mapReturn = false; state.map = true; }
      backToReading();
      render();
    }
    /* Innermost first here too: put the peek away, then leave the map. */
    else if (state.map && !typing) {
      if (state.mapSel >= 0) { state.mapSel = -1; if (meaningMap) meaningMap.select(-1); paintPeek(); }
      else closeMap();
    }
  }
});

/* ── device preview harness (prototype only) ─────────────────────────── */
function setTheme(mode) {
  if (mode === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = mode;
  $("#themeBtn").textContent = mode === "auto" ? "Theme" : mode === "dark" ? "Dark" : "Light";
  $("#themeBtn").classList.toggle("on", mode !== "auto");
}

function paintSwitches() {
  $("#viewBtn").textContent = `View: ${state.view || "auto"}`;
  $("#viewBtn").classList.toggle("on", Boolean(state.view));
  $("#trBtn").classList.toggle("on", state.sayTranslations);
  $("#layoutBtn").classList.toggle("on", state.loops);
  $("#storyBtn").classList.toggle("on", state.stories);
  $("#speedBtn").textContent = `${player.speed}×`;
  $("#mapBtn").classList.toggle("on", state.map);
  $("#mapStyleBtn").textContent = `Style: ${state.mapStyle}`;
  $("#mapLabelsBtn").textContent = `Labels: ${state.mapLabels}`;
  $("#mapSampleBtn").classList.toggle("on", mapSource() === "sample");
  $("#mapSampleBtn").disabled = !window.MAP_LOCAL;
  $("#speedBtn").classList.toggle("on", player.speed !== 1);
}

$("#harness").addEventListener("click", (ev) => {
  const b = ev.target.closest("button"); if (!b) return;
  if (b.id === "themeBtn") {
    const now = document.documentElement.dataset.theme;
    setTheme(now === "dark" ? "light" : now === "light" ? "auto" : "dark");
    return;
  }
  /* Stand-ins for Settings ▸ default article view, and for listening to translations. */
  if (b.id === "viewBtn") { state.view = state.view === null ? "page" : state.view === "page" ? "cards" : null; }
  else if (b.id === "trBtn") { state.sayTranslations = !state.sayTranslations; }
  else if (b.id === "layoutBtn") { if (state.loops) { state.loops = false; state.loopOpen = null; } else openLoops(); }
  else if (b.id === "storyBtn") { if (state.stories) { state.stories = false; state.storyOpen = null; } else openStories(); }
  /* A word takes twenty-two seconds in a real loop. Watching the reveal at that rate is the right
     test of the *rhythm* and a poor test of everything else, so the clock can be wound on. */
  /* The map's open questions, answered by looking: which of the three looks, and which of the three
     ways of naming a region. Update replays a new layout arriving; Sample forces the committed
     fixture when the owner's real one is present. */
  else if (b.id === "mapBtn") { if (state.map) { closeMap(); paintSwitches(); return; } openMap(); }
  else if (b.id === "mapStyleBtn") {
    state.mapStyle = MAP_STYLES[(MAP_STYLES.indexOf(state.mapStyle) + 1) % MAP_STYLES.length];
    if (meaningMap) meaningMap.setStyle(state.mapStyle);
    paintSwitches(); return;
  }
  else if (b.id === "mapLabelsBtn") {
    state.mapLabels = MAP_LABELS[(MAP_LABELS.indexOf(state.mapLabels) + 1) % MAP_LABELS.length];
    if (meaningMap) meaningMap.setLabels(state.mapLabels);
    paintSwitches(); return;
  }
  else if (b.id === "mapUpdateBtn") { if (!state.map) openMap(); playMapUpdate(); paintSwitches(); return; }
  else if (b.id === "mapSampleBtn") { state.mapSample = !state.mapSample; state.mapSel = -1; delete mapCameras[state.vocab]; mapGrown.delete(state.vocab); }
  else if (b.id === "speedBtn") { player.speed = player.speed === 1 ? 4 : player.speed === 4 ? 12 : 1; }

  else if (b.dataset.frame) {
    document.body.className = b.dataset.frame === "desktop" ? "" : `framed ${b.dataset.frame}`;
    $("#harness").querySelectorAll("button[data-frame]").forEach((x) => x.classList.toggle("on", x === b));
  }
  paintSwitches();
  render();
});

/* ── look a word up ──────────────────────────────────────────────────────
   A tap on a word in the language being learned — in a story, on a loop's card, in an article —
   says what it means in that sentence, in a sheet at the foot of the surface. **The tap moves
   nothing**: a story does not start reading and a loop does not seek, because the owner tapped a
   word to understand it, and whatever the tap used to do is a button on the sheet instead. Anything
   that is not such a word keeps its tap, so a loop's translation line and a card's edge still seek.

   A word you hold is answered from your own words, at once and offline, with the way to its
   article; any other is asked of the server's quick look-up, as a photographed word is, and Add
   files it in the Inbox without leaving what you are reading. Every answer here is a stub. */

/* Where a tap may look up, per surface: text in the language being learned, and nothing else. */
const LOOK_BLOCKS = {
  story: ".story-text",
  loop: ".lyric-source .lyric-said",
  article: "#pane .t, #pane .sense-def"
};

/* What the quick look-up would answer, by the tapped word. The tap is a pointer, not the answer:
   *punto* in "a las ocho en punto" is `en punto`, and *paso* in "con paso firme" is the phrase. */
const LOOK_STUBS = {
  martes: ["el martes", "Tuesday"],
  punto: ["en punto", "sharp, on the dot"],
  perro: ["el perro", "dog"],
  marrón: ["marrón", "brown"],
  pequeña: ["pequeño", "small, little"],
  esquina: ["la esquina", "corner"],
  migajas: ["la migaja", "crumb"],
  buscar: ["buscar", "to look for"],
  calle: ["la calle", "street"],
  paso: ["con paso firme", "with a firm step"],
  firme: ["con paso firme", "with a firm step"],
  "paso firme": ["con paso firme", "with a firm step"],
  espera: ["esperar", "waits"],
  turno: ["el turno", "turn (in a queue)"],
  saca: ["sacar", "takes out"],
  barra: ["la barra de pan", "a loaf, a baguette"],
  horno: ["el horno", "oven"],
  despacio: ["despacio", "slowly"],
  huele: ["oler", "smells"],
  corteza: ["la corteza", "crust"],
  inmediato: ["de inmediato", "at once"],
  cartera: ["la cartera", "wallet"],
  billetes: ["el billete", "banknote"],
  comprendió: ["comprender", "understood"],
  dueño: ["el dueño", "owner"],
  duró: ["durar", "lasted"],
  dormí: ["dormirse", "fell asleep"],
  llevo: ["llevar", "have been (for a time)"],
  torcí: ["torcerse", "twisted (a joint)"],
  bailando: ["bailar", "dancing"],
  nariz: ["la nariz", "nose"],
  estornudar: ["estornudar", "to sneeze"],
  pica: ["picar", "itches", "k3m91xq7d0a2vbe"]
};

/* `?lookup=slow` answers in three seconds, `?lookup=offline` never does. */
const LOOK_MODE = new URLSearchParams(location.search).get("lookup") || "";

let look = null;
let lookTimer = 0;

const ARTICLES = /^(el|la|los|las|un|una|lo)\s+/i;

function lookSurface() {
  if (state.stories && state.storyOpen) return "story";
  if (state.loops && state.loopOpen) return "loop";
  if (state.openId && state.mode === "read" && !state.add) return "article";
  return null;
}

function caretAt(x, y) {
  if (document.caretPositionFromPoint) {
    const at = document.caretPositionFromPoint(x, y);
    return at ? { node: at.offsetNode, offset: at.offset } : null;
  }
  if (document.caretRangeFromPoint) {
    const at = document.caretRangeFromPoint(x, y);
    return at ? { node: at.startContainer, offset: at.startOffset } : null;
  }
  return null;
}

function textNodesOf(block) {
  const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  return nodes;
}

/* The word around a character offset, by the language's own idea of a word — which is also what
   chooses a unit around the tapped character where there are no spaces. */
function wordIn(text, offset, lang) {
  const words = new Intl.Segmenter(lang, { granularity: "word" }).segment(text);
  let before = null;
  for (const piece of words) {
    if (!piece.isWordLike) continue;
    const end = piece.index + piece.segment.length;
    if (piece.index <= offset && offset < end) return { start: piece.index, end };
    if (end === offset) before = { start: piece.index, end };
  }
  return before;
}

/* The sentence a span sits in, and the span measured from the sentence's start — the shape the
   quick look-up takes. */
function sentenceIn(text, start, end, lang) {
  for (const piece of new Intl.Segmenter(lang, { granularity: "sentence" }).segment(text)) {
    const stop = piece.index + piece.segment.length;
    if (piece.index <= start && end <= stop) {
      const lead = piece.segment.length - piece.segment.trimStart().length;
      return { text: piece.segment.trim(), start: start - piece.index - lead, end: end - piece.index - lead };
    }
  }
  return { text, start, end };
}

function rangeOver(nodes, start, end) {
  const range = document.createRange();
  let seen = 0;
  for (const node of nodes) {
    const length = node.data.length;
    if (start >= seen && start <= seen + length) range.setStart(node, start - seen);
    if (end >= seen && end <= seen + length) { range.setEnd(node, end - seen); break; }
    seen += length;
  }
  return range;
}

function offsetIn(nodes, node, offset) {
  let seen = 0;
  for (const one of nodes) {
    if (one === node) return seen + offset;
    seen += one.data.length;
  }
  return -1;
}

/* The character the point is on. A caret falls between letters, so the right half of a word's last
   letter puts it where the next word begins, and without spaces the tap would choose the neighbour. */
function letterUnder(nodes, caret, x, y) {
  if (caret === 0) return caret;
  const under = [...rangeOver(nodes, caret - 1, caret).getClientRects()].some((box) =>
    x >= box.left && x <= box.right && y >= box.top - box.height * 0.2 && y <= box.bottom + box.height * 0.2);
  return under ? caret - 1 : caret;
}

/* The word under a tap, or nothing. **A tap near nothing selects nothing**: the caret lands on the
   nearest letter wherever the finger is, so the point must fall on the word itself, give or take a
   fifth of a line — the rule photo capture's tap already keeps. */
function wordAtPoint(ev) {
  const surface = lookSurface();
  if (!surface) return null;
  const caret = caretAt(ev.clientX, ev.clientY);
  if (!caret || caret.node.nodeType !== Node.TEXT_NODE) return null;
  const block = caret.node.parentElement && caret.node.parentElement.closest(LOOK_BLOCKS[surface]);
  if (!block) return null;
  const nodes = textNodesOf(block);
  const text = nodes.map((node) => node.data).join("");
  const offset = offsetIn(nodes, caret.node, caret.offset);
  const letter = offset < 0 ? offset : letterUnder(nodes, offset, ev.clientX, ev.clientY);
  const word = letter < 0 ? null : wordIn(text, letter, state.lang);
  if (!word) return null;
  const range = rangeOver(nodes, word.start, word.end);
  const onWord = [...range.getClientRects()].some((box) => {
    const give = box.height * 0.2;
    return ev.clientX >= box.left - give && ev.clientX <= box.right + give
      && ev.clientY >= box.top - give && ev.clientY <= box.bottom + give;
  });
  if (!onWord) return null;
  let past = 0;
  const held = nodes.find((node) => letter < (past += node.data.length)) || caret.node;
  const mark = held.parentElement.closest("[data-lexeme]");
  return { surface, block, text, range, start: word.start, end: word.end, lexemeId: mark ? mark.dataset.lexeme : null };
}

/* A word you hold, from your own words: a story's mark names it, and otherwise the tapped form is
   compared with each headword — with and without its article — and lemma. An inflected form this
   misses is found by the server, which answers with the word you have. */
function heldWord(hit, surface) {
  if (hit.lexemeId) {
    const own = LEXEMES.find((x) => x.id === hit.lexemeId);
    if (own) return { id: own.id, headword: own.headword, gloss: own.shortGloss };
    const told = STORY_WORDS.find((word) => word.lexemeId === hit.lexemeId);
    if (told) return { id: told.lexemeId, headword: told.sourceText, gloss: told.gloss, noArticle: true };
  }
  const want = fold(hit.word);
  const own = LEXEMES.find((x) => x.vocabularyId === state.vocab
    && [x.lemma, x.headword, x.headword.replace(ARTICLES, "")].some((form) => fold(form) === want));
  return own ? { id: own.id, headword: own.headword, gloss: own.shortGloss } : null;
}

/* What the sheet's play button does, per surface: the job the tap used to have. */
function playFor(hit) {
  if (hit.surface === "story") {
    const passage = hit.range.startContainer.parentElement.closest("[data-passage]");
    if (!passage) return null;   // a part read whole has no passages; its ▷ reads it
    const sounding = reader.playing && reader.storyId === state.storyOpen;
    return { label: sounding ? "From here" : "Read from here", run: () => {
      storyPlay(state.storyOpen, Number(passage.dataset.part), Number(passage.dataset.passage));
    } };
  }
  if (hit.surface === "loop") {
    const row = hit.block.closest(".lyric-row");
    return { label: "Play from this line", run: () => { loopSeek(Number(row.dataset.seek)); if (!player.playing) loopPlay(); } };
  }
  return null;
}

function openLook(hit) {
  clearTimeout(lookTimer);
  const word = hit.text.slice(hit.start, hit.end);
  const sentence = sentenceIn(hit.text, hit.start, hit.end, state.lang);
  const full = { ...hit, word, sentence };
  const held = heldWord(full, hit.surface);
  look = { ...full, held, play: playFor(full), stage: held ? "done" : "asking", answer: null, added: false };
  if (window.CSS && CSS.highlights && typeof Highlight === "function") CSS.highlights.set("look-up", new Highlight(hit.range));
  if (!held) ask();
  paintLook();
}

function ask() {
  const asked = look;
  asked.stage = "asking";
  if (LOOK_MODE === "offline") {
    lookTimer = setTimeout(() => {
      if (look !== asked) return;
      asked.stage = "failed";
      asked.message = "Looking a word up needs the server, and it can't be reached right now.";
      paintLook();
    }, 700);
    return;
  }
  lookTimer = setTimeout(() => {
    if (look !== asked) return;
    const stub = LOOK_STUBS[asked.word.toLowerCase()] || [asked.word.toLowerCase(), "what it means in this sentence"];
    const own = stub[2] ? LEXEMES.find((x) => x.id === stub[2]) : null;
    asked.answer = { headword: stub[0], gloss: stub[1] };
    if (own) asked.held = { id: own.id, headword: own.headword, gloss: stub[1] };
    asked.stage = "done";
    paintLook();
  }, LOOK_MODE === "slow" ? 3000 : 900);
}

/* Dropped without a trace, for a redraw that takes the text it named with it. */
function forgetLook() {
  clearTimeout(lookTimer);
  look = null;
  if (window.CSS && CSS.highlights) CSS.highlights.delete("look-up");
  const sheet = document.getElementById("lookSheet");
  if (sheet) sheet.remove();
}

function closeLook() { forgetLook(); }

function sheetHtml() {
  const l = look;
  const lang = `lang="${state.lang}"`;
  const self = l.held && l.held.id === state.openId;
  let meaning;
  if (l.held) {
    meaning = `<strong ${lang}>${esc(l.held.headword)}</strong><span> — ${esc(l.held.gloss)}</span>`
      + `<span class="photo-held"> · ${self ? "this word" : "in your words"}</span>`;
  } else if (l.stage === "failed") {
    meaning = `<span class="photo-meaning-failed">${esc(l.message)}</span>`;
  } else if (l.answer) {
    meaning = `<strong ${lang}>${esc(l.answer.headword)}</strong><span> — ${esc(l.answer.gloss)}</span>`;
  } else {
    meaning = `<span class="photo-meaning-pending"><strong ${lang}>${esc(l.word)}</strong> — looking it up…</span>`;
  }
  const s = l.sentence;
  const context = l.held ? "" : `<p class="look-sentence" ${lang}>${esc(s.text.slice(0, s.start))}<mark>${esc(s.text.slice(s.start, s.end))}</mark>${esc(s.text.slice(s.end))}</p>`;
  const actions = [];
  if (l.held && !self) actions.push(`<button class="tb-btn primary" data-look="open">${ICON.open}<span>Open ${esc(l.held.headword)}</span></button>`);
  else if (!l.held && l.added) actions.push(`<span class="look-added">${ICON.check}<span>Added to your Inbox</span></span>`);
  else if (!l.held && l.stage === "failed") actions.push('<button class="tb-btn" data-look="retry">Try again</button>');
  else if (!l.held) actions.push(`<button class="tb-btn primary" data-look="add"${l.stage === "done" ? "" : " disabled"}>${ICON.plus}<span>Add</span></button>`);
  if (l.play) actions.push(`<button class="tb-btn" data-look="play">${ICON.play}<span>${esc(l.play.label)}</span></button>`);
  return `<div class="look-head">
      <div class="photo-meaning look-meaning" aria-live="polite">${meaning}</div>
      <button class="icon-btn look-close" data-look="close" aria-label="Close">${ICON.close}</button>
    </div>
    ${context}
    ${actions.length ? `<div class="look-actions">${actions.join("")}</div>` : ""}`;
}

/* Where the sheet goes. Over the foot of a story's page, or an article's cards; between a loop's
   cards and its controls, which it never covers; and in an article's page on top of the ask dock,
   which already owns the foot of the column and stays there as the page scrolls. */
function paintLook() {
  let sheet = document.getElementById("lookSheet");
  if (!look) { if (sheet) sheet.remove(); return; }
  if (!sheet) {
    sheet = el('<aside class="look-sheet" id="lookSheet" role="dialog" aria-label="Look up a word"></aside>');
    if (look.surface === "story") { sheet.classList.add("over"); $(".story-read").appendChild(sheet); }
    else if (look.surface === "loop") { sheet.classList.add("flow"); $(".loop-play").insertBefore(sheet, $(".loop-play .player")); }
    else if ($(".ask")) { sheet.classList.add("docked"); $(".ask").prepend(sheet); }
    else if ($("#pane .cards")) { sheet.classList.add("over"); $("#pane .cards").appendChild(sheet); }
    else { sheet.classList.add("stuck"); $("#paneWrap").appendChild(sheet); }
    sheet.addEventListener("click", onSheet);
  }
  sheet.innerHTML = sheetHtml();
  if (look.surface === "story") {
    sheet.classList.remove("top");
    const word = look.range.getBoundingClientRect();
    if (word.bottom > sheet.getBoundingClientRect().top - 8) sheet.classList.add("top");
  }
}

function onSheet(ev) {
  const button = ev.target.closest("[data-look]");
  if (!button || !look) return;
  const what = button.dataset.look;
  if (what === "close") { closeLook(); return; }
  if (what === "retry") { ask(); paintLook(); return; }
  if (what === "play") { look.play.run(); return; }
  if (what === "add") { look.added = true; paintLook(); return; }
  if (what === "open") openHeld(look.held);
}

/* Open goes to the article, and Back from it comes back here: the same page of the story, or the
   loop still playing — the way Back from an article opened on the map goes back to the map. */
function openHeld(held) {
  if (!LEXEMES.some((x) => x.id === held.id)) {
    toast(`Opens ${held.headword} — the prototype has no article for it`);
    return;
  }
  if (state.stories) state.readingReturn = { stories: true, storyOpen: state.storyOpen, storyAt: state.storyAt };
  else if (state.loops) state.readingReturn = { loops: true, loopOpen: state.loopOpen };
  else state.readingReturn = null;
  state.stories = false; state.loops = false;
  state.openId = held.id; state.openExt = null; state.mode = "read"; state.card = 0;
  render();
  $("#main").scrollTop = 0;
}

function backToReading() {
  const back = state.readingReturn;
  state.readingReturn = null;
  if (!back) return;
  if (back.stories) { state.stories = true; state.storyOpen = back.storyOpen; state.storyAt = back.storyAt; }
  if (back.loops) { state.loops = true; state.loopOpen = back.loopOpen; }
}

/* Ahead of every other handler on the surfaces, so a word tap on a loop's card never reaches the
   seek. A tap that is not on a word closes the sheet and carries on to do what it always did. */
$("#main").addEventListener("click", (ev) => {
  if (ev.target.closest(".look-sheet")) return;
  // A drag that selected text is a selection, not a tap — the pill answers it.
  if (getSelection() && getSelection().toString()) return;
  const control = ev.target.closest("button, a, input, [data-say]");
  if (control && !control.classList.contains("lyric-row")) return;
  const hit = wordAtPoint(ev);
  if (hit) {
    ev.stopPropagation();
    ev.preventDefault();
    openLook(hit);
    return;
  }
  if (look) closeLook();
}, true);

/* Whatever is selected, in the language the article is in: listen to it, or look it up. A floating
   pill above the selection, because a play button on every phrase would be noise and a selection is
   already the gesture for "this bit" — the way to look up a phrase the tap did not widen to. */
const selectionSay = el(`<div class="sel-say" role="toolbar" aria-label="The selection">
  <button class="sel-act" data-sel="listen" aria-label="Listen to the selection">${ICON.play}<span>Listen</span></button>
  <button class="sel-act" data-sel="look" aria-label="Look the selection up">${ICON.search}<span>Look up</span></button>
</div>`);
selectionSay.hidden = true;
document.body.appendChild(selectionSay);
// Pressing it must not collapse the selection it is about to read.
selectionSay.addEventListener("mousedown", (ev) => ev.preventDefault());
selectionSay.addEventListener("click", (ev) => {
  const act = ev.target.closest("[data-sel]");
  if (!act || act.dataset.sel !== "look") return;
  ev.stopPropagation();
  const selection = getSelection();
  if (!selection || !selection.rangeCount) return;
  const range = selection.getRangeAt(0);
  const surface = lookSurface();
  const start = range.startContainer.nodeType === Node.TEXT_NODE ? range.startContainer.parentElement : range.startContainer;
  const block = surface && start.closest(LOOK_BLOCKS[surface]);
  if (!block) { toast("Look up works on text in the language you are learning"); return; }
  const nodes = textNodesOf(block);
  const text = nodes.map((node) => node.data).join("");
  const from = offsetIn(nodes, range.startContainer, range.startOffset);
  const to = block.contains(range.endContainer) ? offsetIn(nodes, range.endContainer, range.endOffset) : text.length;
  if (from < 0 || to <= from) return;
  const trimmed = text.slice(from, to);
  const lead = trimmed.length - trimmed.trimStart().length;
  const tail = trimmed.length - trimmed.trimEnd().length;
  const hit = { surface, block, text, start: from + lead, end: to - tail, lexemeId: null };
  hit.range = rangeOver(nodes, hit.start, hit.end);
  selection.removeAllRanges();
  selectionSay.hidden = true;
  openLook(hit);
});
document.addEventListener("selectionchange", () => {
  const selection = getSelection();
  const text = selection && !selection.isCollapsed ? selection.toString().trim() : "";
  const surface = lookSurface();
  const root = surface === "article" ? $("#pane") : surface ? $("#composer") : null;
  if (!text || !root || !root.contains(selection.anchorNode)) {
    selectionSay.hidden = true;
    return;
  }
  const box = selection.getRangeAt(0).getBoundingClientRect();
  selectionSay.hidden = false;
  selectionSay.style.left = `${Math.min(Math.max(box.left + box.width / 2, 100), innerWidth - 100)}px`;
  selectionSay.style.top = `${Math.max(box.top, 70)}px`;
  selectionSay.querySelector("[data-sel=listen]").dataset.say = text.length > 160 ? `${text.slice(0, 160)}…` : text;
});

/* `?tap=<word>` taps the first shown occurrence of that word on the surface a deep link opened —
   the story's page, the loop's cards or the article — so every state of the sheet can be shot again. */
function tapByLink(word) {
  const surface = lookSurface();
  if (!surface) return;
  const want = fold(word);
  for (const block of document.querySelectorAll(LOOK_BLOCKS[surface])) {
    const nodes = textNodesOf(block);
    const text = nodes.map((node) => node.data).join("");
    for (const piece of new Intl.Segmenter(state.lang, { granularity: "word" }).segment(text)) {
      if (!piece.isWordLike || fold(piece.segment) !== want) continue;
      const range = rangeOver(nodes, piece.index, piece.index + piece.segment.length);
      const box = range.getBoundingClientRect();
      if (!box.width) continue;
      const mark = range.startContainer.parentElement.closest("[data-lexeme]");
      openLook({ surface, block, text, range, start: piece.index, end: piece.index + piece.segment.length, lexemeId: mark ? mark.dataset.lexeme : null });
      return;
    }
  }
}

/* deep link — ?open=<id|headword>&mode=read|yaml keeps screenshots reproducible */
const params = new URLSearchParams(location.search);
/* `start=empty` is a new Acervo with no vocabulary, `start=words` the same one after its first. */
if (["empty", "words"].includes(params.get("start"))) state.start = params.get("start");
if (params.get("open")) {
  const want = params.get("open").toLowerCase();
  const hit = LEXEMES.find((x) => x.id === want || x.headword.toLowerCase() === want || x.lemma.toLowerCase() === want);
  const mode = params.get("mode");
  if (hit) { state.openId = hit.id; state.vocab = hit.vocabularyId; state.mode = mode === "yaml" || mode === "edit" ? mode : "read"; }
  // `ask=half|full` and `review=1` make the conversation and a proposal under review reachable for
  // a screenshot, the way `mode` already does for the editor.
  const ask = params.get("ask");
  // `half` is the old name for `open`, kept because deep links to it exist in the design notes.
  if (ask === "open" || ask === "half") state.ask = "open";
  if (ask === "full") state.ask = "full";
  if (params.get("focus")) state.askFocus = params.get("focus");
  if (params.get("review") === "1") state.review = true;
  // `write=watch|trace|write` opens the Write sheet over a Mandarin word, in that mode.
  if (hit && params.get("write")) setTimeout(() => openWriting(hit, params.get("write")), 0);
  // `ipa=1` opens the IPA guide's panel over the word's transcription.
  if (hit && params.get("ipa")) setTimeout(() => openIpa(hit), 0);
}
/* `loops=1` opens the surface, `layout=` picks the shape, `loop=` which one, and `t=` how far in —
   so "mid-word, one translation up and the next still withheld" is a link rather than a description.
   `speed=` is the harness's clock, for a recording that does not want to run four minutes. */
if (params.get("loops") === "1" || params.get("loop") || params.get("t")) {
  state.loops = true;
  const wanted = params.get("loop");
  const picked = wanted ? LOOPS.find((l) => l.id === wanted)
    : (params.get("t") || params.get("play")) ? loopsIn(state.vocab).find(loopIsReady) : null;
  if (picked) {
    state.vocab = picked.vocabularyId;
    state.loopOpen = picked.id;
    loopLoad(picked.id, { at: Number(params.get("t")) || 0 });
  }
  if (params.get("play") === "1") loopPlay();
}
if (params.get("make") === "1") { state.loops = true; setTimeout(openLoopDialog, 0); }
/* `select=1` puts eight Spanish words in the selection — one of them, espolvorear, with no single term
   to say, so the loop dialog has something to leave out — `sellist=1` opens the bar's list of them,
   and `make=loop-selection` or `make=story-selection` opens a dialog from the bar. */
if (params.get("select") === "1") {
  picks.es = ["k3m91xq7d0a2vbe", "q8v53mrb2e7wl4d", "m5r18kts4b9gy2n", "w9h27fjc5d1qx8v",
    "p2n85gvx7k4rt3c", "f6k39xzb8n2ph7m", "v8j51ctr3x7bn6q", "g3q76mwd9j5fk1z"];
}
if (params.get("sellist") === "1") state.selList = true;
if (params.get("make") === "loop-selection") setTimeout(() => openLoopDialog("selection"), 0);
if (params.get("make") === "story-selection") setTimeout(() => openStoryDialog("selection"), 0);
if (params.get("topic")) state.topic = params.get("topic");
if (params.get("view") === "page" || params.get("view") === "cards") state.view = params.get("view");
if (params.get("card")) state.card = Number(params.get("card")) || 0;
if (params.get("tr") === "on") state.sayTranslations = true;
/* `stories=1` opens the surface, `story=` opens one of the written ones (counting from 1), `part=` is
   the page it opens on (from 0, the last being the words), and `reveal=1` turns every translation over. */
if (params.get("stories") === "1" || params.get("story")) {
  state.stories = true;
  const written = storiesIn(state.vocab).filter((one) => partsOf(one.id).length);
  const picked = params.get("story") ? written[Number(params.get("story")) - 1] : null;
  if (picked) {
    state.storyOpen = picked.id;
    state.storyAt = Number(params.get("part")) || 0;
    if (params.get("reveal") === "1") partsOf(picked.id).forEach((one) => { state.storyShown[one.id] = true; });
  }
}
if (params.get("capture") === "off") {
  captureBlocked = { provider: "vertex", model: "gemini-3.7-flash", reason: "VERTEX_API_KEY is not set" };
}
if (params.get("wrap") === "off") editorWrap = false;
if (params.get("numbers") === "on") editorNumbers = true;
if (params.get("theme")) setTheme(params.get("theme"));
if (["read", "screenshot"].includes(params.get("photo"))) photoStage = params.get("photo");
if (params.get("add")) openSheet(params.get("add"));
if (params.get("which") === "1") { captureWhich = VOCABULARIES.filter((v) => v.code === "es"); render(); }
if (params.get("frame") === "phone" || params.get("frame") === "tablet") {
  const f = params.get("frame");
  document.body.className = `framed ${f}`;
  document.querySelectorAll("#harness button[data-frame]").forEach((b) => b.classList.toggle("on", b.dataset.frame === f));
}
/* `size=375x667` resizes the preview frame, so a small phone can be looked at too. */
const size = (params.get("size") || "").match(/^(\d+)x(\d+)$/);
if (size) Object.assign($(".viewport").style, { width: `${size[1]}px`, height: `${size[2]}px` });

/* The map: `map=1` opens it; `vocab=` picks the vocabulary, and `lang=` the first of a language; `style=` and `labels=` the two choices;
   `focus=<headword>` peeks at a word and flies to it; `z=` zooms in from the whole map; `sample=1`
   uses the committed fixture; `mapstate=drawing|offline` shows the first draw or a device that has
   never reached the server; `update=1` plays a new layout arriving. */
if (params.get("lang") && langOf(params.get("lang"))) state.vocab = langOf(params.get("lang")).id;
if (params.get("vocab") && vocabOf(params.get("vocab"))) state.vocab = params.get("vocab");
if (MAP_STYLES.includes(params.get("style"))) state.mapStyle = params.get("style");
if (MAP_LABELS.includes(params.get("labels"))) state.mapLabels = params.get("labels");
if (params.get("sample") === "1") state.mapSample = true;
if (params.get("map") === "1" || params.get("focus") || params.get("mapstate")) {
  state.map = true;
  if (params.get("mapstate") === "drawing" || params.get("mapstate") === "offline") state.mapState = params.get("mapstate");
  const d = mapData();
  const want = params.get("focus") ? fold(params.get("focus")) : null;
  if (d && want) {
    state.mapSel = d.points.findIndex((p) => fold(p.headword) === want);
    if (state.mapSel < 0) state.mapSel = d.points.findIndex((p) => fold(p.headword).startsWith(want));
    mapGrown.add(state.vocab);
  }
  if (params.get("z") || params.get("update") === "1") mapGrown.add(state.vocab);
}

/* The made lists and listening: `msort=recent|hard|rare|least` the order of both lists; `q=` a search on
   the surface a link opens; `archived=1` opens both folds; `listen=1` reads the opened story aloud
   (or plays the opened loop), `listen=story` and `listen=loop` start the first one in the
   background; `go=1` switches "go on to the next" on for both; `rarity=offline` is a session that
   has not reached the server. */
if (MADE_SORTS.some(([id]) => id === params.get("msort"))) { state.madeSort.loop = params.get("msort"); state.madeSort.story = params.get("msort"); }
if (params.get("q")) { state.query = params.get("q"); $("#q").value = state.query; $("#search").classList.add("searching"); }
if (params.get("archived") === "1") { archOpen.loop = true; archOpen.story = true; }
if (params.get("go") === "1") { player.autoplay = true; reader.autoplay = true; }
/* The harness's clock, for loops and stories alike. */
if (params.get("speed")) player.speed = Number(params.get("speed")) || 1;

paintSwitches();
render();
if (params.get("listen") === "1" && state.storyOpen) storyPlay(state.storyOpen, Math.min(state.storyAt, partsOf(state.storyOpen).length - 1));
else if (params.get("listen") === "1" && state.loopOpen) loopLoad(state.loopOpen, { play: true, at: player.at });
else if (params.get("listen") === "story") storyPlay(writtenStories()[0].id, Number(params.get("part")) || 0);
else if (params.get("listen") === "loop") loopLoad(madeList("loop").rows.find(loopIsReady).id, { play: true, at: Number(params.get("t")) || 0 });
if (params.get("listen")) render();
/* `tap=<word>` waits for the story's page to be scrolled to before it taps. */
if (params.get("tap")) setTimeout(() => tapByLink(params.get("tap")), 250);

if (state.map && meaningMap) {
  const d = mapData();
  if (state.mapSel >= 0) meaningMap.select(state.mapSel, { fly: true, zoom: Number(params.get("z")) || 5.5 });
  else if (params.get("z")) meaningMap.zoomTo(Number(params.get("z")));
  if (params.get("update") === "1" && d && d.before) setTimeout(playMapUpdate, 400);
}
