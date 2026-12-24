/**
 * A Hindi word in Latin letters, from its spelling and its transcription together: कमरा is `kamrā`.
 *
 * Devanagari says every sound but one: a letter with no vowel sign has an *a* that is sometimes silent.
 * The letters come from the spelling, and the transcription decides which *a* is said, and whether a
 * nasal sign is a consonant (`uṅglī`) or colours the vowel (`hãsnā`). Every way to read the spelling is
 * tried, and the ones with the transcription's consonants between its vowels are kept
 * (`docs/features/articles.md`, "Readings"). None, or more than one, means there is no reading.
 */

const CONSONANTS: Readonly<Record<string, string>> = {
  क: "k", ख: "kh", ग: "g", घ: "gh", ङ: "ṅ", च: "c", छ: "ch", ज: "j", झ: "jh", ञ: "ñ", ट: "ṭ", ठ: "ṭh",
  ड: "ḍ", ढ: "ḍh", ण: "ṇ", त: "t", थ: "th", द: "d", ध: "dh", न: "n", प: "p", फ: "ph", ब: "b", भ: "bh",
  म: "m", य: "y", र: "r", ल: "l", व: "v", श: "ś", ष: "ṣ", स: "s", ह: "h"
};
/** With the dot below, the sounds of Persian and English words, and Hindi's own flaps. */
const DOTTED: Readonly<Record<string, string>> = { क: "q", ख: "x", ग: "ġ", ज: "z", ड: "ṛ", ढ: "ṛh", फ: "f" };
const VOWELS: Readonly<Record<string, string>> = {
  अ: "a", आ: "ā", इ: "i", ई: "ī", उ: "u", ऊ: "ū", ऋ: "ŕ", ए: "e", ऐ: "ai", ओ: "o", औ: "au", ऑ: "ŏ", ऍ: "ĕ"
};
const SIGNS: Readonly<Record<string, string>> = {
  "ा": "ā", "ि": "i", "ी": "ī", "ु": "u", "ू": "ū", "ृ": "ŕ", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "ŏ", "ॅ": "ĕ"
};
const VIRAMA = "\u094D", DOT = "\u093C", NASAL = /[\u0901\u0902]/;
const TILDE = "\u0303";
/** The nasal a nasal sign is before each consonant; `n` before the rest. */
const NASALS: Readonly<Record<string, string>> = {
  k: "ṅ", g: "ṅ", c: "ñ", j: "ñ", ṭ: "ṇ", ḍ: "ṇ", p: "m", b: "m", m: "m", v: "m"
};

interface Piece {
  consonant: string;
  vowel: string;
  /** The hyphen or space before the piece, in a phrase read as one. */
  before: string;
  /** The vowel is the unwritten *a*, which may be silent. */
  unwritten: boolean;
  nasal: boolean;
}

function piecesOf(word: string): Piece[] | null {
  const letters = [...word.normalize("NFD")];
  const pieces: Piece[] = [];
  let before = "";
  for (let index = 0; index < letters.length;) {
    const letter = letters[index];
    index += 1;
    if (/[\s-]/.test(letter)) { before = letter; continue; }
    if (letter in VOWELS) {
      pieces.push({ before, consonant: "", vowel: VOWELS[letter], unwritten: false, nasal: false });
    } else if (letter in CONSONANTS) {
      let consonant = CONSONANTS[letter];
      if (letters[index] === DOT) { consonant = DOTTED[letter] ?? consonant; index += 1; }
      const sign = letters[index];
      if (sign === VIRAMA) index += 1;
      else if (sign in SIGNS) index += 1;
      pieces.push({
        before, consonant, nasal: false,
        vowel: sign === VIRAMA ? "" : SIGNS[sign] ?? "a",
        unwritten: sign !== VIRAMA && !(sign in SIGNS)
      });
    } else if (NASAL.test(letter) && pieces.length) pieces[pieces.length - 1].nasal = true;
    else return null;
    before = "";
  }
  // ज्ञ is said `gy`.
  pieces.forEach((piece, index) => {
    const next = pieces[index + 1];
    if (piece.consonant === "j" && !piece.vowel && next?.consonant === "ñ") { piece.consonant = "g"; next.consonant = "y"; }
  });
  return pieces;
}

