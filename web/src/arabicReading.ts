/**
 * An Arabic word in Latin letters, worked out from its vowelled spelling: كِتَاب is `kitāb`.
 *
 * An Arabic headword is stored with its vowel marks, and with them the spelling says every sound, so no
 * model or dictionary is asked (`docs/features/articles.md`, "Readings"). The letters are the ones
 * Wiktionary writes, one for each Arabic letter.
 *
 * Nothing is returned for a word that leaves a vowel out: كتاب is `kitāb` and `kuttāb`.
 */

const LETTERS: Readonly<Record<string, string>> = {
  ب: "b", ت: "t", ث: "ṯ", ج: "j", ح: "ḥ", خ: "ḵ", د: "d", ذ: "ḏ", ر: "r", ز: "z", س: "s", ش: "š",
  ص: "ṣ", ض: "ḍ", ط: "ṭ", ظ: "ẓ", ع: "ʕ", غ: "ḡ", ف: "f", ق: "q", ك: "k", ل: "l", م: "m", ن: "n",
  ه: "h", و: "w", ي: "y", ء: "ʔ", أ: "ʔ", إ: "ʔ", ؤ: "ʔ", ئ: "ʔ",
  // Letters Arabic writes only in borrowed words.
  پ: "p", چ: "č", ڤ: "v", گ: "g"
};
/** The letters the article's `l` turns into: الشَّمْس is `aš-šams`. */
const SUN = new Set("تثدذرزسشصضطظلن");

const FATHA = "\u064E", DAMMA = "\u064F", KASRA = "\u0650", SHADDA = "\u0651", SUKUN = "\u0652";
const VOWELS: Readonly<Record<string, string>> = {
  [FATHA]: "a", [DAMMA]: "u", [KASRA]: "i", "\u064B": "an", "\u064C": "un", "\u064D": "in"
};
const DAGGER_ALIF = "\u0670";
const TATWEEL = "\u0640";
const LETTER = /[^\u064B-\u0652\u0670][\u064B-\u0652\u0670]*/g;
const MARKS = /[\u064B-\u0652\u0670]/g;

/** Words written without the long `ā` they are said with, whose vowel marks alone would mislead. */
const HIDDEN_ALIF = new Set(["الله", "لكن", "هذا", "هذه", "هذان", "ذلك", "هؤلاء", "أولئك", "الرحمن", "إله"]);

interface Letter {
  base: string;
  vowel: string;
  doubled: boolean;
  /** Whether it carries any mark at all, `sukun` included. */
  marked: boolean;
}

function lettersOf(word: string): Letter[] {
  return (word.match(LETTER) ?? []).map((cluster) => {
    const marks = [...cluster.slice(1)];
    const vowel = marks.includes(DAGGER_ALIF) ? "ā" : marks.map((mark) => VOWELS[mark]).find(Boolean) ?? "";
    return { base: cluster[0], vowel, doubled: marks.includes(SHADDA), marked: marks.length > 0 };
  });
}

/** Whether `ا` and `ل` at `at` are the article: its `l` has no vowel, and doubles a sun letter. */
function isArticle(letters: Letter[], at: number): boolean {
  const [alif, lam, next] = letters.slice(at, at + 3);
  return alif?.base === "ا" && !lam?.vowel && lam?.base === "ل" && !lam.doubled
    && letters.length > at + 3 && SUN.has(next.base) === next.doubled;
}

