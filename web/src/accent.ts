/**
 * Japanese pitch accent: which of a word's morae are high, and where the pitch falls.
 *
 * An accent is one number, as Japanese dictionaries print it: 0 never falls, *n* falls after mora *n*.
 * It is looked up (`accentStore.ts`), unless the word's own reading carries one: `はし[1]` is what
 * somebody typed, and is the one drawn (`docs/features/articles.md`, "Readings").
 */

export interface Mora {
  kana: string;
  high: boolean;
  /** The pitch falls after this one. The last mora has it too, when the fall is on what follows the word. */
  fall: boolean;
}

/** One mora is one kana with its small vowel or glide. っ, ん and ー are morae of their own. */
const MORA = /[ぁ-ゖゝゞァ-ヺーヽヾ][ぁぃぅぇぉゃゅょゎァィゥェォャュョヮ]?/gu;
const KANA = /^[ぁ-ゖゝゞァ-ヺーヽヾ]+$/;

export const isKana = (text: string): boolean => KANA.test(text);

/** A reading and the accent written after it: `はし[1]`, and as an IME leaves it, `はし［１］` or `はし①`. */
export function splitAccent(reading: string): { kana: string; accent: number | null } {
  const found = /^(.*?)\s*\[?\s*(\d{1,2})\s*\]?\s*$/u.exec(reading.normalize("NFKC"));
  return found && found[1] ? { kana: found[1], accent: Number(found[2]) } : { kana: reading.trim(), accent: null };
}

/** The word's morae with their pitch, or null when it is not all kana or has no such mora to fall after. */
export function pitchOf(kana: string, accent: number): Mora[] | null {
  const morae = kana.match(MORA) ?? [];
  if (!isKana(kana) || morae.join("") !== kana || accent > morae.length) return null;
  return morae.map((one, index) => ({
    kana: one,
    // Tokyo Japanese starts low and rises on the second mora, unless the fall is after the first.
    high: accent === 1 ? index === 0 : index > 0 && (accent === 0 || index < accent),
    fall: index + 1 === accent
  }));
}

/** The morae shared out to the pieces of a word, or null when a piece ends inside one. */
export function shareMorae(morae: Mora[], pieces: readonly string[]): Mora[][] | null {
  let at = 0;
  const shares: Mora[][] = [];
  for (const piece of pieces) {
    const share: Mora[] = [];
    for (let left = piece.length; left > 0;) {
      const mora = morae[at++];
      if (!mora || mora.kana.length > left) return null;
      share.push(mora);
      left -= mora.kana.length;
    }
    shares.push(share);
  }
  return at === morae.length ? shares : null;
}
