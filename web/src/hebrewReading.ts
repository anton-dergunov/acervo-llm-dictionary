/**
 * A Hebrew word in Latin letters, from its transcription: שלום is `shalóm`.
 *
 * Hebrew writes no vowel points outside books for children and learners, so its `ipa` is what says which
 * word a spelling is. The letters are those Wiktionary and most courses use, with the stressed vowel
 * marked, since stress separates words too (`docs/features/articles.md`, "Readings"). ח and כ are one sound
 * today, `kh`.
 *
 * Nothing is given for a transcription with a sound modern Hebrew has not, such as a biblical one's.
 */

const SOUNDS: Readonly<Record<string, string>> = {
  "t͡s": "ts", "t͡ʃ": "ch", "tʃ": "ch", "d͡ʒ": "j", "dʒ": "j",
  b: "b", v: "v", ɡ: "g", d: "d", h: "h", z: "z", χ: "kh", x: "kh", ħ: "kh", t: "t", j: "y", k: "k", l: "l", m: "m",
  n: "n", ŋ: "n", s: "s", p: "p", f: "f", r: "r", ʁ: "r", ʀ: "r", ɾ: "r", ʃ: "sh", ʒ: "zh", w: "w", ʔ: "'", ʕ: "'",
  a: "a", ä: "a", e: "e", ɛ: "e", ə: "e", ǝ: "e", i: "i", o: "o", ɔ: "o", u: "u"
};
const NAMES = Object.keys(SOUNDS).sort((left, right) => right.length - left.length);
const VOWEL = /[aeiou]/;
const DETAIL = /[ˌ.‿()\u0300-\u0360\u0362-\u036F]/g;

export function hebrewReading(ipa: string | null | undefined): string | null {
  const spoken = (ipa ?? "").trim().split(/[/\]]\s*[[/~,]/)[0].replace(/^[/[]|[/\]]$/g, "").trim();
  if (!spoken) return null;
  const words: string[] = [];
  for (const word of spoken.normalize("NFD").replace(DETAIL, "").replaceAll("g", "ɡ").split(/[\s-]+/).filter(Boolean)) {
    let rest = word;
    let read = "";
    let stressed = false;
    while (rest) {
      if (rest[0] === "ˈ") { stressed = true; rest = rest.slice(1); continue; }
      const sound = NAMES.find((name) => rest.startsWith(name));
      if (!sound) return null;
      const letters = SOUNDS[sound];
      read += letters;
      if (stressed && VOWEL.test(letters)) { read += "\u0301"; stressed = false; }
      rest = rest.slice(sound.length);
    }
    // One vowel has nowhere else to be stressed. A stop at either end of a word is not written.
    const vowels = read.match(/[aeiou]/g)?.length ?? 0;
    words.push((vowels < 2 ? read.replace("\u0301", "") : read).replace(/^'|'$/g, ""));
  }
  return words.join(" ").normalize("NFC") || null;
}
