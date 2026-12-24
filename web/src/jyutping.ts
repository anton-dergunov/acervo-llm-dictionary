/**
 * Jyutping, as it is shown: over the characters it reads, or each syllable's letters and the digit of
 * its tone, small and raised, on a line.
 *
 * Jyutping has no marked form, so nothing is converted: `hok6 saang1` is what is stored, copied and
 * searched. This reads only the shape; whether a syllable is one Cantonese has is the server's to say
 * (`acervo/jyutping.py`), and a reading that is not all syllables is shown as written.
 */

export interface JyutpingSyllable {
  letters: string;
  tone: string;
}

/** Cantonese, whose tag is `yue` (or, in the older form, `zh-yue`). */
export function isCantonese(language: string): boolean {
  return /^(yue|zh-yue)\b/i.test(language);
}

export function jyutpingSyllables(reading: string): JyutpingSyllable[] | null {
  const syllables = reading.trim().split(/\s+/).map((token) => /^([a-z]+)([1-6])$/i.exec(token));
  return syllables.every((found) => found !== null)
    ? syllables.map((found) => ({ letters: found![1], tone: found![2] }))
    : null;
}

/**
 * Each character of a headword with the syllable that reads it: Jyutping has one for every character.
 * `null` the moment they do not pair — a Latin letter in the word (卡拉OK), a count that differs.
 */
export function alignJyutping(headword: string, syllables: readonly JyutpingSyllable[]): {
  character: string; syllable: JyutpingSyllable;
}[] | null {
  const characters = Array.from(headword.normalize("NFC").trim());
  if (characters.length !== syllables.length || !characters.every((one) => /^\p{Script=Han}$/u.test(one))) return null;
  return characters.map((character, index) => ({ character, syllable: syllables[index] }));
}

/** Every way a reading is typed besides as it is stored: `hok saang`, `hoksaang`, `hok6saang1`. */
export function jyutpingSearchForms(reading: string): string[] {
  const syllables = jyutpingSyllables(reading);
  if (!syllables) return [];
  const letters = syllables.map((one) => one.letters.toLowerCase());
  return [letters.join(" "), letters.join(""), syllables.map((one, index) => letters[index] + one.tone).join("")];
}
