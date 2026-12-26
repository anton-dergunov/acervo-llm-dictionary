/**
 * Presentation for the languages a replica happens to contain: a name and a flag for any tag.
 *
 * Configuration lives in the owner's `vocabularies` records (`docs/architecture/data-model.md`).
 * What is derived here is derived from the platform's own locale data, so it works offline and
 * nothing renders as a bare tag: a name from `Intl.DisplayNames`, and a flag from the vocabulary's
 * variety or, without one, from the region the language is most likely spoken in.
 */

import type { Vocabulary } from "./domain";

export interface LanguagePresentation {
  code: string;
  flag: string;
  name: string;
  glossLangs: string[];
}

/** Whether a tag is the language `of`, whatever its script or region: `en-GB` is `en`. */
const isOf = (code: string, of: string) => code.split("-")[0].toLowerCase() === of;

/**
 * The language a vocabulary of `code` is translated into until its owner says otherwise, and the one
 * to assume for a word in no vocabulary: English, and Spanish for English itself. What the owner's
 * other vocabularies use is theirs, so it decides nothing here.
 */
export function defaultGlossLanguage(code: string): string {
  return isOf(code, "en") ? "es" : "en";
}

/** The same for a new vocabulary, where an English one can follow what the browser is read in. */
export function newGlossLanguage(code: string, browser: readonly string[]): string {
  const other = isOf(code, "en") ? browser.find((tag) => !isOf(tag, "en")) : undefined;
  return other ? other.split("-")[0] : defaultGlossLanguage(code);
}

/** A language's name in English: "Spanish", "Chinese (Traditional)". The tag where none is known. */
export function languageName(code: string): string {
  try {
    return new Intl.DisplayNames(["en"], { type: "language", languageDisplay: "standard" }).of(code) ?? code;
  } catch {
    return code;
  }
}

/** The order for a list of languages: by the name shown, since nobody sees the code. */
export function byLanguageName(one: string, other: string): number {
  return languageName(one).localeCompare(languageName(other), "en");
}

/** The region a language is most likely spoken in, from the platform's likely subtags: `es` → `ES`. */
export function mainRegion(code: string): string | null {
  try {
    return new Intl.Locale(code).maximize().region ?? null;
  } catch {
    return null;
  }
}

/** A region's flag: `AR` → 🇦🇷. A wider region (`419`, Latin America) has none and gets a globe. */
export function flagOf(region: string | null | undefined): string {
  if (!region) return "🌐";
  if (!/^[A-Za-z]{2}$/.test(region)) return "🌐";
  return String.fromCodePoint(...[...region.toUpperCase()].map((letter) => 0x1F1E6 + letter.charCodeAt(0) - 65));
}

/** The flag a vocabulary shows: the owner's own, else its variety's, else its language's main region's. */
export function flagFor(vocabulary: Pick<Vocabulary, "language" | "flag" | "region">): string {
  return vocabulary.flag ?? automaticFlag(vocabulary.language, vocabulary.region);
}

/** The flag that follows a variety, before the owner pastes their own over it. */
export function automaticFlag(language: string, region: string | null): string {
  return flagOf(region ?? mainRegion(language));
}

export function languageOf(code: string): LanguagePresentation {
  return { code, flag: flagOf(mainRegion(code)), name: languageName(code), glossLangs: [defaultGlossLanguage(code)] };
}

/** What a configured vocabulary looks like in the switcher: its own labels, defaults behind them. */
export function presentationOf(vocabulary: Vocabulary): LanguagePresentation {
  return {
    code: vocabulary.language,
    flag: flagFor(vocabulary),
    name: vocabulary.displayName ?? languageName(vocabulary.language),
    glossLangs: vocabulary.glossLangs
  };
}

/**
 * Which languages to reach for when reducing a sense to one line: the vocabulary's own, most
 * preferred first, else the default for `code`, for something in no vocabulary of the owner's.
 */
export function glossLanguagesFor(vocabulary: Vocabulary | null | undefined, code: string): string[] {
  return vocabulary?.glossLangs ?? languageOf(code).glossLangs;
}

/** The language usage notes are written in: the vocabulary's choice, else the first gloss language. */
export function notesLanguageFor(vocabulary: Vocabulary | null | undefined, code: string): string {
  return vocabulary?.notesLang ?? glossLanguagesFor(vocabulary, code)[0] ?? code;
}

/* ── varieties ───────────────────────────────────────────────────────── */

/** A region subtag of a locale: `AR` of `es-AR`, `CN` of `zh-Hans-CN`. Null for a bare language. */
export function regionOf(locale: string | null | undefined): string | null {
  const found = (locale ?? "").split("-").slice(1).find((part) => /^([A-Za-z]{2}|\d{3})$/.test(part));
  return found ? found.toUpperCase() : null;
}

/** A locale without its region: `es` of `es-AR`, `zh-Hans` of `zh-Hans-CN`. */
export function withoutRegion(locale: string): string {
  const [language, script] = locale.split("-");
  return script?.length === 4 ? `${language}-${script}` : language;
}

/** The locale a vocabulary is heard in: `es-AR` for Spanish set to Argentina, else its bare language. */
export function localeOf(vocabulary: Pick<Vocabulary, "language" | "region">): string {
  return vocabulary.region ? `${withoutRegion(vocabulary.language)}-${vocabulary.region.toUpperCase()}` : vocabulary.language;
}

/** What a locale is called: "Spanish · Argentina", or "Spanish" with no region. */
export function localeName(locale: string): string {
  const region = regionOf(locale);
  return region ? `${languageName(withoutRegion(locale))} · ${regionName(region)}` : languageName(locale);
}

/**
 * The variety whose speakers a search of recorded speech puts first: `es-MX` for a Spanish vocabulary
 * set to Mexico. Null where none is chosen, or where it is wider than a country (`419`), which is no
 * channel's home.
 */
export function speechVariety(vocabulary: Pick<Vocabulary, "region"> | null | undefined, code: string): string | null {
  const region = vocabulary?.region;
  if (!region || !/^[A-Za-z]{2}$/.test(region)) return null;
  return localeOf({ language: code, region });
}

/** What a region is called: "Argentina", "Latin America". The code where the platform has no name. */
export function regionName(region: string): string {
  try {
    return new Intl.DisplayNames(["en"], { type: "region" }).of(region) ?? region;
  } catch {
    return region;
  }
}

/**
 * The varieties a vocabulary may choose, as `{value, label}` with each one's flag: the regions the
 * server derived from CLDR for the language, most speakers first, then any a voice is `declared`
 * for, then the one already chosen — so a choice never disappears from its own list.
 */
export function varietyOptions(choices: readonly string[], declared: Iterable<string> = [], current?: string | null): { value: string; label: string }[] {
  const regions = [...choices];
  for (const region of [...[...declared].map(regionOf), current ?? null]) {
    if (region && !regions.includes(region)) regions.push(region);
  }
  return regions.map((region) => ({ value: region, label: `${flagOf(region)} ${regionName(region)}` }));
}

/**
 * Whether a lexeme's reading is Hanyu Pinyin: Mandarin, written in either script.
 *
 * The same prefix test that makes a reading required for Chinese, less Cantonese, whose reading is
 * Jyutping with six tones and must never be given Mandarin's marks. A Cantonese reading under a
 * plain `zh` tag is safe anyway: it does not parse as Pinyin, so it is shown as written.
 */
export function isMandarin(language: string): boolean {
  const lower = language.toLowerCase();
  if (lower.startsWith("cmn")) return true;
  return lower.startsWith("zh") && !/^zh-yue\b/.test(lower);
}
