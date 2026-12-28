/**
 * Chinese, Japanese and Korean words quoted in prose of another language: "use 暗い (kurai) for a room".
 *
 * A block says one language, its own, and the font follows it. The three languages share characters
 * and not their shapes, so Android draws 直 in an English note with its Chinese font, whatever the
 * word's language is. These runs of letters say the word's language themselves, as the headword does.
 *
 * **The mark is about the font and nothing else.** What is read aloud and what a tap looks up go by
 * `BLOCK`, which is the block the words stand in and never the quotation.
 */

import { Fragment } from "react";

/** A block of text that says its language. A quoted word inside one is part of its sentence. */
export const BLOCK = "[lang]:not([data-quoted])";

const LETTER = String.raw`\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}`;
/* The marks that only stand between or after such letters stay with them. Listed, because the property
   that says which scripts use a mark counts the plain middle dot among them. */
const RUNS = new RegExp(`([${LETTER}](?:[${LETTER}ー、。・〜「」『』]*[${LETTER}ー])?)`, "gu");
const SHARED = new Set(["Hans", "Hant", "Hani", "Jpan", "Kore"]);

function writtenInShared(code: string): boolean {
  try {
    return SHARED.has(new Intl.Locale(code).maximize().script ?? "");
  } catch {
    return false;
  }
}

/**
 * The language to mark quoted words with, for a word of `language` and prose in `prose`; null where
 * there is nothing to mark. Prose in one of the three itself is left alone: its own letters are the
 * same ones, so they do not say which language a run is in.
 */
export function quotedLanguage(language: string, prose: string): string | null {
  return writtenInShared(language) && !writtenInShared(prose) ? language : null;
}

/** The text cut into prose and quoted runs, in turn, the first always prose and possibly empty. */
export function quotedRuns(text: string): string[] {
  return text.split(RUNS);
}

/** Prose, with the words quoted in it marked as `language`; with none, just the prose. */
export function Quoted({ text, language }: { text: string; language: string | null }) {
  if (!language) return <>{text}</>;
  return <>{quotedRuns(text).map((run, index) => index % 2
    ? <span key={index} lang={language} data-quoted="">{run}</span>
    : <Fragment key={index}>{run}</Fragment>)}</>;
}

/* ── a dictionary's prose ───────────────────────────────────────────────
   A note quotes the words of its own language. A dictionary's etymology quotes several, and Chinese
   角 and Japanese 角 are one character with two shapes, so each run is asked whose it is. */

export interface Run {
  text: string;
  /** What to mark the run with; null for the prose itself, and where nothing says whose it is. */
  language: string | null;
}

const KANA = /[\p{Script=Hiragana}\p{Script=Katakana}]/u;
const HANGUL = /\p{Script=Hangul}/u;
/* The names Wiktionary's English history sections give the three, their dialects included. A history in another
   language names none of these, and the letters and the entry's own language decide. */
const NAMED = /\b(?:(Chinese|Mandarin|Cantonese|Hokkien|Hakka|Teochew|Min Nan)|(Japanese|Okinawan)|(Korean))\b/g;

/** The last of the three named in the sentence that `before` breaks off in. A gloss (“Chinese character”) names nothing. */
function lastNamed(before: string): "zh" | "ja" | "ko" | null {
  const sentence = before.replace(/“[^”]*”/g, "").replace(/^[\s\S]*[\p{L}\d)]\.\s+/u, "");
  const last = [...sentence.matchAll(NAMED)].pop();
  return !last ? null : last[1] ? "zh" : last[2] ? "ja" : "ko";
}

/**
 * A dictionary's prose, cut into runs that each know their language. The letters decide where they can: kana, hangul,
 * the kana a kanji is read in, `直(なお)`, and the hanja of a Korean word, `북조선(北朝鮮)`. In a `history`, the language
 * the sentence named last decides next ("from Middle Chinese 角"). A definition names languages for other reasons
 * ("Chinese equivalent of 中納言"), so there, and wherever none is named, it is the entry's own.
 *
 * `lead` is what stands before `text` in the same block, for a caller that has the block in pieces.
 */
export function dictionaryRuns(text: string, { prose, language, history = false, lead = "" }: {
  prose: string; language: string; history?: boolean; lead?: string;
}): Run[] {
  const cut = quotedRuns(text);
  if (cut.length === 1 || writtenInShared(prose)) return [{ text, language: null }];
  const own = writtenInShared(language) ? language : null;
  const base = own?.split("-")[0].toLowerCase();
  const chinese = own !== null && base !== "ja" && base !== "ko" ? own : "zh";
  const japanese = base === "ja" ? own : "ja";
  const korean = base === "ko" ? own : "ko";
  let before = lead;
  return cut.map((run, index) => {
    const whose = (): string | null => {
      if (index % 2 === 0) return null;
      if (KANA.test(run)) return japanese;
      if (HANGUL.test(run)) return korean;
      const opens = (between: string | undefined) => between?.trim() === "(";
      if (opens(cut[index + 1]) && KANA.test(cut[index + 2] ?? "")) return japanese;
      if (opens(cut[index - 1]) && HANGUL.test(cut[index - 2] ?? "")) return korean;
      const named = history ? lastNamed(before) : null;
      return named === "zh" ? chinese : named === "ja" ? japanese : named === "ko" ? korean : own;
    };
    const said = { text: run, language: whose() };
    before += run;
    return said;
  }).filter((run) => run.text);
}

/** A dictionary's prose with the words it quotes marked, each in its own language. */
export function DictionaryProse({ text, prose, language, history = false }: {
  text: string; prose: string | undefined; language: string | undefined; history?: boolean;
}) {
  if (!prose) return <>{text}</>;
  return <>{dictionaryRuns(text, { prose, language: language ?? "", history }).map((run, index) => run.language
    ? <span key={index} lang={run.language} data-quoted="">{run.text}</span>
    : <Fragment key={index}>{run.text}</Fragment>)}</>;
}
