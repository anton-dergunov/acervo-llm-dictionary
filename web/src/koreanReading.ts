/**
 * How a Korean word is said, in Hangul, where that is not how it is spelled: 국물 is [궁물].
 *
 * Hangul spells a word's parts and not its sounds, and the sounds change where syllables meet. The
 * changes are the ones of the Standard Pronunciation, which follow from the spelling
 * (`docs/features/articles.md`, "Readings").
 *
 * What does not follow from it is a compound's own habits: an added ㄴ (담요 [담뇨]) and a tensed
 * consonant (손가락 [손까락]). A word where the first may happen has no reading, nor one with a part that is
 * mostly tensed (달빛 [달삗]). Any other tensing is not drawn, because nothing in the spelling hints at it.
 */

const INITIALS = [..."ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"];
const VOWELS = [..."ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"];
const FINALS = ["", ..."ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"];

/** A double final before a vowel: the first stays, the second is said with the vowel. */
const SPLIT: Readonly<Record<string, readonly [string, string]>> = {
  ㄳ: ["ㄱ", "ㅆ"], ㄵ: ["ㄴ", "ㅈ"], ㄺ: ["ㄹ", "ㄱ"], ㄻ: ["ㄹ", "ㅁ"], ㄼ: ["ㄹ", "ㅂ"], ㄽ: ["ㄹ", "ㅆ"],
  ㄾ: ["ㄹ", "ㅌ"], ㄿ: ["ㄹ", "ㅍ"], ㅄ: ["ㅂ", "ㅆ"]
};
/** The seven sounds a syllable can end in. */
const CLOSED: Readonly<Record<string, string>> = {
  ㄲ: "ㄱ", ㅋ: "ㄱ", ㄳ: "ㄱ", ㄺ: "ㄱ", ㅅ: "ㄷ", ㅆ: "ㄷ", ㅈ: "ㄷ", ㅊ: "ㄷ", ㅌ: "ㄷ", ㅎ: "ㄷ", ㅍ: "ㅂ",
  ㅄ: "ㅂ", ㄿ: "ㅂ", ㄵ: "ㄴ", ㄶ: "ㄴ", ㄼ: "ㄹ", ㄽ: "ㄹ", ㄾ: "ㄹ", ㅀ: "ㄹ", ㄻ: "ㅁ"
};
const TENSE: Readonly<Record<string, string>> = { ㄱ: "ㄲ", ㄷ: "ㄸ", ㅂ: "ㅃ", ㅅ: "ㅆ", ㅈ: "ㅉ" };
const BREATHY: Readonly<Record<string, string>> = { ㄱ: "ㅋ", ㄷ: "ㅌ", ㅂ: "ㅍ", ㅈ: "ㅊ" };
const NASAL: Readonly<Record<string, string>> = { ㄱ: "ㅇ", ㄷ: "ㄴ", ㅂ: "ㅁ" };
/** What is left of a final ㅎ once it has breathed on the next consonant. */
const WITHOUT_H: Readonly<Record<string, string>> = { ㅎ: "", ㄶ: "ㄴ", ㅀ: "ㄹ" };

interface Syllable { initial: string; vowel: string; final: string }

const BLOCK = 0xAC00;
const isHangul = (letter: string) => letter >= "가" && letter <= "힣";

function takeApart(letter: string): Syllable {
  const at = letter.charCodeAt(0) - BLOCK;
  return { initial: INITIALS[Math.floor(at / 588)], vowel: VOWELS[Math.floor((at % 588) / 28)], final: FINALS[at % 28] };
}

const putTogether = ({ initial, vowel, final }: Syllable) => String.fromCharCode(
  BLOCK + INITIALS.indexOf(initial) * 588 + VOWELS.indexOf(vowel) * 28 + FINALS.indexOf(final));

/** Words of two syllables that add a ㄴ all the same. */
const ADDS_N = /^(담요|금융|검열|알약|물약|물엿|십육)/;

/** A word of two syllables, with or without 하다 or 되다. Of 198 whose second begins with a glide, 190 add no
    ㄴ: 필요 [피료], 번역 [버녁] (`experiments/computed-readings/`). */
const isSimple = (word: string) => /^..(하다|되다|히)?$/.test(word) && !ADDS_N.test(word);

/** Whether the spelling leaves open what is said where `right` follows `left`. */
function unsure(word: string, index: number, left: Syllable, right: Syllable): boolean {
  const next = word[index + 1];
  if (right.initial === "ㅇ" && left.final) {
    // An added ㄴ: 식용유, 두통약, 색연필, 꽃잎, 밭일, 맨입. The days of the week are never said so.
    if ("ㅑㅕㅛㅠㅒㅖ".includes(right.vowel)) return !word.startsWith("요일", index + 1) && !isSimple(word);
    if (next === "잎" || next === "잇" || (next === "일" && left.final !== "ㅇ")) return true;
    if ("낯홑옛맨".includes(word[index])) return true;
  }
  if ("ㄴㄹㅁㅇ".includes(left.final || " ")) {
    // Tensed after ㄹ in most Chinese words (설득하다 [설뜨카다]), and not in the others (칠십 is, 팔도 not).
    if (left.final === "ㄹ" && "ㄷㅅㅈ".includes(right.initial) && !(index === word.length - 2 && next === "다")) return true;
    // Second halves tensed in most compounds: 달빛 [달삗], 몸값 [몸깝], 맞춤법 [맏춤뻡], 탑승권 [탑씅꿘].
    if ("빛값짓것벗법권병증격".includes(next)) return true;
  }
  // ㄴ before ㄹ is ㄹㄹ (연락 [열락]), but not where a word takes a Chinese ending: 생산량 [생산냥].
  return left.final === "ㄴ" && right.initial === "ㄹ" && index > 0 && "량란력론료령로례룸".includes(next);
}

