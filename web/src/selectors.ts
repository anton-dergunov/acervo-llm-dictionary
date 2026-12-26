/**
 * Pure derivation from a vocabulary graph to the view models the interface renders.
 *
 * Nothing here touches storage or the network, so the whole list/article/search surface is
 * testable without a replica. Tombstone filtering lives here and only here.
 */

import {
  effectiveShortGloss,
  type Attestation, type Example, type ImagePrompt, type Lexeme, type LexemeStatus,
  type AudioSegment, type Bed, type Loop, type LoopCue, type LoopItem, type OwnedFields, type Play, type Sense, type Story, type StoryPart,
  type StoryWord, type StudyState, type SyncFields,
  type Topic, type Vocabulary, type VocabularyGraph
} from "./domain";
import { glossLanguagesFor, isMandarin, localeOf, notesLanguageFor, speechVariety, presentationOf, withoutRegion, type LanguagePresentation } from "./languages";
import { computedReading, plainLetters, readingOf } from "./computedReading";
import { isCantonese, jyutpingSearchForms } from "./jyutping";
import { pinyinSearchForms } from "./pinyin";
// Type-only, so it is erased at build time and the cycle with `yaml.ts` — which imports `Article`
// from here — never exists at runtime.
import type { ArticleDraft, AttestationDraft, ExampleDraft, SenseDraft } from "./yaml";
import type { ServerMap } from "./api";
import type { MapData, MapPoint } from "./meaningMap";

export type SortKey = "recent" | "alpha" | "hard";
/** A topic record id, or one of the two synthetic collections the rail offers. */
export type TopicSelection = "all" | "inbox" | string;

export interface ListRow {
  id: string;
  /** The lexeme's own, which says how its reading is written (`isMandarin`). */
  language: string;
  headword: string;
  /** The one it is shown with: stored, or worked out (`computedReading.ts`). */
  reading: string | null;
  /** Says where a Russian or Ukrainian headword is stressed. */
  ipa: string | null;
  emoji: string | null;
  shortGloss: string;
  senseCount: number;
  status: LexemeStatus;
  /** Zero when the word has never been scheduled, otherwise one to four bars. */
  strength: number;
  strengthLabel: string;
}

export interface ArticleSense {
  sense: Sense;
  examples: Example[];
  images: ImagePrompt[];
}

export interface Article {
  lexeme: Lexeme;
  topics: Topic[];
  senses: ArticleSense[];
  attestations: Attestation[];
  /** Lexeme-level prompts — the card image, as opposed to a per-sense one. */
  images: ImagePrompt[];
  study: StudyState | null;
  /**
   * The languages this vocabulary is translated into, most preferred first.
   *
   * On the article because the reader needs it: a clip's player asks the corpus for its target text
   * in `glossLangs[0]`, which is the same language the stored translation line is written in, so
   * the two say the same thing in the same tongue rather than disagreeing on screen.
   */
  glossLangs: string[];
  /** The language the notes are written in, so a selection of one is read in that language. */
  notesLang: string;
  /** Whose speakers a search for a clip puts first (`es-MX`), or null for nobody in particular. */
  speechVariety: string | null;
}

/** One of the owner's vocabularies as the switcher offers it: `code` is its language, `id` itself. */
export interface VocabularyOption extends LanguagePresentation {
  id: string;
  count: number;
}

export interface TopicOption {
  id: TopicSelection;
  name: string;
  icon: string;
  count: number | null;
  /** Its list would show nothing: no word of this vocabulary is in it, being learned or set aside. */
  empty: boolean;
}

const live = <T extends SyncFields>(records: T[]): T[] => records.filter((record) => !record.deleted);

const LEADING_ARTICLE = /^(el|la|los|las|le|les|der|die|das|the) /i;

function sortKeyOf(lexeme: Lexeme): string {
  return lexeme.headword.replace(LEADING_ARTICLE, "");
}

export function strengthOf(study: StudyState | null): number {
  if (!study) return 0;
  return Math.min(4, Math.max(1, Math.round(Math.log10(Math.max(study.stability, 1.1)) * 1.7 + 1)));
}

/** The live words of one vocabulary. Never by language: several vocabularies may share one. */
export function lexemesIn(graph: VocabularyGraph, vocabularyId: string): Lexeme[] {
  return live(graph.lexemes).filter((lexeme) => lexeme.vocabularyId === vocabularyId);
}

/** What a look-up sheet says about a word the owner already has. */
export interface HeldWord {
  id: string;
  headword: string;
  gloss: string;
}

/**
 * The word the owner holds that a tapped form names, read from the replica — so a word you have is
 * answered at once and offline (`docs/features/look-up.md`). A story's mark says which word it is;
 * otherwise the form is compared with each headword, with and without its article, and each lemma,
 * as it is spelled first and then in plain letters, so `sí` is not answered with `si`.
 * An inflected form this misses is found by the server's look-up, which answers with the word held.
 */
export function heldWord(graph: VocabularyGraph, vocabularyId: string, form: string,
                         lexemeId: string | null = null): HeldWord | null {
  const words = lexemesIn(graph, vocabularyId);
  const named = (key: (text: string) => string) => words.find((lexeme) =>
    [lexeme.headword, lexeme.lemma, lexeme.headword.replace(LEADING_ARTICLE, "")]
      .some((candidate) => key(candidate.trim()) === key(form.trim())));
  const found = (lexemeId ? words.find((lexeme) => lexeme.id === lexemeId) : undefined)
    ?? named(searchKey) ?? named(plainKey);
  return found ? { id: found.id, headword: found.headword, gloss: shortGlossOf(graph, found) } : null;
}

export interface WordWithCharacter extends HeldWord { reading: string | null; language: string }

/** The vocabulary's other words written with a character, for its card: those it opens first, then the
 *  shorter ones. A word set aside is not one being learned. */
export function wordsWithCharacter(graph: VocabularyGraph, vocabularyId: string, character: string, except: string): WordWithCharacter[] {
  return lexemesIn(graph, vocabularyId)
    .filter((lexeme) => lexeme.id !== except && lexeme.status !== "aside" && lexeme.headword.includes(character))
    .sort((left, right) => Number(right.headword.startsWith(character)) - Number(left.headword.startsWith(character))
      || left.headword.length - right.headword.length || left.headword.localeCompare(right.headword))
    .map((lexeme) => ({
      id: lexeme.id, headword: lexeme.headword, gloss: shortGlossOf(graph, lexeme),
      reading: lexeme.reading, language: lexeme.language
    }));
}

export function vocabularies(graph: VocabularyGraph): Vocabulary[] {
  return live(graph.vocabularies)
    .slice()
    .sort((left, right) => left.order - right.order || left.language.localeCompare(right.language));
}

/** One live vocabulary, by id, or null for one removed or never held. */
export function vocabularyFor(graph: VocabularyGraph, vocabularyId: string | null | undefined): Vocabulary | null {
  return live(graph.vocabularies).find((entry) => entry.id === vocabularyId) ?? null;
}

/** The vocabulary a word, a loop or a story is in — the source of its gloss and note languages. */
export function vocabularyOf(graph: VocabularyGraph, record: { vocabularyId: string }): Vocabulary | null {
  return vocabularyFor(graph, record.vocabularyId);
}

/**
 * Every vocabulary the switcher offers, in the owner's order, each with its own words counted. A
 * vocabulary with no words appears too, or it could never be filled: there would be nowhere to switch
 * to before its first word. Two of one language are two rows, told apart by their names.
 */
export function vocabularyOptions(graph: VocabularyGraph): VocabularyOption[] {
  const counts = new Map<string, number>();
  live(graph.lexemes).forEach((lexeme) => counts.set(lexeme.vocabularyId, (counts.get(lexeme.vocabularyId) ?? 0) + 1));
  return vocabularies(graph).map((entry) => ({ ...presentationOf(entry), id: entry.id, count: counts.get(entry.id) ?? 0 }));
}

/**
 * Where a word in `language` goes when it is added with `inViewId` on screen (`docs/features/capture.md`,
 * "Which vocabulary"): the vocabulary in view when the word is in its language; otherwise the only
 * vocabulary of that language. Several, none of them in view, is the owner's to choose — `choices` —
 * and none at all is a language they keep no vocabulary of.
 */
export interface VocabularyTarget {
  chosen: Vocabulary | null;
  choices: Vocabulary[];
}

export function targetVocabulary(graph: VocabularyGraph, inViewId: string | null, language: string): VocabularyTarget {
  const fitting = vocabularies(graph).filter((entry) => entry.language === language);
  const inView = fitting.find((entry) => entry.id === inViewId);
  if (inView) return { chosen: inView, choices: [] };
  if (fitting.length === 1) return { chosen: fitting[0], choices: [] };
  return { chosen: null, choices: fitting };
}

export function inboxCount(graph: VocabularyGraph, vocabularyId: string): number {
  return lexemesIn(graph, vocabularyId).filter((lexeme) => lexeme.status === "inbox").length;
}

/**
 * Every topic, those with no words in this vocabulary among them: topics are the account's, so a
 * starter's are in every vocabulary, and the rail is what leaves the empty ones out. A topic counts
 * the words being learned in it: not the Inbox's, and not those set aside — which are still in its
 * list, so a topic holding only those has no count and is not empty.
 */
