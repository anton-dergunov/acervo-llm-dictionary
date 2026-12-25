/**
 * What a Chinese character or a kanji is made of, and the measure word a noun takes
 * (`docs/features/articles.md`, "The character card" and "Measure words").
 *
 * Both are looked up in tables that ship in the web build, each made by the script beside it, so they
 * work offline, reach every word already saved, and are never asked of a model. They are files fetched
 * when first needed rather than modules, which keeps most of a megabyte out of the bundle.
 */

import type { Lexeme } from "../domain";
import { isJapanese } from "../furigana";
import { isMandarin } from "../languages";
import { accentedPinyin, pinyinSyllables, tonelessSyllable } from "../pinyin";
import { hanCharacters } from "../writing/strokeData";
import kanjiUrl from "./kanji.json?url";
import measuresUrl from "./measureWords.json?url";
import partsUrl from "./parts.json?url";

export type Role = "meaning" | "sound" | "both";

export interface Part {
  character: string;
  /** Null where the sources do not say, or do not agree. */
  role: Role | null;
  /** How often the character has it: 木 twice in 林. */
  times: number;
  /** The strokes of the character that draw it. */
  strokes: number[];
  reading: string;
  meaning: string;
}

export interface CharacterParts {
  character: string;
  reading: string;
  meaning: string;
  parts: Part[];
  /** The form a Japanese simplified kanji was made from (売 from 賣), or null. */
  oldForm: string | null;
}

export interface MeasureWord {
  character: string;
  reading: string;
  /** What `measureNotes.ts` knows it by, whichever script it is shown in. */
  key: string;
}

/**
 * The reading (Pinyin, or a kanji's on and kun readings), meaning, parts, a role letter for each part, and
 * for each stroke the part it belongs to; a Japanese simplified kanji has its old form after them.
 */
type PartsRow = [string, string, string, string, string, string?];
export interface PartsTable { characters: Record<string, PartsRow> }
/** Traditional, simplified, numbered Pinyin, and the measure words the same way. */
export interface MeasuresTable { words: [string, string, string, [string, string, string][]][] }

const ROLES: Record<string, Role> = { s: "meaning", p: "sound", b: "both" };

export function partsIn(table: PartsTable, character: string): CharacterParts | null {
  const row = Object.hasOwn(table.characters, character) ? table.characters[character] : null;
  if (!row) return null;
  const [reading, meaning, letters, roles, strokes, oldForm] = row;
  const parts: Part[] = [];
  Array.from(letters).forEach((letter, index) => {
    const mine = [...strokes].flatMap((digit, stroke) => (digit === String(index) ? [stroke] : []));
    const role = ROLES[roles[index]] ?? null;
    const same = parts.find((part) => part.character === letter && part.role === role);
    if (same) {
      same.times += 1;
      same.strokes.push(...mine);
      return;
    }
    const own = table.characters[letter];
    parts.push({ character: letter, role, times: 1, strokes: mine, reading: own?.[0] ?? "", meaning: own?.[1] ?? "" });
  });
  return { character, reading, meaning, parts, oldForm: oldForm ?? null };
}

type MeasureIndex = Map<string, MeasuresTable["words"]>;

export function indexMeasures(table: MeasuresTable): MeasureIndex {
  const index: MeasureIndex = new Map();
  for (const word of table.words) {
    for (const form of new Set([word[0], word[1]])) index.set(form, [...index.get(form) ?? [], word]);
  }
  return index;
}

/** Whether two readings are one word's: the same syllables and tones, a neutral tone matching any. */
function sameReading(left: string, right: string): boolean {
  const a = pinyinSyllables(left);
  const b = pinyinSyllables(right);
  return Boolean(a && b && a.length === b.length && a.every((one, at) =>
    tonelessSyllable(one) === tonelessSyllable(b[at]) && (one.tone === b[at].tone || one.tone === 5 || b[at].tone === 5)));
}

const TRADITIONAL = /-(hant|tw|hk|mo)\b/i;

export function measuresIn(index: MeasureIndex, lexeme: Pick<Lexeme, "language" | "headword" | "reading" | "pos">): MeasureWord[] {
  if (lexeme.pos !== "noun" || !isMandarin(lexeme.language)) return [];
  const headword = lexeme.headword.trim();
  const entries = index.get(headword) ?? [];
  const entry = lexeme.reading
    ? entries.find((one) => sameReading(lexeme.reading!, one[2]))
    : entries.length === 1 ? entries[0] : undefined;
  if (!entry) return [];
  // In the script the word is written in; a word that is the same in both follows its language's.
  const traditional = entry[0] === entry[1] ? TRADITIONAL.test(lexeme.language) : headword === entry[0];
  return entry[3].map(([old, simple, reading]) => ({
    character: traditional ? old : simple, reading: accentedPinyin(reading), key: `${simple} ${reading}`
  }));
}

/* ── loading ─────────────────────────────────────────────────────────── */

async function read<T>(url: string): Promise<T> {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`The character table could not be read (${answer.status}).`);
  return await answer.json() as T;
}

/**
 * The characters of a word that a card can be opened on, in order: its Han characters, without 々, which
 * only repeats the one before it.
 */
export function cardCharacters(text: string): string[] {
  return hanCharacters(text).filter((one) => one !== "々");
}

const partsTables = new Map<string, Promise<PartsTable>>();

/** Whether a word's language has a table of its characters' parts: Mandarin's, or Japanese kanji's. */
export function hasCharacterParts(language: string): boolean {
  return isMandarin(language) || isJapanese(language);
}

/** A character as a word of the language reads it: the kanji table for Japanese, the Chinese one otherwise. */
export function characterParts(character: string, language: string): Promise<CharacterParts | null> {
  const url = isJapanese(language) ? kanjiUrl : partsUrl;
  let table = partsTables.get(url);
  if (!table) {
    table = read<PartsTable>(url).catch((error: unknown) => { partsTables.delete(url); throw error; });
    partsTables.set(url, table);
  }
  return table.then((found) => partsIn(found, character));
}

let loadingMeasures: Promise<void> | null = null;
let measures: MeasureIndex | null = null;

/** Quiet: a word is drawn without its measure word when the table is not there, and the next word asks again. */
export function loadMeasureWords(): Promise<void> {
  loadingMeasures ??= read<MeasuresTable>(measuresUrl)
    .then((table) => { measures = indexMeasures(table); }, () => { loadingMeasures = null; });
  return loadingMeasures;
}

/** What is known now. Asked once as a word opens, so nothing is put into a line being read. */
export function measureWordsOf(lexeme: Pick<Lexeme, "language" | "headword" | "reading" | "pos">): MeasureWord[] {
  return measures ? measuresIn(measures, lexeme) : [];
}