/** Second halves before which a final is said closed, as at the end of a word: 맛없다 [마덥따], 겉옷 [거돋]. */
const APART = ["없", "옷", "어른", "어치", "얼굴"];

function meet(word: string, index: number, left: Syllable, right: Syllable, verb: boolean): void {
  const { final } = left;
  const { initial } = right;
  if (!final) return;

  if (initial === "ㅇ") {
    if (final === "ㅇ") return;
    if (final in WITHOUT_H) {
      left.final = "";
      right.initial = WITHOUT_H[final] || "ㅇ";
      return;
    }
    const closed = CLOSED[final] ?? final;
    const joined = word[index + 1] !== "있" || "맛멋".includes(word[index]);
    if (word[index] === "첫" || !joined || APART.some((part) => word.startsWith(part, index + 1))) {
      left.final = "";
      right.initial = closed;
      return;
    }
    [left.final, right.initial] = SPLIT[final] ?? ["", final];
    // ㄷ and ㅌ before ㅣ: 같이 [가치], 굳이 [구지].
    if ("ㅣㅕ".includes(right.vowel)) right.initial = { ㄷ: "ㅈ", ㅌ: "ㅊ" }[right.initial] ?? right.initial;
    return;
  }

  if (final in WITHOUT_H && (initial in BREATHY || initial === "ㅅ")) {
    left.final = WITHOUT_H[final];
    right.initial = BREATHY[initial] ?? "ㅆ";
    return;
  }

  let closed = CLOSED[final] ?? final;
  if (word[index] === "밟" || (word[index] === "넓" && "적죽둥".includes(word[index + 1]))) closed = "ㅂ";
  if (initial === "ㅎ" && (closed in NASAL || final === "ㄵ" || final === "ㄼ")) {
    // 축하 [추카], 맞히다 [마치다], 앉히다 [안치다], 밝히다 [발키다], 닫히다 [다치다].
    const breathed = final === "ㅈ" || final === "ㄵ" ? "ㅈ" : final === "ㄼ" ? "ㅂ" : closed;
    right.initial = "ㄷㅌ".includes(final) && right.vowel === "ㅣ" ? "ㅊ" : BREATHY[breathed];
    left.final = final === "ㄵ" ? "ㄴ" : final === "ㄺ" || final === "ㄼ" ? "ㄹ" : "";
    return;
  }
  // A verb's ㄺ before ㄱ is ㄹ (읽기 [일끼]); a noun's is ㄱ (닭고기 [닥꼬기]).
  if (final === "ㄺ" && initial === "ㄱ" && !"닭흙".includes(word[index])) closed = "ㄹ";

  const ending = verb && index === word.length - 2 && word.endsWith("다");
  if (initial in TENSE && (closed in NASAL || ["ㄵ", "ㄺ", "ㄼ", "ㄾ"].includes(final)
      // A verb's own ㄴ or ㅁ before its ending: 신다 [신따], 젊다 [점따].
      || (ending && ["ㄴ", "ㅁ", "ㄻ"].includes(final)))) right.initial = TENSE[initial];

  if ("ㄴㅁ".includes(initial) && closed in NASAL) closed = NASAL[closed];
  else if (initial === "ㄹ" && closed === "ㄴ") closed = "ㄹ";
  else if (initial === "ㄹ" && closed !== "ㄹ") {
    right.initial = "ㄴ";
    closed = NASAL[closed] ?? closed;
  }
  if (initial === "ㄴ" && closed === "ㄹ") right.initial = "ㄹ";
  left.final = closed;
}

function wordReading(word: string, verb: boolean): string | null {
  const written = [...word].map(takeApart);
  if (written.some((syllable, index) => index + 1 < written.length && unsure(word, index, syllable, written[index + 1]))) return null;
  const said = written.map((syllable) => ({
    ...syllable,
    // 희망 [히망], 무늬 [무니].
    vowel: syllable.vowel === "ㅢ" && syllable.initial !== "ㅇ" ? "ㅣ" : syllable.vowel
  }));
  said.forEach((syllable, index) => {
    if (index + 1 < said.length) meet(word, index, syllable, said[index + 1], verb);
    else syllable.final = CLOSED[syllable.final] ?? syllable.final;
  });
  for (const syllable of said) {
    // 가져가다 [가저가다]: no glide after ㅈ, ㅉ or ㅊ.
    if ("ㅈㅉㅊ".includes(syllable.initial)) {
      syllable.vowel = { ㅑ: "ㅏ", ㅕ: "ㅓ", ㅛ: "ㅗ", ㅠ: "ㅜ" }[syllable.vowel] ?? syllable.vowel;
    }
  }
  return said.map(putTogether).join("");
}

/**
 * The word as it is said, or null when that is how it is spelled or the spelling does not settle it.
 * `verb` is whether it is a verb or adjective in its dictionary form, whose ending is said its own way.
 */
export function koreanReading(headword: string, verb = false): string | null {
  const words = headword.normalize("NFC").trim().split(/\s+/);
  if (!words.every((word) => word && [...word].every(isHangul))) return null;
  const said = words.map((word) => wordReading(word, verb));
  const reading = said.every((word) => word !== null) ? said.join(" ") : null;
  return reading === words.join(" ") ? null : reading;
}