export function topicOptions(graph: VocabularyGraph, vocabularyId: string): TopicOption[] {
  const filed = lexemesIn(graph, vocabularyId).filter((lexeme) => lexeme.status !== "inbox");
  return live(graph.topics)
    .slice()
    .sort((left, right) => left.order - right.order || left.name.localeCompare(right.name))
    .map((topic) => {
      const words = filed.filter((lexeme) => lexeme.topicIds.includes(topic.id));
      return {
        id: topic.id,
        name: topic.name,
        icon: topic.icon ?? "📌",
        count: words.filter((lexeme) => lexeme.status === "active").length || null,
        empty: words.length === 0
      };
    });
}

const bySenseOrder = (left: Sense, right: Sense) => left.order - right.order || left.id.localeCompare(right.id);

export function sensesOf(graph: VocabularyGraph, lexemeId: string): Sense[] {
  return live(graph.senses)
    .filter((sense) => sense.lexemeId === lexemeId)
    .sort(bySenseOrder);
}

/**
 * The one-line form: the curated override when there is one, otherwise the first sense's gloss in
 * the language configured for this vocabulary language. A projection, never a stored second record.
 */
export function shortGlossOf(graph: VocabularyGraph, lexeme: Lexeme): string {
  if (lexeme.shortGloss?.trim()) return lexeme.shortGloss.trim();
  const sense = sensesOf(graph, lexeme.id)[0];
  if (sense) {
    const preferred = glossLanguagesFor(vocabularyOf(graph, lexeme), lexeme.language)
      .map((lang) => sense.glosses.find((gloss) => gloss.lang === lang))
      .find(Boolean);
    const gloss = preferred ?? sense.glosses[0];
    if (gloss) return gloss.terms.join("; ");
  }
  return effectiveShortGloss(graph, lexeme.id) ?? "";
}

// Arabic's tatweel, and the vowel points of Hebrew and the harakat of Arabic: written or left out at
// will, so never what tells two words apart. A Thai vowel or a Devanagari matra is spelling, and stays.
const OPTIONAL_MARKS = /\u0640|(?=\p{Mn})[\u0591-\u05C7\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u08D3-\u08FF]/gu;
const OPTIONAL_MARK = new RegExp(`^(?:${OPTIONAL_MARKS.source})$`, "u");

/**
 * Text as it is typed: lowercased, and without the marks a language leaves out of ordinary writing.
 * An Arabic headword is stored vowelled and typed bare (`سَمَاء`, `سماء`), Hebrew's points are the same,
 * and a Russian stress mark is drawn on a word and never stored in it.
 */
function searchKey(text: string): string {
  return text.normalize("NFC").toLowerCase().replace(OPTIONAL_MARKS, "").replace(/(\p{Script=Cyrillic})\u0301/gu, "$1");
}

// Letters of their own rather than a letter and a mark, so taking marks off does not reach them; and
// ё, which Russian ordinarily writes without its dots.
const PLAIN_LETTERS: Readonly<Record<string, string>> = {
  đ: "d", ð: "d", ħ: "h", ı: "i", ł: "l", ø: "o", æ: "ae", œ: "oe", ß: "ss", ё: "е"
};
const PLAIN_LETTER = new RegExp(`[${Object.keys(PLAIN_LETTERS).join("")}]`, "gu");

/**
 * `searchKey` in plain letters, as somebody without the accents on their keyboard types it: `café` is
 * `cafe`, `đường` is `duong`, `İstanbul` is `istanbul`. Marks come off Latin and Greek letters only.
 * Elsewhere a mark makes a different letter: が is not か, й is not и, and a Hindi vowel is one.
 */
function plainKey(text: string): string {
  return searchKey(text).normalize("NFD").replace(/([\p{Script=Latin}\p{Script=Greek}])\p{Mn}+/gu, "$1")
    .normalize("NFC").replace(PLAIN_LETTER, (letter) => PLAIN_LETTERS[letter]);
}

/** Where a search was found in a text, and whether the text has it exactly as typed. */
export interface Found { at: number; typed: boolean }

/**
 * A search ready to be tried on many texts, or null when nothing is typed. The one comparison every
 * find box uses: plain letters find the accented word, and a match exactly as typed is told apart, so
 * a list can put `año` before `ano`.
 */
export function finder(query: string): ((text: string) => Found | null) | null {
  const typed = searchKey(query.trim());
  if (!typed) return null;
  const plain = plainKey(typed);
  return (text) => {
    const key = searchKey(text);
    const exact = key.indexOf(typed);
    if (exact >= 0) return { at: exact, typed: true };
    const at = plainKey(key).indexOf(plain);
    return at >= 0 ? { at, typed: false } : null;
  };
}

/**
 * A reading as search finds it: as written, and every way it is typed — Pinyin marked, numbered and
 * toneless, Jyutping toneless — so `tushu`, `tú shū` and `tu2` all find 图书馆 however its reading is
 * stored, and `hoksaang` finds 學生. An Arabic, Thai or Hindi word is found by plain letters too:
 * `kitab` finds كِتَاب.
 */
function searchableReading(lexeme: Lexeme): string {
  const computed = lexeme.reading ? null : computedReading(lexeme);
  if (computed) return [computed, ...plainLetters(computed)].join(" ");
  if (!lexeme.reading) return "";
  if (isCantonese(lexeme.language)) return [lexeme.reading, ...jyutpingSearchForms(lexeme.reading)].join(" ");
  if (!isMandarin(lexeme.language)) return readingOf(lexeme) ?? "";
  return [lexeme.reading, ...pinyinSearchForms(lexeme.reading)].join(" ");
}

function searchHaystack(graph: VocabularyGraph, lexeme: Lexeme): string {
  const senses = sensesOf(graph, lexeme.id);
  return [
    lexeme.headword, lexeme.lemma, searchableReading(lexeme), lexeme.shortGloss ?? "",
    ...senses.map((sense) => sense.definition),
    ...senses.flatMap((sense) => sense.glosses.flatMap((gloss) => gloss.terms))
  ].join(" ");
}

export interface ListQuery {
  vocabularyId: string;
  topic: TopicSelection;
  query: string;
  sort: SortKey;
}

/**
 * What a list shows, as two lists: the words being learned, and below them the words set aside —
 * still in their topic, still found by a search, but out of the way. Both are sorted the same, and
 * in a search the words that match exactly as typed come before those that match in plain letters.
 */
export interface ListView {
  rows: ListRow[];
  aside: ListRow[];
}

export function visibleRows(graph: VocabularyGraph, { vocabularyId, topic, query, sort }: ListQuery): ListView {
  const find = finder(query);
  const exact = new Set<string>();
  const language = vocabularyFor(graph, vocabularyId)?.language;
  let rows = lexemesIn(graph, vocabularyId);
  if (find) {
    rows = rows.filter((lexeme) => {
      const found = find(searchHaystack(graph, lexeme));
      if (found?.typed) exact.add(lexeme.id);
      return found !== null;
    });
  } else if (topic === "inbox") {
    rows = rows.filter((lexeme) => lexeme.status === "inbox");
  } else {
    rows = rows.filter((lexeme) => lexeme.status !== "inbox");
    if (topic !== "all") rows = rows.filter((lexeme) => lexeme.topicIds.includes(topic));
  }
  const studyOf = (lexeme: Lexeme) => studyStateOf(graph, lexeme.id);
  const sorters: Record<SortKey, (left: Lexeme, right: Lexeme) => number> = {
    recent: (left, right) => right.createdAt.localeCompare(left.createdAt),
    alpha: (left, right) => sortKeyOf(left).localeCompare(sortKeyOf(right), language),
    hard: (left, right) => (studyOf(right)?.difficulty ?? -1) - (studyOf(left)?.difficulty ?? -1)
  };
  const typedFirst = (left: Lexeme, right: Lexeme) => Number(exact.has(right.id)) - Number(exact.has(left.id));
  const sorted = rows.slice().sort((left, right) => typedFirst(left, right) || sorters[sort](left, right)).map((lexeme): ListRow => {
    const study = studyOf(lexeme);
    return {
      id: lexeme.id,
      language: lexeme.language,
      headword: lexeme.headword,
      reading: readingOf(lexeme),
      ipa: lexeme.ipa,
      emoji: lexeme.emoji,
      shortGloss: shortGlossOf(graph, lexeme),
      senseCount: sensesOf(graph, lexeme.id).length,
      status: lexeme.status,
      strength: strengthOf(study),
      strengthLabel: study
        ? `stability ${study.stability} d · difficulty ${study.difficulty}`
        : "not scheduled yet"
    };
  });
  return {
    rows: sorted.filter((row) => row.status !== "aside"),
    aside: sorted.filter((row) => row.status === "aside")
  };
}

export function studyStateOf(graph: VocabularyGraph, lexemeId: string): StudyState | null {
  return weakestOf(live(graph.studyStates).filter((state) => state.lexemeId === lexemeId));
}

/**
 * A word's rows as the one a list shows: the least stable of those reviewed at least once, since
 * that is the meaning (or the sound) that will come up first and says how well the word is known.
 * A word none of whose cards has been reviewed shows its first row, which reads as unscheduled.
 */
export function weakestOf(states: StudyState[]): StudyState | null {
  const reviewed = states.filter((state) => state.reps > 0);
  if (!reviewed.length) return states[0] ?? null;
  return reviewed.reduce((weakest, state) => (state.stability < weakest.stability ? state : weakest));
}