const IPA_VOWEL = /[aeiouæɐɑɒɔəɘɛɜɞɨɪʉʊʌɤɯ]/;

/** How many consonants stand before, between and after the vowels: /kəm.ɾɑː/ is `1,2,0`. */
function shapeOfIpa(ipa: string): string {
  const spoken = ipa.normalize("NFD").replace(/[td]\u0361?[ʃʒɕʑ]/g, "c").replace(/i\u032F|ɪ\u032F/g, "j").replace(/ʊ\u032F|u\u032F/g, "w");
  const counts = [0];
  let vowel = false;
  for (const letter of spoken) {
    if (IPA_VOWEL.test(letter)) { if (!vowel) counts.push(0); vowel = true; }
    else if (letter === "ː") { if (!vowel) counts[counts.length - 1] += 1; }
    else if (/[\p{Ll}ʔ]/u.test(letter) && !/\p{Lm}/u.test(letter)) { counts[counts.length - 1] += 1; vowel = false; }
  }
  return counts.join();
}

interface Way { text: string; counts: number[]; vowel: boolean }

/** Every way to read the pieces, each with its own shape, as `shapeOfIpa` writes one. */
function waysToRead(pieces: Piece[]): Way[] {
  let ways: Way[] = [{ text: "", counts: [0], vowel: false }];
  const add = (way: Way, consonants: number, vowels: boolean, text: string): Way => {
    const counts = [...way.counts];
    counts[counts.length - 1] += consonants;
    let vowel = way.vowel && consonants === 0;
    if (vowels) { if (!vowel) counts.push(0); vowel = true; }
    return { text: way.text + text, counts, vowel };
  };
  pieces.forEach((piece, index) => {
    const sounded = (piece.consonant ? 1 : 0) + (piece.vowel === "ŕ" ? 1 : 0);
    const opening = piece.before + piece.consonant;
    const next = pieces[index + 1]?.consonant;
    ways = ways.flatMap((way) => {
      const said = add(way, sounded, Boolean(piece.vowel), opening + piece.vowel);
      if (piece.nasal) {
        const coloured = { ...said, text: said.text + TILDE };
        return next ? [coloured, add(said, 1, false, NASALS[next[0].normalize("NFC")] ?? "n")] : [coloured];
      }
      return piece.unwritten && index > 0 ? [said, add(way, sounded, false, opening)] : [said];
    });
  });
  return ways;
}

function wordReading(word: string, ipa: string): string | null {
  const pieces = piecesOf(word);
  // More than any word has, and as many ways as are worth trying.
  if (!pieces?.length || pieces.filter((piece) => piece.unwritten || piece.nasal).length > 10) return null;
  // लिए is transcribed with a glide its spelling does not have: /lɪjeː/.
  const shapes = [ipa, ipa.replace(/([iɪ]ː?\.?)j(?=[aeiouɑəɛɔɪʊ])/g, "$1")].map(shapeOfIpa);
  const fitting = [...new Set(waysToRead(pieces).filter((way) => shapes.includes(way.counts.join())).map((way) => way.text))];
  return fitting.length === 1 ? fitting[0].normalize("NFC") : null;
}

/** The word or phrase in Latin letters, or null where its transcription does not settle every vowel. */
export function hindiReading(headword: string, ipa: string | null | undefined): string | null {
  // The words, with the space or hyphen after each.
  const words = headword.trim().split(/([\s-])/);
  const spoken = (ipa ?? "").trim().replace(/^[/[]|[/\]]$/g, "").trim();
  if (!spoken) return null;
  const said = spoken.split(/\s+/);
  // A phrase transcribed run together is read as one word.
  if (said.length * 2 - 1 !== words.length) return wordReading(headword.trim(), spoken);
  const read = words.map((word, index) => index % 2 ? word : wordReading(word, said[index / 2]));
  return read.every(Boolean) ? read.join("") : null;
}
