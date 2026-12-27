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