/**
 * Neither examples nor attestations carry an order field, so graph order would be whatever the last
 * sync happened to deliver. The YAML projection is edited by hand and diffed against what was
 * shown, so the sequence has to be the same every time it is rendered.
 */
const byAge = <T extends SyncFields & { id: string }>(records: T[]): T[] =>
  [...records].sort((left, right) =>
    left.createdAt.localeCompare(right.createdAt) || left.id.localeCompare(right.id));

/**
 * At most one picture per sense, which is what §02 decided and what the article should show.
 *
 * Belt and braces rather than the mechanism: an image prompt's id is *derived* from its sense, so a
 * second row for one sense cannot be created any more. It could be before — `saveArticle` minted a
 * random id while the server derived one, so importing a bundle left a sense with an empty frame
 * carrying the brief and a picture carrying none. This keeps such a pair from being *shown* while
 * it exists in a replica written by the older code.
 *
 * The one kept is the drawn one, then the most recently edited: a picture beats a bare brief, and
 * "the newest thing that happened to this sense" is the only other honest tie-break.
 */
function onePicture(images: ImagePrompt[]): ImagePrompt[] {
  if (images.length < 2) return images;
  const ranked = images.slice().sort((left, right) =>
    Number(Boolean(right.imageRef)) - Number(Boolean(left.imageRef))
    || right.editedAt.localeCompare(left.editedAt)
  );
  return [ranked[0]];
}

/**
 * The server's map joined to the replica, as the map component draws it.
 *
 * The server sends positions and ids and never a sense's text, so an edited headword shows at once
 * and a map already drawn reads offline. A sense deleted since the map was drawn is dropped here —
 * and every other point's neighbours are re-indexed around it — rather than drawn as a ghost; the
 * next map from the server will not have it either.
 */
export function mapDataFor(graph: VocabularyGraph, map: ServerMap, vocabularyId: string): MapData {
  const lexemes = new Map(live(graph.lexemes).map((lexeme) => [lexeme.id, lexeme]));
  const senses = new Map(live(graph.senses).map((sense) => [sense.id, sense]));
  const glossLang = glossLanguagesFor(vocabularyFor(graph, vocabularyId), map.language)[0];
  const kept = new Map<number, number>();
  map.points.forEach((point, index) => {
    const sense = senses.get(point.sense);
    if (sense && sense.lexemeId === point.lexeme && lexemes.has(point.lexeme)) kept.set(index, kept.size);
  });
  const points: MapPoint[] = [];
  kept.forEach((_, index) => {
    const point = map.points[index];
    const sense = senses.get(point.sense) as Sense;
    const lexeme = lexemes.get(point.lexeme) as Lexeme;
    const gloss = sense.glosses.find((entry) => entry.lang === glossLang) ?? sense.glosses[0];
    points.push({
      id: sense.id, word: lexeme.id, headword: lexeme.headword,
      emoji: sense.emoji || lexeme.emoji || "", gloss: gloss?.terms[0] ?? "",
      x: point.x, y: point.y, region: point.r, hood: point.h, rank: point.rank,
      near: point.nb.flatMap((near) => {
        const at = kept.get(near);
        return at === undefined ? [] : [at];
      })
    });
  });
  return { side: map.side, points, regions: map.regions, contours: map.contours };
}

/** What a tap on the map shows of one sense: enough to recognise it, and the way to its article. */
export interface MapPeek {
  sense: Sense;
  lexeme: Lexeme;
  /* Every sense of the word, in order, this one among them. */
  senses: Sense[];
  terms: string[];
  glossLang: string | null;
  picture: ImagePrompt | null;
}

export function mapPeekFor(graph: VocabularyGraph, senseId: string): MapPeek | null {
  const sense = live(graph.senses).find((entry) => entry.id === senseId);
  const lexeme = sense && live(graph.lexemes).find((entry) => entry.id === sense.lexemeId);
  if (!sense || !lexeme) return null;
  const glossLang = glossLanguagesFor(vocabularyOf(graph, lexeme), lexeme.language)[0] ?? null;
  const gloss = sense.glosses.find((entry) => entry.lang === glossLang) ?? sense.glosses[0];
  return {
    sense,
    lexeme,
    senses: sensesOf(graph, lexeme.id),
    terms: gloss?.terms ?? [],
    glossLang: gloss?.lang ?? glossLang,
    picture: onePicture(byAge(live(graph.imagePrompts).filter((image) => image.senseId === sense.id)))[0] ?? null
  };
}

export function articleFor(graph: VocabularyGraph, lexemeId: string): Article | null {
  return articleReader(graph)(lexemeId);
}

/** Records grouped by one field, each group in graph order. */
function groupBy<T, K>(records: T[], keyOf: (record: T) => K): Map<K, T[]> {
  const groups = new Map<K, T[]>();
  records.forEach((record) => {
    const key = keyOf(record);
    const group = groups.get(key);
    if (group) group.push(record); else groups.set(key, [record]);
  });
  return groups;
}

/**
 * `articleFor` for many words of one graph: every collection is grouped once, so each article then
 * costs its own records rather than a pass over the replica. An export assembles every word, and
 * doing that with `articleFor` was a pass over the replica per word — a second of work for a
 * vocabulary of 1,700, repeated on every repaint of the panel that counts its pictures.
 */
export function articleReader(graph: VocabularyGraph): (lexemeId: string) => Article | null {
  const lexemes = new Map(live(graph.lexemes).map((lexeme) => [lexeme.id, lexeme]));
  const topics = new Map(live(graph.topics).map((topic) => [topic.id, topic]));
  const senses = groupBy(live(graph.senses), (sense) => sense.lexemeId);
  const examples = groupBy(live(graph.examples), (example) => example.senseId);
  const images = groupBy(live(graph.imagePrompts), (image) => image.lexemeId);
  const attestations = groupBy(live(graph.attestations), (attestation) => attestation.lexemeId);
  const study = groupBy(live(graph.studyStates), (state) => state.lexemeId);
  return (lexemeId) => {
    const lexeme = lexemes.get(lexemeId);
    if (!lexeme) return null;
    const own = images.get(lexemeId) ?? [];
    return {
      lexeme,
      topics: lexeme.topicIds
        .map((id) => topics.get(id))
        .filter((topic): topic is Topic => Boolean(topic)),
      senses: (senses.get(lexemeId) ?? []).slice().sort(bySenseOrder).map((sense) => ({
        sense,
        examples: byAge(examples.get(sense.id) ?? []),
        images: onePicture(byAge(own.filter((image) => image.senseId === sense.id)))
      })),
      attestations: byAge(attestations.get(lexemeId) ?? []),
      // Without these the card image is invisible in the projection, so saving would orphan it.
      images: byAge(own.filter((image) => image.senseId === null)),
      study: weakestOf(study.get(lexemeId) ?? []),
      glossLangs: glossLanguagesFor(vocabularyOf(graph, lexeme), lexeme.language),
      notesLang: notesLanguageFor(vocabularyOf(graph, lexeme), lexeme.language),
      speechVariety: speechVariety(vocabularyOf(graph, lexeme), lexeme.language)
    };
  };
}

/* ── the second feeder ──────────────────────────────────────────────────
   An article the store has never seen — what capture proposes, or what you have typed into the
   editor and not saved — assembled into the same view model a stored one produces, so there is one
   renderer rather than a second surface for reviewing a proposal (`docs/features/capture.md`).

   The output is RENDER-ONLY. It is not a graph, it is not validated, and it must never be written:
   the one writer is `repository.saveArticle(parseArticle(text))`, which reads the document again
   rather than trusting anything assembled here. The placeholder ids below carry a `draft:` prefix
   precisely so a leak fails loudly — no record id is allowed to look like that. */

/** What a record that has never been stored knows about itself: nothing. */
const UNSAVED: SyncFields & OwnedFields = {
  ownerId: "", deleted: false, createdAt: "", editedAt: "", editedBy: "", revision: 0
};

/** A React key for a record the document did not name, stable across re-parses of the same text. */
const placeholder = (path: string) => `draft:${path}`;

/**
 * What `articleFromDraft` will call each record, before it builds anything.
 *
 * Exported because a proposal's change marks are keyed by record id and consumed by a component
 * rendering this function's output, so the two have to agree exactly. Having `articleEdit.ts`
 * compute the same strings independently would be an agreement that holds until someone renumbers
 * a placeholder; calling the same four functions is an agreement that cannot come apart.
 */
export const draftKeys = {
  lexeme: (draft: ArticleDraft) => draft.id ?? placeholder("lexeme"),
  sense: (sense: SenseDraft, index: number) => sense.id ?? placeholder(`sense:${index}`),
  example: (example: ExampleDraft, senseIndex: number, index: number) =>
    example.id ?? placeholder(`example:${senseIndex}:${index}`),
  attestation: (attestation: AttestationDraft, index: number) =>
    attestation.id ?? placeholder(`attestation:${index}`)
};

function topicsFromNames(graph: VocabularyGraph, names: string[]): Topic[] {
  const stored = live(graph.topics);
  return names.map((name) => {
    const match = stored.find((topic) => topic.name.toLowerCase() === name.toLowerCase());
    // A name that matches nothing is still shown. The preview's job is to say what the document
    // says; refusing an unknown topic is `saveArticle`'s job, and it does it on the way out.
    return match ?? { ...UNSAVED, id: placeholder(`topic:${name}`), name, icon: null, order: 0 };
  });
}

