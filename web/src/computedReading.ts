/**
 * The reading a word is shown with: the one it has, or the one its own spelling and transcription give.
 *
 * Arabic, Korean, Thai and Hindi have no stored reading. Theirs is worked out here each time it is
 * drawn, so every word has it without a model, a dictionary or a field (`docs/features/articles.md`,
 * "Readings"). A reading somebody typed is always the one shown.
 */

import { arabicReading } from "./arabicReading";
import { hindiReading } from "./hindiReading";
import { koreanReading } from "./koreanReading";
import { thaiReading } from "./thaiReading";

export interface Readable {
  language: string;
  headword: string;
  lemma?: string | null;
  reading?: string | null;
  ipa?: string | null;
  pos?: string | null;
}

/** The reading worked out for a word, or null: another language, or nothing sure to say. */
export function computedReading({ language, headword, lemma, ipa, pos }: Readable): string | null {
  switch (language.split("-", 1)[0].toLowerCase()) {
    case "ar": return arabicReading(headword, ipa);
    case "ko": return koreanReading(headword, (pos === "verb" || pos === "adj") && (lemma ?? headword) === headword);
    case "th": return thaiReading(headword, ipa);
    case "hi": return hindiReading(headword, ipa);
    default: return null;
  }
}

export function readingOf(word: Readable): string | null {
  return word.reading?.trim() ? word.reading : computedReading(word);
}

const PLAIN: Readonly<Record<string, string>> = { ʔ: "", ʕ: "", ɔ: "o", ɛ: "e", ʉ: "u", ə: "e" };

/** A reading in Latin letters as somebody types it without its marks, its parts apart and run together. */
export function plainLetters(reading: string): string[] {
  const plain = reading.normalize("NFD").replace(/\p{M}/gu, "").replace(/[ʔʕɔɛʉə]/g, (letter) => PLAIN[letter]);
  return [plain, plain.replace(/-/g, " "), plain.replace(/[\s-]/g, "")];
}
