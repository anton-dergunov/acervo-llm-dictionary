/**
 * Where a Russian or Ukrainian word is stressed, taken from its own transcription: молоко́.
 *
 * The spelling does not say, and a dictionary look-up cannot always answer either: за́мок and замо́к are
 * one spelling, and only the transcription belongs to the meaning that was saved. So the vowels before
 * `ˈ` are counted, and the same vowel of the spelling is the stressed one
 * (`docs/features/articles.md`, "Readings").
 *
 * Whatever does not line up is left unmarked: a mark on the wrong vowel would teach a mistake.
 */

const VOWEL = /[аеёиоуыэюяіїє]/i;
const IPA_VOWEL = /[aeiouyæɐɑɒɔəɘɛɜɞɨɪʉʊʏøœɤɯʌɵ]/;
/** `◌̯`: the vowel letter is a glide here, and no syllable of its own. */
const NON_SYLLABIC = "\u032F";

export const STRESS_MARK = "\u0301";

export function marksStress(language: string): boolean {
  return /^(ru|uk)\b/i.test(language);
}

/** How many syllables one transcribed word has, and which of them `ˈ` stands before; null unless one. */
function stressOf(word: string): { vowels: number; stressed: number } | null {
  let vowels = 0;
  const stressed: number[] = [];
  for (const [letter] of word.normalize("NFD").matchAll(/ˈ|\P{M}\p{M}*/gu)) {
    if (letter === "ˈ") stressed.push(vowels);
    else if (IPA_VOWEL.test(letter[0]) && !letter.includes(NON_SYLLABIC)) vowels += 1;
  }
  return stressed.length === 1 && stressed[0] < vowels ? { vowels, stressed: stressed[0] } : null;
}

/** The stressed vowel of one written word, as an index into it; null where no mark is to be drawn. */
function markedVowel(word: string, ipa: string): number | null {
  // ё is always stressed, and never written with a mark.
  if (/ё/i.test(word)) return null;
  const vowels = [...word].flatMap((letter, index) => VOWEL.test(letter) ? [index] : []);
  if (vowels.length < 2) return null;
  const stress = stressOf(ipa);
  return stress && stress.vowels === vowels.length ? vowels[stress.stressed] : null;
}

function vowelsBy(headword: string, ipa: string): number[] {
  const words = [...headword.matchAll(/\S+/g)];
  const spoken = ipa.trim().replace(/^[/[]|[/\]]$/g, "").trim().split(/\s+/);
  if (words.length !== spoken.length) return [];
  return words.flatMap((word, index) => {
    const at = markedVowel(word[0], spoken[index]);
    return at === null ? [] : [word.index + at];
  });
}

/**
 * The letters of `headword` to draw with a stress mark, as indexes into it, in order.
 *
 * `ipas` is every transcription the word has. A stored word has one; a dictionary may file two words
 * under one spelling, and unless they all mark the same vowels there is nothing sure to draw.
 */
export function stressedVowels(headword: string, ipas: readonly (string | null | undefined)[], language: string): number[] {
  // A headword that already carries a mark says it itself.
  if (!marksStress(language) || headword.includes(STRESS_MARK)) return [];
  const found = ipas.filter((ipa): ipa is string => Boolean(ipa?.trim())).map((ipa) => vowelsBy(headword, ipa));
  const [first, ...rest] = found;
  return first && rest.every((other) => other.join() === first.join()) ? first : [];
}