/**
 * A draft as the article it would be once saved, in `vocabularyId`: the vocabulary it is being added
 * to, or the one the word it edits is in. The document names a language and never a vocabulary.
 */
export function articleFromDraft(graph: VocabularyGraph, draft: ArticleDraft, vocabularyId: string): Article {
  const lexemeId = draftKeys.lexeme(draft);
  const topics = topicsFromNames(graph, draft.topics);
  const vocabulary = vocabularyFor(graph, vocabularyId);
  const lexeme: Lexeme = {
    ...UNSAVED,
    id: lexemeId,
    vocabularyId,
    language: draft.language,
    headword: draft.headword,
    lemma: draft.lemma,
    reading: draft.reading,
    ipa: draft.ipa,
    pos: draft.pos,
    gender: draft.gender,
    register: draft.register,
    dialect: draft.dialect,
    emoji: draft.emoji,
    topicIds: topics.map((topic) => topic.id),
    status: draft.status,
    shortGloss: draft.shortGloss,
    primaryGloss: draft.primaryGloss,
    emotion: draft.emotion,
    notes: draft.notes
  };

  const promptsOf = (drafts: ArticleDraft["images"], senseId: string | null, path: string): ImagePrompt[] =>
    drafts.map((image, index) => ({
      ...UNSAVED,
      id: image.id ?? placeholder(`${path}:${index}`),
      lexemeId,
      senseId,
      exampleId: image.exampleId,
      // A draft is a proposal, so nothing has been attempted or refused yet.
      attempts: 0,
      failureReason: null,
      prompt: image.prompt,
      styleId: image.styleId,
      seed: image.seed,
      modelId: image.modelId,
      promptVersion: image.promptVersion,
      imageRef: image.imageRef,
      imageModelId: image.imageModelId
    }));

  return {
    lexeme,
    topics,
    // Document order throughout, not `byAge`: the placeholder timestamps are all equal, and the
    // order you wrote is the order you are reviewing.
    senses: draft.senses.map((senseDraft, senseIndex) => {
      const senseId = draftKeys.sense(senseDraft, senseIndex);
      const sense: Sense = {
        ...UNSAVED,
        id: senseId,
        lexemeId,
        definition: senseDraft.definition,
        definitionLang: senseDraft.definitionLang,
        glosses: senseDraft.glosses,
        domain: senseDraft.domain,
        emoji: senseDraft.emoji,
        order: senseDraft.order
      };
      return {
        sense,
        examples: senseDraft.examples.map((example, index): Example => ({
          ...UNSAVED,
          id: draftKeys.example(example, senseIndex, index),
          senseId,
          text: example.text,
          textLang: example.textLang,
          translation: example.translation,
          translationLang: example.translationLang,
          origin: example.origin,
          sourceAttestationId: example.sourceAttestationId,
          modelId: example.modelId,
          videoRef: example.videoRef,
          videoTitle: example.videoTitle,
          videoChannel: example.videoChannel,
          videoStart: example.videoStart,
          videoEnd: example.videoEnd,
          clipRef: example.clipRef,
          imageRef: example.imageRef,
          emotion: example.emotion,
          note: example.note,
          matchedForm: example.matchedForm,
          matchedTranslationForm: example.matchedTranslationForm
        })),
        images: promptsOf(senseDraft.images, senseId, `senseImage:${senseIndex}`)
      };
    }),
    attestations: draft.attestations.map((attestation, index): Attestation => ({
      ...UNSAVED,
      id: draftKeys.attestation(attestation, index),
      lexemeId,
      text: attestation.text,
      translation: attestation.translation,
      sourceUrl: attestation.sourceUrl,
      sourceTitle: attestation.sourceTitle,
      sourceKind: attestation.sourceKind,
      capturedAt: attestation.capturedAt,
      photoRef: attestation.photoRef,
      photoRegion: attestation.photoRegion
    })),
    images: promptsOf(draft.images, null, "image"),
    // A document cannot carry study state, so a proposal never has any to show.
    study: null,
    glossLangs: glossLanguagesFor(vocabulary, draft.language),
    notesLang: notesLanguageFor(vocabulary, draft.language),
    speechVariety: speechVariety(vocabulary, draft.language)
  };
}


/* ── loops ──────────────────────────────────────────────────────────────
   A loop is a rendered track over some of the owner's words. Everything the interface needs to show
   one is derived here: there is no title column, no status column, and no stored list of which words
   were eligible. */

/** The loops of one vocabulary, in the order the owner put them. */
export function loopsIn(graph: VocabularyGraph, vocabularyId: string): Loop[] {
  return live(graph.loops)
    .filter((loop) => loop.vocabularyId === vocabularyId)
    .sort((left, right) => left.position - right.position || left.id.localeCompare(right.id));
}

/** One loop's words, in the order they are heard. */
export function loopItemsOf(graph: VocabularyGraph, loopId: string): LoopItem[] {
  return live(graph.loopItems)
    .filter((item) => item.loopId === loopId)
    .sort((left, right) => left.position - right.position || left.id.localeCompare(right.id));
}

/** One loop's lines, in the order they are heard. */
export function loopCuesOf(graph: VocabularyGraph, loopId: string): LoopCue[] {
  return live(graph.loopCues)
    .filter((cue) => cue.loopId === loopId)
    .sort((left, right) => left.position - right.position || left.id.localeCompare(right.id));
}

/** What a player needs to play one loop: the loop, its words and its lines. */
export interface LoopTrack {
  loop: Loop;
  items: LoopItem[];
  cues: LoopCue[];
}

export function loopTrackOf(graph: VocabularyGraph, loop: Loop): LoopTrack {
  return { loop, items: loopItemsOf(graph, loop.id), cues: loopCuesOf(graph, loop.id) };
}

/** Whether a loop has been rendered. The absence of a reference is the whole of what says so. */
export function loopIsReady(loop: Loop): boolean {
  return Boolean(loop.audioRef);
}

/**
 * A name for a loop, derived from the words it teaches.
 *
 * There is no title column, for `shortGlossOf`'s reason: a stored second string is one more thing to
 * keep in step with the records that already say it. As many source words as fit, then a count of
 * what is left — so two loops over the same twelve words in a different order still read differently.
 */
export function loopTitle(graph: VocabularyGraph, loop: Loop, limit = 3): string {
  const items = loopItemsOf(graph, loop.id);
  if (!items.length) return "Empty loop";
  const named = items.slice(0, limit).map((item) => item.sourceText);
  const rest = items.length - named.length;
  return rest > 0 ? `${named.join(", ")} +${rest}` : named.join(", ");
}

/**
 * The beds the owner kept, newest first, one per piece of music.
 *
 * A favourite *is* its style and seed, so two records naming the same pair — kept twice, or from
 * two devices — are one favourite here. There is no uniqueness constraint to lean on instead: that
 * is the data rule for every replicated collection.
 */