/** A word's letters from `at`, or null when a vowel is not written. */
function spell(letters: Letter[], at: number): string | null {
  let out = "";
  for (let index = at; index < letters.length; index += 1) {
    const { base, vowel, doubled, marked } = letters[index];
    const next = letters[index + 1];
    const last = !next;
    if (base === "ا") {
      if (index === at) {
        // An opening alif without a hamza only carries a vowel, so that two consonants are not first:
        // اسْم is `ism`. It is `i` unless a `u` follows them, where it may be either.
        const after = letters.slice(at + 1).find((letter) => letter.vowel)?.vowel;
        if (!vowel && (!next?.marked || (next.vowel && !next.doubled) || after?.startsWith("u"))) return null;
        out += vowel || "i";
      } else if (out.endsWith("a")) out = `${out.slice(0, -1)}ā`;
      // The silent alif of `-an` (شُكْرًا) and of a verb's plural (كَتَبُوا).
      else if (vowel === "an") out += "an";
      else if (!out.endsWith("an") && !(last && out.endsWith("ū"))) return null;
      continue;
    }
    if (base === "آ") { out += "ʔā"; continue; }
    if (base === "ى") {
      if (vowel === "an") out = out.replace(/a$/, "") + "an";
      else if (out.endsWith("a")) out = `${out.slice(0, -1)}ā`;
      else if (!out.endsWith("an")) return null;
      continue;
    }
    if (base === "ة") {
      if (!last) return null;
      if (vowel) out += `t${vowel}`;
      else if (out.endsWith("ā")) out += "h";
      else if (!out.endsWith("a")) return null;
      continue;
    }
    if ((base === "و" || base === "ي") && !vowel && !doubled) {
      const short = base === "و" ? "u" : "i";
      if (out.endsWith(short)) { out = out.slice(0, -1) + (base === "و" ? "ū" : "ī"); continue; }
    }
    const letter = LETTERS[base];
    if (!letter) return null;
    out += doubled ? letter + letter : letter;
    if (vowel) { out += vowel; continue; }
    if (last || (marked && !doubled)) continue;
    // A letter before an alif or a ة can only have `a`, and is often left without its mark.
    if (next.base === "ا" || next.base === "ة" || next.base === "ى") out += "a";
    else return null;
  }
  return out;
}

function wordReading(written: string): string | null {
  const word = written.replaceAll(TATWEEL, "");
  if (HIDDEN_ALIF.has(word.replace(MARKS, "")) && !word.includes(DAGGER_ALIF)) return null;
  const letters = lettersOf(word);
  if (!letters.length) return null;
  const article = (from: number) => {
    const next = letters[from + 2];
    // A doubled sun letter is said once with the article's own `l`, and once by itself.
    const rest = spell(letters.map((letter, index) =>
      index === from + 2 && SUN.has(letter.base) ? { ...letter, doubled: false } : letter), from + 2);
    return rest && `${SUN.has(next.base) ? LETTERS[next.base] : "l"}-${rest}`;
  };
  if (isArticle(letters, 0)) {
    const rest = article(0);
    return rest && `a${rest}`;
  }
  // بِالفِعْل is `bi-l-fiʕl`: the article after a one-letter word loses its own vowel.
  if ("وفبك".includes(letters[0].base) && /^[aiu]$/.test(letters[0].vowel) && isArticle(letters, 1)) {
    const rest = article(1);
    return rest && `${LETTERS[letters[0].base]}${letters[0].vowel}-${rest}`;
  }
  const spelled = spell(letters, 0);
  // A preposition written ready to be joined: بِـ.
  return spelled && (written.endsWith(TATWEEL) ? `${spelled}-` : spelled);
}

/**
 * The word or phrase in Latin letters, or null when its spelling does not say every sound.
 *
 * One thing in a phrase the spelling never says: a noun in ة is said with a `t` before a noun it belongs
 * to (`ḡurfat nawm`, a bedroom) and without before its adjective (`ḥadīqa ʕāmma`, a public garden). There
 * the transcription is read, and with none the phrase has no reading.
 */
export function arabicReading(headword: string, ipa?: string | null): string | null {
  const words = headword.normalize("NFC").trim().split(/\s+/);
  const spoken = (ipa ?? "").trim().replace(/^[/[]|[/\]]$/g, "").trim().split(/\s+/);
  const read = words.map((word, index) => {
    const reading = wordReading(word);
    if (!reading || index === words.length - 1 || !word.replace(MARKS, "").endsWith("ة")) return reading;
    if (spoken.length !== words.length) return null;
    if (spoken[index].endsWith("t")) return `${reading.replace(/h$/, "")}t`;
    return /[aɑæ]ː?h?$/.test(spoken[index]) ? reading : null;
  });
  return read.every(Boolean) ? read.join(" ") : null;
}
