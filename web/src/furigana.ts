/**
 * A Japanese word cut into its kanji, each run with the hiragana that reads it, and the kana between.
 *
 * The word's own kana are matched against the reading, and what is left between them belongs to the
 * kanji: 食べ物 with たべもの is 食 た, べ, 物 もの. **A run of kanji is one piece**, never a reading for
 * each: cutting 学生 into がく and せい takes a dictionary of kanji readings, and a word like 今日 (きょう)
 * cannot be cut at all (`docs/features/articles.md`, "Readings").
 */

export interface FuriganaRun {
  text: string;
  /** The hiragana over it, or null for kana, which read themselves. */
  reading: string | null;
}

export function isJapanese(language: string): boolean {
  return /^ja\b/i.test(language);
}

/** Katakana as hiragana, so a word's コ is found in a reading's こ. The long mark ー stays. */
function asHiragana(text: string): string {
  return text.replace(/[ァ-ヶ]/g, (letter) => String.fromCharCode(letter.charCodeAt(0) - 0x60));
}

const KANA = /^[ぁ-ゖゝゞァ-ヺーヽヾ]+$/;
const RUNS = /[ぁ-ゖゝゞァ-ヺーヽヾ]+|[\p{Script=Han}々〆ヶ]+/gu;

/**
 * The runs, or null when the reading does not line up with the word in exactly one way — the reading is
 * then shown as a line: with two possible cuts, one of them would teach a wrong reading.
 */
export function furigana(headword: string, reading: string): FuriganaRun[] | null {
  const word = headword.normalize("NFC").trim();
  const spoken = asHiragana(reading.normalize("NFC").replace(/\s+/g, ""));
  const runs = word.match(RUNS) ?? [];
  if (!spoken || !KANA.test(spoken) || runs.join("") !== word || runs.every((run) => KANA.test(run))) return null;

  const found: FuriganaRun[][] = [];
  const cut = (index: number, from: number, done: FuriganaRun[]) => {
    if (found.length > 1) return;
    if (index === runs.length) {
      if (from === spoken.length) found.push(done);
      return;
    }
    const text = runs[index];
    if (KANA.test(text)) {
      if (spoken.startsWith(asHiragana(text), from)) cut(index + 1, from + text.length, [...done, { text, reading: null }]);
      return;
    }
    for (let end = from + 1; end <= spoken.length; end += 1) {
      cut(index + 1, end, [...done, { text, reading: spoken.slice(from, end) }]);
    }
  };
  cut(0, 0, []);
  return found.length === 1 ? found[0] : null;
}