export function favouriteBeds(graph: VocabularyGraph): Bed[] {
  const seen = new Set<string>();
  return live(graph.beds)
    .slice()
    .sort((left, right) => right.createdAt.localeCompare(left.createdAt) || left.id.localeCompare(right.id))
    .filter((bed) => {
      const key = `${bed.styleId}\u0000${bed.seed}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
}

/** The kept bed a loop's music is, if it is one: the same style and the same seed. */
export function bedOfLoop(graph: VocabularyGraph, loop: Loop): Bed | undefined {
  if (!loop.styleId) return undefined;
  return live(graph.beds).find((bed) => bed.styleId === loop.styleId && bed.seed === loop.seed);
}

/** A style's name in words: the generator's label where it gave one, else the id with its hyphens gone. */
export function styleLabel(families: readonly { id: string; label: string }[] | undefined, styleId: string | null): string {
  if (!styleId) return "No music yet";
  const named = families?.find((family) => family.id === styleId)?.label;
  if (named) return named;
  const words = styleId.replace(/-/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/**
 * Words a loop could be made from, sampled out of what is on screen.
 *
 * Eligibility is `primaryGloss`: `shortGloss` may carry several distinct meanings and a loop must
 * choose between them, so a word whose writer left it without one is simply not eligible — nothing
 * backfills it. The sample is deterministic given a seed so the same scope offers the same words
 * until something changes, which is what makes "Surprise me" repeatable rather than merely random.
 */
export function loopCandidates(graph: VocabularyGraph, query: ListQuery): Lexeme[] {
  // The words being learned only: one set aside goes into a loop when it is chosen by hand.
  const rows = new Set(visibleRows(graph, query).rows.map((row) => row.id));
  return live(graph.lexemes).filter((lexeme) => rows.has(lexeme.id) && loopEligible(graph, lexeme));
}

/** Whether one word can be in a loop: it has the single term a loop speaks. */
export function loopEligible(_graph: VocabularyGraph, lexeme: Lexeme): boolean {
  return Boolean(lexeme.primaryGloss?.trim());
}

/**
 * The sample a dialog sends. `candidates` is which words the kind can use — a loop's by default,
 * and a story's from the story dialog, which used to sample a loop's and so could send a story no
 * words at all from a scope full of words it could have used.
 */
export function sampleLexemeIds(
  graph: VocabularyGraph, query: ListQuery, count: number, seed = 0,
  candidatesOf: (graph: VocabularyGraph, query: ListQuery) => Lexeme[] = loopCandidates
): string[] {
  return shuffled(candidatesOf(graph, query), seed).slice(0, Math.max(count, 0)).map((lexeme) => lexeme.id);
}

/**
 * A small deterministic shuffle: xorshift over the seed, so the same list and seed give the same
 * order. Nothing here needs cryptographic quality, and `Math.random` would make it untestable.
 * Measured: thirty draws of twelve from 932 words cover the words exactly as often as chance says.
 */
function shuffled<T>(items: readonly T[], seed: number): T[] {
  let state = (seed || 1) >>> 0;
  const next = () => {
    state ^= state << 13; state >>>= 0;
    state ^= state >>> 17;
    state ^= state << 5; state >>>= 0;
    return state / 0x100000000;
  };
  const pool = items.slice();
  for (let index = pool.length - 1; index > 0; index -= 1) {
    const swap = Math.floor(next() * (index + 1));
    [pool[index], pool[swap]] = [pool[swap], pool[index]];
  }
  return pool;
}

/* ── drawing words to make something from ────────────────────────────────
   A make dialog draws its words here, and shows them before it sends them. **Words not used yet
   come first, under every order but two**: a draw sorts by how many live loops (or stories) a word
   is already in, fewest first, and only then by the order chosen. So each draw deals from a deck
   without putting cards back — every word in scope has its turn before any comes round again — and
   once all have been used the least used come round first. Counted per kind: a word already in a
   story is still new to loops. The two exceptions are Hard, where going over a hard word again is
   the point, so its use only breaks ties, and the selection, which is sent as chosen. */

/** The kind of thing being made, which is what a word's use is counted against. */
export type MadeKind = "loop" | "story";
/** How a draw is ordered once unused words have been put first. */
export type DrawOrder = "random" | "hard" | "rare" | "newest";

/** How many live loops (or stories) each word is in. A word in none is simply absent. */
export function usageCounts(graph: VocabularyGraph, kind: MadeKind): Map<string, number> {
  const made = new Set((kind === "loop" ? live(graph.loops) : live(graph.stories)).map((one) => one.id));
  const rows: { owner: string; lexemeId: string }[] = kind === "loop"
    ? live(graph.loopItems).map((item) => ({ owner: item.loopId, lexemeId: item.lexemeId }))
    : live(graph.storyWords).map((word) => ({ owner: word.storyId, lexemeId: word.lexemeId }));
  const seen = new Set<string>();
  const counts = new Map<string, number>();
  for (const row of rows) {
    const key = `${row.owner}\u0000${row.lexemeId}`;
    if (!made.has(row.owner) || seen.has(key)) continue;
    seen.add(key);
    counts.set(row.lexemeId, (counts.get(row.lexemeId) ?? 0) + 1);
  }
  return counts;
}

/** Whether Anki has said anything about any word here: Hard has nothing to order by until it has. */
export function hasReviewState(graph: VocabularyGraph, lexemes: readonly Lexeme[]): boolean {
  const ids = new Set(lexemes.map((lexeme) => lexeme.id));
  return live(graph.studyStates).some((state) => state.reps > 0 && ids.has(state.lexemeId));
}

export interface DrawInput {
  order: DrawOrder;
  usage: Map<string, number>;
  /** Zipf figure per word, lower is rarer; required for `rare`, and a word it lacks goes last. */
  rarity?: Readonly<Record<string, number>> | null;
  seed: number;
}

/**
 * Every candidate, in the order a draw takes them. Shuffled first, so whatever the keys leave tied
 * is decided by the seed rather than by graph order; `Array.prototype.sort` is stable.
 */
export function drawOrder(graph: VocabularyGraph, candidates: readonly Lexeme[], input: DrawInput): Lexeme[] {
  const used = (lexeme: Lexeme) => input.usage.get(lexeme.id) ?? 0;
  const study = new Map<string, StudyState | null>();
  const studyOf = (lexeme: Lexeme) => {
    if (!study.has(lexeme.id)) study.set(lexeme.id, studyStateOf(graph, lexeme.id));
    return study.get(lexeme.id) ?? null;
  };
  const reviewed = (lexeme: Lexeme) => {
    const state = studyOf(lexeme);
    return state && state.reps > 0 ? state : null;
  };
  const zipf = (lexeme: Lexeme) => input.rarity?.[lexeme.id] ?? Number.POSITIVE_INFINITY;
  const compare: Record<DrawOrder, (left: Lexeme, right: Lexeme) => number> = {
    random: (left, right) => used(left) - used(right),
    newest: (left, right) => used(left) - used(right) || right.createdAt.localeCompare(left.createdAt),
    rare: (left, right) => used(left) - used(right) || zipf(left) - zipf(right),
    hard: (left, right) =>
      (reviewed(right)?.difficulty ?? -1) - (reviewed(left)?.difficulty ?? -1)
      || (reviewed(right)?.lapses ?? -1) - (reviewed(left)?.lapses ?? -1)
      || used(left) - used(right)
  };
  return shuffled(candidates, input.seed).sort(compare[input.order]);
}

/**
 * The first `count` of an order, passing over the words the owner turned down — swapped out one at a
 * time, or all at once by drawing again. Turned-down words come back only when nothing else is left,
 * so a scope smaller than the count still fills it.
 */
export function drawWords(ordered: readonly Lexeme[], count: number, passed: ReadonlySet<string>): Lexeme[] {
  const fresh = ordered.filter((lexeme) => !passed.has(lexeme.id));
  const turnedDown = ordered.filter((lexeme) => passed.has(lexeme.id));
  return [...fresh, ...turnedDown].slice(0, Math.max(count, 0));
}

/** A bar of 4/4 at 100 BPM: the estimate before this replica holds any finished loop. */
const SECONDS_PER_BAR = 2.4;

function median(values: number[]): number | null {
  if (!values.length) return null;
  const sorted = values.slice().sort((left, right) => left - right);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

/**
 * What a word takes in a loop of this format, for the estimate a dialog shows beside its count.
 *
 * The median of the finished loops of this format when there are any, since that is what this
 * owner's loops actually took. Otherwise the generator's bars per word for the format, at the median
 * pace in seconds a bar of every finished loop of any format — tempo is the music's, not the format's —
 * or at 100 BPM when there is none. Null only when the format's bars are not known.
 */
export function loopSecondsPerWord(graph: VocabularyGraph, format: string, barsPerItem: Record<string, number> = {}): number | null {
  const items = new Map<string, number>();
  for (const item of live(graph.loopItems)) items.set(item.loopId, (items.get(item.loopId) ?? 0) + 1);
  const finished = live(graph.loops).filter((loop) => loop.durationSeconds && items.get(loop.id));
  const own = median(finished.filter((loop) => loop.format === format)
    .map((loop) => loop.durationSeconds! / items.get(loop.id)!));
  if (own !== null) return own;
  const bars = barsPerItem[format];
  if (!bars) return null;
  const pace = median(finished.filter((loop) => barsPerItem[loop.format])
    .map((loop) => loop.durationSeconds! / (items.get(loop.id)! * barsPerItem[loop.format])));
  return bars * (pace ?? SECONDS_PER_BAR);
}

/* ── playing a loop ──────────────────────────────────────────────────────
   What the player draws at one instant, derived and never stored. Pure, so the whole of the
   reveal rule can be tested without an audio element — and so that dragging the line backwards
   withholds an answer again rather than leaving it up because it was once shown. */

/** One line as a card shows it: a line said several times — a drill's word — is one row. */
export interface LoopCardLine {
  text: string;
  language: string;
  role: "native" | "guide";
  side: "source" | "target" | null;
  /** When it is first said, which is when it may be drawn. */
  heard: number;
  /** Every time it is said, for the mark. */
  starts: number[];
}

/** What the player shows together: one `group` of a loop's lines. */
export interface LoopCard {
  group: number;
  section: string;
  kind: string;
  /** The word the card belongs to, or null for a card of no word — an intro, a story line. */
  loopItemId: string | null;
  start: number;
  lines: LoopCardLine[];
}

/** A loop's lines, as the cards the player draws — one per group, in the order heard. */
export function loopCards(cues: readonly LoopCue[]): LoopCard[] {
  const cards: LoopCard[] = [];
  for (const cue of cues) {
    let card = cards[cards.length - 1];
    if (!card || card.group !== cue.group) {
      card = { group: cue.group, section: cue.section, kind: cue.kind, loopItemId: cue.loopItemId, start: cue.startSeconds, lines: [] };
      cards.push(card);
    }
    const same = card.lines.find((line) => line.text === cue.text && line.language === cue.language);
    if (same) same.starts.push(cue.startSeconds);
    else card.lines.push({ text: cue.text, language: cue.language, role: cue.role, side: cue.side, heard: cue.startSeconds, starts: [cue.startSeconds] });
  }
  return cards;
}

export interface LoopMoment {
  /** Which card is showing, or -1 before the first line. */
  card: number;
  /** Which of its lines was said most recently — what the mark follows — or -1. */
  sounding: number;
}

/**
 * What the player marks at one instant.
 *
 * The gap after a card belongs to it until the next begins, so a card does not go dark while its bed
 * plays on. `sounding` is the line most recently said rather than the one making sound this
 * millisecond: a word is half a second long every few, and a mark that blinked for half a second
 * would be unreadable at a glance — which is the whole way this screen is used.
 */
export function loopMomentAt(cards: readonly LoopCard[], at: number): LoopMoment {
  let card = -1;
  cards.forEach((one, index) => { if (at >= one.start) card = index; });
  if (card < 0) return { card, sounding: -1 };
  let sounding = -1;
  let latest = -Infinity;
  cards[card].lines.forEach((line, index) => {
    for (const start of line.starts) if (start <= at && start >= latest) { latest = start; sounding = index; }
  });
  return { card, sounding };
}

/**
 * Whether a line may be drawn yet. **Within a card, nothing after its first line is drawn before it
 * has been said**: a translation not before it is spoken, a quiz's answer not before it is given, an
 * example's meaning not before it is heard. The first line is the question, and is always there.
 */
export function loopLineShown(card: LoopCard, index: number, at: number): boolean {
  return index === 0 || at >= card.lines[index].heard;
}

/** The word a loop is on at one instant: the card's, else the last word whose block has begun. */
export function loopWordAt(items: readonly LoopItem[], cards: readonly LoopCard[], at: number): LoopItem | null {
  const card = cards[loopMomentAt(cards, at).card];
  const own = card?.loopItemId ? items.find((item) => item.id === card.loopItemId) : undefined;
  if (own) return own;
  let latest: LoopItem | null = null;
  for (const item of items) if (at >= item.startSeconds) latest = item;
  return latest;
}

/** A format's name in words: the generator's label where it gave one, else the id made readable. */
export function formatLabel(formats: readonly { id: string; label: string }[] | undefined, formatId: string): string {
  const named = formats?.find((format) => format.id === formatId)?.label;
  if (named) return named;
  const words = formatId.replace(/-/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/* ── stories ────────────────────────────────────────────────────────────
   A story is a handful of words told back as a short illustrated tale. As with a loop, everything
   the interface shows is derived: there is no status column and no stored list of marks. */

/** The stories of one vocabulary, in the order the owner put them. */
export function storiesIn(graph: VocabularyGraph, vocabularyId: string): Story[] {
  return live(graph.stories)
    .filter((story) => story.vocabularyId === vocabularyId)
    .sort((left, right) => left.position - right.position || left.id.localeCompare(right.id));
}

/** One story's parts, in reading order. */
export function storyPartsOf(graph: VocabularyGraph, storyId: string): StoryPart[] {
  return live(graph.storyParts)
    .filter((part) => part.storyId === storyId)
    .sort((left, right) => left.position - right.position || left.id.localeCompare(right.id));
}

/** One story's words, in the order they were asked for. */
export function storyWordsOf(graph: VocabularyGraph, storyId: string): StoryWord[] {
  return live(graph.storyWords)
    .filter((word) => word.storyId === storyId)
    .sort((left, right) => left.position - right.position || left.id.localeCompare(right.id));
}

/* ── the made lists ──
   Loops and stories are listed the same way: in one of a few orders, and — while the surface's search
   has something in it — only those with a word that matches, each with the words that did, so a row
   never turns up with no visible reason. What is searched is the *words*: as the loop said them or
   the story used them, what they mean there, and the word as you hold it (headword, lemma, reading
   and glosses). Not its definitions, which mention other words and would match for no reason the
   row could show. */

/** The orders a made list offers. Least played rather than most: it is there for variety. */
export type MadeSort = "recent" | "hard" | "rare" | "least";
export const MADE_SORTS: readonly MadeSort[] = ["recent", "hard", "rare", "least"];

/** A word a loop or a story was made from: as it was said or used, and what it means there. */
export interface MadeWord {
  lexemeId: string;
  source: string;
  target: string;
}

export interface MadeQuery {
  vocabularyId: string;
  query: string;
  sort: MadeSort;
  /** Zipf figure per word, lower is rarer (`GET /words/rarity`); without it Rarest has nothing to go by. */
  rarity?: Readonly<Record<string, number>> | null;
  /** How often each loop or story has been played (`playCounts`); what Least played reads. */
  plays?: ReadonlyMap<string, number>;
}

/**
 * **Starred lead, archived fold**: in every order the starred rows come first, then the rest (in a
 * search, each with the rows that match exactly as typed before those that match in plain letters), and the
 * archived ones are a list of their own, sorted the same, that the surface folds away at its foot.
 */
export interface MadeList<T> {
  rows: T[];
  archived: T[];
  /** For each row a search kept, the words that matched. Empty while nothing is searched. */
  matches: ReadonlyMap<string, MadeWord[]>;
}

type Searchable = MadeWord & { also: string[] };

export function madeLoops(graph: VocabularyGraph, query: MadeQuery): MadeList<Loop> {
  const words = new Map<string, Searchable[]>();
  for (const item of live(graph.loopItems).sort((left, right) => left.position - right.position)) {
    const list = words.get(item.loopId) ?? [];
    list.push({ lexemeId: item.lexemeId, source: item.sourceText, target: item.targetText, also: [] });
    words.set(item.loopId, list);
  }
  return madeRows(graph, loopsIn(graph, query.vocabularyId), words, query);
}

export function madeStories(graph: VocabularyGraph, query: MadeQuery): MadeList<Story> {
  const words = new Map<string, Searchable[]>();
  for (const word of live(graph.storyWords).sort((left, right) => left.position - right.position)) {
    const list = words.get(word.storyId) ?? [];
    list.push({
      lexemeId: word.lexemeId, source: word.sourceText, target: word.translationForms.join(", "),
      also: [...word.forms, ...word.translationForms]
    });
    words.set(word.storyId, list);
  }
  return madeRows(graph, storiesIn(graph, query.vocabularyId), words, query);
}

function madeRows<T extends { id: string; createdAt: string; starred: boolean; archived: boolean }>(
  graph: VocabularyGraph, all: T[], words: Map<string, Searchable[]>, { query, sort, rarity, plays }: MadeQuery
): MadeList<T> {
  const find = finder(query);
  const exact = new Set<string>();
  const matches = new Map<string, MadeWord[]>();
  let rows = all;
  if (find) {
    const held = heldWordText(graph);
    rows = all.filter((one) => {
      const hits = (words.get(one.id) ?? []).filter((word) => {
        const found = find([word.source, word.target, ...word.also, held.get(word.lexemeId) ?? ""].join(" "));
        if (found?.typed) exact.add(one.id);
        return found !== null;
      });
      if (hits.length) matches.set(one.id, hits.map(({ lexemeId, source, target }) => ({ lexemeId, source, target })));
      return hits.length > 0;
    });
  }
  const recent = (left: T, right: T) => right.createdAt.localeCompare(left.createdAt);
  /* A mean over the words that have a figure; a row with none has nothing to sort by and goes last. */
  const scored = (figure: (lexemeId: string) => number | null, highFirst: boolean) => {
    const score = new Map(rows.map((one) => {
      const known = (words.get(one.id) ?? []).map((word) => figure(word.lexemeId)).filter((n): n is number => n !== null);
      return [one.id, known.length ? known.reduce((a, b) => a + b, 0) / known.length : null] as const;
    }));
    return (left: T, right: T) => {
      const a = score.get(left.id) ?? null;
      const b = score.get(right.id) ?? null;
      if (a === null || b === null) return a === b ? recent(left, right) : a === null ? 1 : -1;
      return (highFirst ? b - a : a - b) || recent(left, right);
    };
  };
  let order = recent;
  if (sort === "hard") {
    const difficulty = reviewedDifficulty(graph);
    order = scored((id) => difficulty.get(id) ?? null, true);
  } else if (sort === "rare" && rarity) {
    order = scored((id) => rarity[id] ?? null, false);
  } else if (sort === "least") {
    const played = (one: T) => plays?.get(one.id) ?? 0;
    order = (left, right) => played(left) - played(right) || recent(left, right);
  }
  const sorted = rows.slice().sort((left, right) => Number(exact.has(right.id)) - Number(exact.has(left.id)) || order(left, right));
  const kept = sorted.filter((one) => !one.archived);
  return {
    rows: [...kept.filter((one) => one.starred), ...kept.filter((one) => !one.starred)],
    archived: sorted.filter((one) => one.archived),
    matches
  };
}

/**
 * How often each loop and story has been played: the replica's plays and the ones still waiting on
 * this device to be sent, which count the moment they happen (`plays.ts`). Counted, never stored.
 */
export function playCounts(graph: VocabularyGraph, pending: readonly Play[] = []): Map<string, number> {
  const counts = new Map<string, number>();
  const seen = new Set<string>();
  for (const play of [...live(graph.plays), ...pending]) {
    if (seen.has(play.id)) continue;
    seen.add(play.id);
    const id = play.loopId ?? play.storyId;
    if (id) counts.set(id, (counts.get(id) ?? 0) + 1);
  }
  return counts;
}

/** Each word you hold as text a made-list search reads: headword, lemma, reading, short gloss, glosses. */
function heldWordText(graph: VocabularyGraph): Map<string, string> {
  const glosses = new Map<string, string[]>();
  for (const sense of live(graph.senses)) {
    const list = glosses.get(sense.lexemeId) ?? [];
    list.push(...sense.glosses.flatMap((gloss) => gloss.terms));
    glosses.set(sense.lexemeId, list);
  }
  return new Map(live(graph.lexemes).map((lexeme) => [lexeme.id, [
    lexeme.headword, lexeme.lemma, searchableReading(lexeme), lexeme.shortGloss ?? "", ...(glosses.get(lexeme.id) ?? [])
  ].join(" ")]));
}

/** Anki's difficulty for each word it has reviewed, from the word's weakest reviewed card. */
function reviewedDifficulty(graph: VocabularyGraph): Map<string, number> {
  const byWord = new Map<string, StudyState[]>();
  for (const state of live(graph.studyStates)) {
    if (state.reps <= 0) continue;
    const list = byWord.get(state.lexemeId) ?? [];
    list.push(state);
    byWord.set(state.lexemeId, list);
  }
  return new Map([...byWord].map(([id, states]) => [id, weakestOf(states)!.difficulty]));
}

/**
 * Whether a story has been written. Having no parts is the whole of what says it has not.
 *
 * `loopIsReady`'s counterpart, and derived for the same reason: a status column would be a fifth
 * fact to keep in step with four that already say all of it.
 */
export function storyIsWritten(graph: VocabularyGraph, storyId: string): boolean {
  return storyPartsOf(graph, storyId).length > 0;
}

/** How many of a story's pictures have been drawn, out of how many parts. */
export function storyPictures(graph: VocabularyGraph, storyId: string): { drawn: number; total: number } {
  const parts = storyPartsOf(graph, storyId);
  return { drawn: parts.filter((part) => part.imageRef).length, total: parts.length };
}

/**
 * A name for a story: its own title once it has one, else the words it was asked to teach.
 *
 * Unlike a loop, a story *does* have a title — it is a thing the writer produced, not a string
 * derived to stand in for one. Before it is written there is no title to show, and the words are
 * the only honest description of what was asked for.
 */
export function storyTitle(graph: VocabularyGraph, story: Story, limit = 3): string {
  const title = story.title?.trim();
  if (title) return title;
  const words = storyWordsOf(graph, story.id);
  if (!words.length) return "Empty story";
  const named = words.slice(0, limit).map((word) => word.sourceText);
  const rest = words.length - named.length;
  return rest > 0 ? `${named.join(", ")} +${rest}` : named.join(", ");
}

/** One line of the story's closing page: a word it was asked to teach. */
export interface StoryWordEntry {
  lexemeId: string;
  /** As it was asked for — the same text the story's row in the list shows. */
  headword: string;
  emoji: string;
  /** The word's own list line, in the language the story is translated into. Empty if it has none. */
  gloss: string;
  /** False for a word the writer could not work in: asked for and honestly not used. */
  used: boolean;
}

/**
 * The words a story was made from, for the page at its end.
 *
 * Each is looked up among **all** lexemes, tombstones included, for the reason `domain.ts` states for
 * the reference itself: a word deleted since the story was written is still a word the story taught,
 * and the page should say so rather than lose a line. Its emoji and gloss then come from the record
 * that is left, and a lexeme that is gone altogether leaves the words the story kept on its own.
 */
export function storyWordEntries(graph: VocabularyGraph, storyId: string): StoryWordEntry[] {
  const held = new Map(graph.lexemes.map((lexeme) => [lexeme.id, lexeme]));
  return storyWordsOf(graph, storyId).map((word) => {
    const lexeme = held.get(word.lexemeId);
    return {
      lexemeId: word.lexemeId,
      headword: word.sourceText,
      emoji: lexeme?.emoji || "📄",
      gloss: lexeme ? shortGlossOf(graph, lexeme) : "",
      used: word.forms.length > 0
    };
  });
}

/**
 * Words a story could be built from, sampled out of what is on screen.
 *
 * Eligibility is deliberately **weaker than a loop's**: a loop speaks one term on a beat and so
 * needs `primaryGloss`, while a story only needs to know roughly what a word means and can read
 * that from `shortGloss` or a sense. So a word that cannot be in a loop can still be in a story,
 * which is most of the vocabulary.
 */
export function storyCandidates(graph: VocabularyGraph, query: ListQuery): Lexeme[] {
  const rows = new Set(visibleRows(graph, query).rows.map((row) => row.id));
  return live(graph.lexemes).filter((lexeme) => rows.has(lexeme.id) && storyEligible(graph, lexeme));
}

/** Whether one word can be in a story: something says roughly what it means. */
export function storyEligible(graph: VocabularyGraph, lexeme: Lexeme): boolean {
  return Boolean(lexeme.shortGloss?.trim() || lexeme.primaryGloss?.trim()
    || effectiveShortGloss(graph, lexeme.id));
}

/* ── the selection ───────────────────────────────────────────────────────
   Words picked by hand to make something from. Which ids are selected is `wordSelection.ts`'s,
   kept on this device; what they are is read here, from the replica, every time. */

/** One selected word, as the selection bar, its list and the make dialogs draw it. */
export interface SelectedWord {
  id: string;
  headword: string;
  emoji: string | null;
  shortGloss: string;
  lexeme: Lexeme;
}

/**
 * The selected words that still exist in this vocabulary, in the order they were chosen. A word
 * deleted since, or one whose id this replica does not hold, simply is not here: nothing repairs the
 * stored selection, because nothing needs to.
 */
export function selectedWords(graph: VocabularyGraph, vocabularyId: string, ids: readonly string[]): SelectedWord[] {
  const byId = new Map(live(graph.lexemes).map((lexeme) => [lexeme.id, lexeme]));
  return ids.flatMap((id) => {
    const lexeme = byId.get(id);
    if (!lexeme || lexeme.vocabularyId !== vocabularyId) return [];
    return [{ id, headword: lexeme.headword, emoji: lexeme.emoji, shortGloss: shortGlossOf(graph, lexeme), lexeme }];
  });
}

/** A selected word as a make dialog shows it: used, or left out and why. */
export interface ChosenWord extends SelectedWord {
  /** Empty when the word will be sent; otherwise the reason it will not be. */
  skip: string;
}

/**
 * What a dialog will send from the selection: every word, in order, each either used or left out
 * with a reason — one the kind cannot use, or one past the kind's limit, where the first chosen
 * are the ones used. The dialog draws exactly this, so what is undimmed is exactly what is sent.
 */
export function chosenFor(
  graph: VocabularyGraph, words: readonly SelectedWord[],
  rule: { eligible(graph: VocabularyGraph, lexeme: Lexeme): boolean; why: string; max: number; noun: string }
): ChosenWord[] {
  let used = 0;
  return words.map((word) => {
    if (!rule.eligible(graph, word.lexeme)) return { ...word, skip: rule.why };
    used += 1;
    return { ...word, skip: used > rule.max ? `a ${rule.noun} takes at most ${rule.max}` : "" };
  });
}

/** One run of a story's text: plain, or one of the words the story was asked to teach. */
export interface StorySpan {
  text: string;
  /** The word this run is a form of, when it is one. */
  lexemeId: string | null;
}

/**
 * A part's text, split into the runs the reader draws — the target words marked, the rest plain.
 *
 * **Marks are found rather than stored**, and that is the design. The writer reports the surface
 * forms it actually wrote and the server verifies each one appears in the text and is a form of the
 * word it was reported against; this then locates them. Putting markers in the text itself would
 * leak them into the translation, into anything that reads the story aloud, and into every diff.
 *
 * A form that cannot be found simply is not marked — degraded, never broken. Longest forms are
 * matched first so `asombrosos` wins over `asombroso`, and matching is accent- and case-insensitive
 * because a word at the start of a sentence is capitalised and is still the word. Arabic and Hebrew
 * are written with or without their short vowels, so those marks are not compared either (`fold`).
 *
 * Only whole words are marked: `pan` must not light up the middle of `panadería`. Where a word ends
 * is the browser's word segmenter's to say, because a non-letter on both sides says nothing in Thai,
 * Chinese or Japanese, written without spaces; a Korean word may be followed by its particle
 * (`고양이가`), and an Arabic or Hebrew one preceded by its prefixes, which are marked with it
 * (`الكلب`). The server checks a form the same way, as near as it can (`stories/marks.py`).
 *
 * `field` says which language is being searched: the forms the story was written with, or the words
 * the translator reported for its translation. The same rules serve both, because they are the same
 * problem — a string the server has already checked is in the text.
 */
export function storySpans(
  text: string, words: StoryWord[], field: "forms" | "translationForms" = "forms"
): StorySpan[] {
  const wanted: { form: string; lexemeId: string }[] = [];
  words.forEach((word) => word[field].forEach((form) => {
    const trimmed = form.trim();
    if (trimmed) wanted.push({ form: trimmed, lexemeId: word.lexemeId });
  }));
  if (!wanted.length) return [{ text, lexemeId: null }];
  // Longest first, so a longer form is never pre-empted by a shorter one it contains.
  wanted.sort((left, right) => right.form.length - left.form.length);

  const { flat, at } = fold(text);
  const breaks = wordBreaks(text);
  // Where each marked run starts in `text`, and how long it is there.
  const claimed: ({ lexemeId: string; length: number } | null)[] = new Array(text.length).fill(null);
  const taken = new Array(text.length).fill(false);

  wanted.forEach(({ form, lexemeId }) => {
    const needle = fold(form).flat;
    if (!needle) return;
    for (let found = flat.indexOf(needle); found >= 0; found = flat.indexOf(needle, found + 1)) {
      const end = at[found + needle.length];
      const start = markStart(text, at[found], end, breaks);
      if (start === null) continue;
      if (taken.slice(start, end).some(Boolean)) continue;
      for (let index = start; index < end; index += 1) taken[index] = true;
      claimed[start] = { lexemeId, length: end - start };
    }
  });

  const spans: StorySpan[] = [];
  let index = 0;
  let plain = "";
  while (index < text.length) {
    const mark = claimed[index];
    if (!mark) { plain += text[index]; index += 1; continue; }
    if (plain) { spans.push({ text: plain, lexemeId: null }); plain = ""; }
    spans.push({ text: text.slice(index, index + mark.length), lexemeId: mark.lexemeId });
    index += mark.length;
  }
  if (plain) spans.push({ text: plain, lexemeId: null });
  return spans;
}

/** The runs of one passage of a part read aloud, or of the whole text when there are no passages. */
export interface SegmentRun {
  /** Index into the part's `audioSegments`, or null when the text has none to mark. */
  segment: number | null;
  spans: StorySpan[];
}

/**
 * A part's text as `storySpans` draws it, grouped by the passage each run belongs to.
 *
 * A passage's place in the text is the lengths of the passages before it — they join back to `text`
 * exactly, which is the server's guarantee and is checked here rather than trusted: passages that do
 * *not* join to this text (a recording made from words that have since changed, or none at all) give
 * one ungrouped run, and the reader is then exactly what it was before anything was read aloud.
 * A marked word that straddles two passages is cut at the seam and each half keeps its mark.
 */
export function segmentSpans(text: string, words: StoryWord[], segments: AudioSegment[]): SegmentRun[] {
  const spans = storySpans(text, words);
  // One passage is the whole part: there is nothing to tell it from, so there is nothing to tap.
  if (segments.length < 2 || segments.map((one) => one.text).join("") !== text) {
    return [{ segment: null, spans }];
  }
  const ends: number[] = [];
  segments.reduce((at, one) => { ends.push(at + one.text.length); return at + one.text.length; }, 0);

  const runs: SegmentRun[] = segments.map((_, index) => ({ segment: index, spans: [] }));
  let at = 0;
  spans.forEach((span) => {
    let from = 0;
    while (from < span.text.length) {
      let segment = ends.findIndex((end) => at + from < end);
      if (segment < 0) segment = ends.length - 1;
      const room = ends[segment] - (at + from);
      const part = span.text.slice(from, from + room);
      runs[segment].spans.push({ text: part, lexemeId: span.lexemeId });
      from += part.length;
    }
    at += span.text.length;
  });
  return runs.filter((run) => run.spans.length > 0);
}

/**
 * `value` lowercased, without accents or optional vowel marks, and for each of its UTF-16 units the
 * index in `value` it came from (one more entry, `value.length`, closes the last) — so a match in the
 * folded text is cut from the original exactly as it is written there, marks and all.
 */
function fold(value: string): { flat: string; at: number[] } {
  let flat = "";
  const at: number[] = [];
  let index = 0;
  for (const character of value) {
    if (!OPTIONAL_MARK.test(character)) {
      const stripped = character.normalize("NFD").replace(/\p{Mn}/gu, "");
      // A letter that is not one base and its marks is left exactly as it was.
      const bare = (stripped.length === 1 ? stripped : character).toLowerCase();
      flat += bare;
      for (let unit = 0; unit < bare.length; unit += 1) at.push(index);
    }
    index += character.length;
  }
  at.push(value.length);
  return { flat, at };
}

let wordSegmenter: Intl.Segmenter | null | undefined;

/** Where the browser's word segmenter puts a word boundary in `text`, or null where it has none. */
function wordBreaks(text: string): Set<number> | null {
  if (wordSegmenter === undefined) {
    try {
      wordSegmenter = typeof Intl !== "undefined" && "Segmenter" in Intl
        ? new Intl.Segmenter(undefined, { granularity: "word" }) : null;
    } catch {
      wordSegmenter = null;
    }
  }
  if (!wordSegmenter) return null;
  const breaks = new Set<number>([text.length]);
  for (const segment of wordSegmenter.segment(text)) breaks.add(segment.index);
  return breaks;
}

const HANGUL = /\p{Script=Hangul}/u;

/**
 * Where the mark of a form found at [start, end) of `text` begins, or null when the form is part of a
 * longer word. A form behind its Arabic or Hebrew prefixes marks the whole written word from its
 * first letter (`الكلب`, not `ال` + `كلب`): a bold run that starts inside a word breaks the joining of
 * its letters, and the prefix's `ل` is drawn in its final shape, cut off from the rest.
 */
function markStart(text: string, start: number, end: number, breaks: Set<number> | null): number | null {
  const before = characterBefore(text, start);
  const opens = !isWordish(before) || (breaks?.has(start) ?? false);
  const from = opens ? start : prefixedFrom(text, start);
  if (from === null) return null;
  const after = characterAt(text, end);
  if (!isWordish(after) || (breaks?.has(end) ?? false)) return from;
  // A Korean word is followed by its particle or ending with no space between them.
  return HANGUL.test(after ?? "") && HANGUL.test(characterBefore(text, end) ?? "") ? from : null;
}

// What Arabic and Hebrew write onto the front of a word: Arabic's "and"/"so" (و ف), "with", "like",
// "to" (ب ك ل), the future's س and the article ال, with ل + ال written لل; Hebrew's ו ה ב כ ל מ ש, up
// to three. Compared folded, so with or without their vowels. Mirrored in `stories/marks.py`.
const PROCLITIC = /^(?:[\u0648\u0641]?(?:[\u0628\u0643\u0644]?\u0627\u0644|\u0644\u0644|[\u0628\u0643\u0644\u0633])?|[\u05D5\u05D4\u05D1\u05DB\u05DC\u05DE\u05E9]{1,3})$/u;

/** Where the word holding `start` begins, when its letters before `start` are only its prefixes. */
function prefixedFrom(text: string, start: number): number | null {
  let begin = start;
  for (let previous = characterBefore(text, begin); isWordish(previous); previous = characterBefore(text, begin)) {
    begin -= previous!.length;
  }
  const prefix = fold(text.slice(begin, start)).flat;
  return prefix.length > 0 && PROCLITIC.test(prefix) ? begin : null;
}

function characterBefore(text: string, index: number): string | undefined {
  if (index <= 0) return undefined;
  const low = text.charCodeAt(index - 1);
  const pair = index >= 2 && low >= 0xdc00 && low <= 0xdfff;
  return text.slice(pair ? index - 2 : index - 1, index);
}

function characterAt(text: string, index: number): string | undefined {
  if (index >= text.length) return undefined;
  return String.fromCodePoint(text.codePointAt(index) ?? 0);
}

function isWordish(character: string | undefined): boolean {
  return character !== undefined && /[\p{L}\p{M}\p{N}]/u.test(character);
}

/** What a voice is heard reading in Settings: something of the owner's own, and how it should sound. */
export interface VoiceSample {
  text: string;
  emotion: string | null;
}

/* Long enough for any real example; a paragraph would only cost more to hear. */
const SAMPLE_LIMIT = 240;

/**
 * What a voice reads when it is auditioned for `locale`, `es-AR` or a bare `es`.
 *
 * A vocabulary's own voice reads the newest example written in a vocabulary of that variety, with its
 * emotion, or failing that the newest word; while there is none, the same from the language's other
 * vocabularies, since a voice is often chosen before the first word is added. A loop's **guide** says the translations, so its voice reads the
 * newest example translated *into* the language — which is there even when no vocabulary is kept in
 * it — and falls back the same way. Newest rather than fixed so it is in the variety being learned;
 * the text is part of what a played sample is kept under, so a new example is simply heard next time.
 * Null when there is nothing in the language at all.
 */
export function voiceSample(graph: VocabularyGraph, locale: string, role: "native" | "guide"): VoiceSample | null {
  const language = withoutRegion(locale);
  const speaks = (tag: string | null) => tag === locale || (tag !== null && withoutRegion(tag) === language);
  const ofVariety = new Set(graph.vocabularies.filter((one) => !one.deleted && localeOf(one) === locale).map((one) => one.id));
  const lexemes = new Map(graph.lexemes.filter((lexeme) => !lexeme.deleted).map((lexeme) => [lexeme.id, lexeme]));
  const senses = new Map(graph.senses.filter((sense) => !sense.deleted && lexemes.has(sense.lexemeId)).map((sense) => [sense.id, sense]));
  const newest = <T extends { editedAt: string }>(records: T[]): T | undefined =>
    records.reduce<T | undefined>((best, record) => !best || record.editedAt > best.editedAt ? record : best, undefined);
  const live = graph.examples.filter((example) => !example.deleted && senses.has(example.senseId));
  const fits = (text: string | null): text is string => Boolean(text?.trim()) && text!.length <= SAMPLE_LIMIT;

  if (role === "guide") {
    const translated = newest(live.filter((example) => speaks(example.translationLang) && fits(example.translation)));
    if (translated) return { text: translated.translation!, emotion: translated.emotion };
  }
  const words = [...lexemes.values()].filter((lexeme) => speaks(lexeme.language));
  const own = words.filter((lexeme) => ofVariety.has(lexeme.vocabularyId));
  for (const from of [own, words]) {
    const ids = new Set(from.map((lexeme) => lexeme.id));
    const example = newest(live.filter((one) => speaks(one.textLang) && ids.has(senses.get(one.senseId)!.lexemeId) && fits(one.text)));
    if (example) return { text: example.text, emotion: example.emotion };
    const word = newest(from);
    if (word) return { text: word.headword, emotion: null };
  }
  return null;
}
