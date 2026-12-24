/**
 * A Thai word in Paiboon, the romanisation courses use, from its own transcription: ขอบคุณ is `kɔ̀ɔp-kun`.
 *
 * Thai spelling gives a tone only through rules a learner does not know yet, and the government's own
 * romanisation leaves tones out. Paiboon has one letter for each sound of a broad transcription, so the
 * transcription is rewritten and nothing is looked up (`docs/features/articles.md`, "Readings").
 *
 * It is as right as the transcription, except where that is certainly incomplete: then there is none.
 */

const INITIALS: readonly (readonly [string, string])[] = [
  ["tɕʰ", "ch"], ["tɕ", "j"], ["pʰ", "p"], ["tʰ", "t"], ["kʰ", "k"], ["p", "bp"], ["t", "dt"], ["k", "g"],
  ["ʔ", ""], ["ŋ", "ng"], ["j", "y"], ...[..."bdmnfshlrw"].map((letter) => [letter, letter] as const)
];
const VOWELS: Readonly<Record<string, string>> = {
  a: "a", i: "i", u: "u", e: "e", ɛ: "ɛ", o: "o", ɔ: "ɔ", ɯ: "ʉ", ʉ: "ʉ", ɤ: "ə", ə: "ə"
};
const FINALS: Readonly<Record<string, string>> = {
  "": "", ʔ: "", p: "p", t: "t", k: "k", m: "m", n: "n", ŋ: "ng", j: "i", w: "o",
  // Only in borrowed words.
  f: "f", s: "s", l: "l", tɕʰ: "ch"
};
const STOPS = new Set(["ʔ", "p", "t", "k", "f", "s", "tɕʰ"]);

const LOW = "\u0300", FALLING = "\u0302", HIGH = "\u0301", RISING = "\u030C";
const TONE_LETTERS: Readonly<Record<string, string>> = {
  "˧": "", "˧˧": "", "˨˩": LOW, "˨": LOW, "˩": LOW, "˨˨": LOW, "˩˩": LOW, "˥˩": FALLING, "˦˩": FALLING, "˥˨": FALLING,
  "˦˥": HIGH, "˥": HIGH, "˦": HIGH, "˥˥": HIGH, "˦˦˥": HIGH,
  "˩˩˦": RISING, "˩˦": RISING, "˨˦": RISING, "˩˥": RISING, "˨˥": RISING, "˨˩˦": RISING, "˩˩˥": RISING
};
const ACCENTS = new RegExp(`[${LOW}${HIGH}${FALLING}${RISING}]`, "g");
/** Marks of detail that change no letter: a macron for the mid tone, unreleased, glide, tie, syllabic. */
const DETAIL = /[\u0304\u031A\u032F\u0361\u0329ˈˌ]/g;

const TONE_MARKS = /[\u0E48-\u0E4B]/g;
/** A high-class consonant opening a word, perhaps behind a vowel written before it. */
const HIGH_CLASS = /^[เแโใไ]?[ขฃฉฐถผฝศษสห]/;

/** One syllable, and its tone's mark (empty for the mid tone); null when it cannot be read. */
function syllable(spoken: string): { text: string; tone: string } | null {
  const letters: string[] = spoken.match(/[˥˦˧˨˩]+/g) ?? [];
  const plain = spoken.replace(/[˥˦˧˨˩]+/g, "").normalize("NFD");
  const accents: string[] = plain.match(ACCENTS) ?? [];
  if (letters.length > 1 || accents.length > 1) return null;
  const tone = letters.length ? TONE_LETTERS[letters[0]] : accents[0] ?? "";
  // A tone written both ways has to be the same one.
  if (tone === undefined || (letters.length && accents.length && tone !== accents[0])) return null;

  let rest = plain.replace(ACCENTS, "").replace(DETAIL, "").replaceAll("g", "ɡ");
  let initial = "";
  for (let found = true; found;) {
    const next = INITIALS.find(([sound]) => rest.startsWith(sound));
    found = Boolean(next);
    if (next) { initial += next[1]; rest = rest.slice(next[0].length); }
  }
  const nucleus = /^([aiueɛoɔɯʉɤə])(ː?)([aə]?)/.exec(rest);
  if (!nucleus) return null;
  const [all, first, length, glide] = nucleus;
  if (glide && !"iuɯʉ".includes(first)) return null;
  const final = rest.slice(all.length);
  if (!(final in FINALS)) return null;
  // A short vowel by itself, and any syllable closed by a stop, always has a tone other than the mid.
  const stopped = STOPS.has(final) || (!final && !length && !glide);
  if (stopped && !tone) return null;

  const vowel = VOWELS[first];
  const long = glide ? (final === "j" || final === "w" ? `${vowel}a` : `${vowel}${vowel}a`) : length ? vowel + vowel : vowel;
  const closing = final === "w" && first === "i" && !glide ? "u" : FINALS[final];
  return { text: (initial + long[0] + tone + long.slice(1) + closing).normalize("NFC"), tone };
}

/** The word in Paiboon, syllables joined by hyphens, or null where its transcription does not say all of it. */
export function thaiReading(headword: string, ipa: string | null | undefined): string | null {
  const spoken = (ipa ?? "").trim().replace(/^[/[]|[/\]]$/g, "").trim();
  if (!spoken) return null;
  const read = spoken.replace(/([˥˦˧˨˩]+)/g, "$1.").split(/[.\s]+/).filter(Boolean).map(syllable);
  if (!read.length || read.some((part) => !part)) return null;
  const parts = read as { text: string; tone: string }[];
  // A tone mark in the spelling is never the mid tone, nor is an unmarked high-class syllable, so a
  // transcription with fewer tones than that has left some out.
  const toned = parts.filter((part) => part.tone).length;
  if (toned < (headword.match(TONE_MARKS)?.length ?? 0) || (!toned && HIGH_CLASS.test(headword))) return null;
  return parts.map((part) => part.text).join("-");
}
