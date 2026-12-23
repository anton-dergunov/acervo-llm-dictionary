/**
 * Jyutping, as it is shown: each syllable's letters, and the digit of its tone set small and raised.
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
