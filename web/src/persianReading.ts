/**
 * A Persian word in Latin letters, from its transcription: کتاب is `ketâb`.
 *
 * Persian writes no short vowels, so its spelling alone could be several words and its `ipa` is what says
 * which. The letters are the ones Wiktionary romanises the Persian of Iran with
 * (`docs/features/articles.md`, "Readings"). ق and غ are one sound there, and ق before a consonant is said
 * like خ (وقت), so which of the three it is comes from the spelling: `q`, `ġ` and `x`.
 *
 * Nothing is given for a transcription with a sound Iran's Persian has not, such as Dari's.
 */

const SOUNDS: Readonly<Record<string, string>> = {
  "t͡ʃ": "č", "tʃ": "č", "d͡ʒ": "j", "dʒ": "j",
  b: "b", p: "p", t: "t", d: "d", k: "k", c: "k", ɡ: "g", ɟ: "g", f: "f", v: "v", ʋ: "v", s: "s", z: "z",
  ʃ: "š", ʒ: "ž", h: "h", ɦ: "h", ħ: "h", m: "m", ɱ: "n", n: "n", ŋ: "n", ɲ: "n", ɴ: "n", l: "l",
  r: "r", ɾ: "r", ɹ: "r", j: "y", w: "w", ʔ: "'",
  æ: "a", a: "a", ɒ: "â", ɑ: "â", e: "e", ɛ: "e", i: "i", o: "o", u: "u"
};
/** ق, غ and خ, however the transcription writes them. */
const UVULAR = new Set(["q", "ɢ", "ɣ", "ʁ", "x", "χ"]);
const SPELLED: Readonly<Record<string, string>> = { ق: "q", غ: "ġ", خ: "x" };
const NAMES = Object.keys(SOUNDS).concat([...UVULAR]).sort((left, right) => right.length - left.length);
/** Detail that changes no letter: stress, syllables, length, aspiration, voicing, place. */
const DETAIL = /[ˈˌ.‿ːˑʰʱʲ()\u0300-\u0308\u030A-\u0360\u0362-\u036F]/g;

export function persianReading(headword: string, ipa: string | null | undefined): string | null {
  const spoken = (ipa ?? "").trim().split(/[/\]]\s*[[/~,]/)[0].replace(/^[/[]|[/\]]$/g, "").trim();
  if (!spoken) return null;
  const letters = [...headword].filter((letter) => letter in SPELLED);
  // A breath after a vowel is the h it ends on (کوتاه, [kʰuː.t̪ʰɒːʱ]); after a consonant it is only detail.
  let rest = spoken.normalize("NFD").replace(/([æaɒɑeɛiou][\u0300-\u036F]*ː?)[ʰʱ]/g, "$1h").replace(DETAIL, "").replaceAll("g", "ɡ");
  let read = "";
  let uvulars = 0;
  let last = "";
  while (rest) {
    if (/^[\s-]/.test(rest)) { read += rest[0]; rest = rest.slice(1); last = ""; continue; }
    const sound = NAMES.find((name) => rest.startsWith(name));
    if (!sound) return null;
    rest = rest.slice(sound.length);
    if (UVULAR.has(sound)) {
      // A doubled one is one letter of the spelling.
      if (!UVULAR.has(last)) uvulars += 1;
      const letter = letters[uvulars - 1];
      if (!letter) return null;
      read += SPELLED[letter];
    } else read += SOUNDS[sound];
    last = sound;
  }
  if (uvulars !== letters.length) return null;
  // A doubled ج or چ is transcribed as a stop and the letter (محجبه, [mo.ɦæd.d͡ʒæ.bé]).
  if (!/د[جچ]/.test(headword)) read = read.replace(/dj/g, "jj");
  if (!/ت[جچ]/.test(headword)) read = read.replace(/tč/g, "čč");
  // A word that opens with a vowel is said with a stop before it, which nobody writes.
  return read.replace(/(^|[\s-])'/g, "$1").replace(/'$/, "").normalize("NFC") || null;
}
