/**
 * Pure derivation from what the external dictionaries answered to what the interface renders.
 *
 * The same standing as `selectors.ts`, and for the same reason: nothing here touches storage or the
 * network, so the whole external search and article surface is testable without a device holding a
 * single artifact. `dictionaries.ts` owns the transports; this owns what their answers mean.
 *
 * Two rules run through all of it. **These are never Acervo records.** They carry no id, no
 * revision and no study state, they are ordered separately from the owner's own words and they are
 * never interleaved with them. And **the source's own words are kept**: `posLabel` is displayed
 * verbatim, never bucketed into Acervo's part-of-speech enum, which §11.3 established does not
 * survive contact with real dictionaries.
 */

import type { OnlineArticle } from "./api";
import { unvowelled, type DictionaryArticle, type DictionaryEntry, type DictionaryTier } from "./dictionary";
import type { LookupResult } from "./dictionaries";
import { normaliseDictionaryHtml, TRANSCRIPTION, type DictionaryLanguages } from "./externalHtml";
import { computedReading } from "./computedReading";
import { isMandarin } from "./languages";
import { accentedPinyin, accentedPinyinInText } from "./pinyin";
import { BLOCK } from "./quoted";

/** Where an answer came from. The interface says this out loud so nothing looks offline that isn't. */
export type ExternalOrigin = "device" | "server" | "online";

export interface SourceRef {
  dictionaryId: string;
  name: string;
  origin: ExternalOrigin;
}

/** One headword a dictionary holds. The gloss arrives later — listing costs far less than reading. */
export interface RawHit extends SourceRef {
  word: string;
  gloss?: string | null;
  glossLang?: string | null;
}

export interface ExternalRow {
  word: string;
  gloss: string;
  /** What the gloss is written in; null where that is two languages or none. */
  glossLang: string | null;
  /** Every dictionary holding this word, best first. A row is a word, not a word-per-dictionary. */
  sources: SourceRef[];
  /** The nearest source, which decides the plate: stored here, on the server, or out on the web. */
  origin: ExternalOrigin;
}

export interface ExternalSection extends SourceRef {
  attribution: string;
  licence: string;
  /** What the catalogue says this dictionary is in, which an `html` payload never carries itself. */
  sourceLang: string;
  /** And what it is written in, which an online answer never carries either. */
  targetLang: string;
  tier: DictionaryTier;
  /** `fields` and online sources. Render-only — `posLabel` is free text, `pos` may be absent. */
  articles: DictionaryArticle[];
  /** `html` sources: already sanitised and restyled by `externalHtml.ts`. */
  html: string;
}

export interface ExternalEntry {
  word: string;
  language: string | null;
  reading: string | null;
  ipa: string | null;
  /** The first source's parts of speech, joined: `verb / noun`. */
  posLabel: string | null;
  /** The first source's genders, joined: `masculine / feminine`. */
  gender: string | null;
  sections: ExternalSection[];
}

/** A code the catalogue gives, as a `lang`: nothing for a source of any language, whose code is `*`. */
export const saidLanguage = (code: string | null | undefined): string | undefined =>
  code && code !== "*" ? code : undefined;

/** A noun's genders as one line, or `null` when the source gives none. */
export const genderOf = (article: DictionaryArticle): string | null =>
  article.genders?.length ? article.genders.join(" / ") : null;

/** The source's own word for an article's part of speech, or Acervo's where it gave none. */
export const posOf = (article: DictionaryArticle): string | null =>
  (article.posLabel ?? article.pos)?.trim() || null;

/** Every part of speech a source has the word as. A source has one article for each. */
const posesOf = (articles: DictionaryArticle[]): string[] =>
  [...new Set(articles.map(posOf).filter((pos): pos is string => pos !== null))];

/* ── ordering ───────────────────────────────────────────────────────────
   Nearest source first, everywhere: what this device holds answers before what the server holds,
   which answers before the web. It is also the order the artifact reader resolves in, so the two
   never disagree about which copy of a dictionary is "the" one. */

const ORIGIN_ORDER: Record<ExternalOrigin, number> = { device: 0, server: 1, online: 2 };

const encoder = new TextEncoder();

/**
 * Byte-wise comparison, matching the order the dictionary index is built in.
 *
 * Deliberately not `localeCompare` and not `<`: JavaScript compares UTF-16 code units, which
 * disagrees with UTF-8 byte order above the BMP (§11.2). Using one order in the reader and another
 * in the list would put rows in an order the reader would not reproduce.
 */
function compareWords(left: string, right: string): number {
  const a = encoder.encode(left);
  const b = encoder.encode(right);
  const limit = Math.min(a.length, b.length);
  for (let index = 0; index < limit; index += 1) {
    if (a[index] !== b[index]) return a[index] < b[index] ? -1 : 1;
  }
  return a.length - b.length;
}

/** The spelling the compiler also stores as an alias, so `Casa` and `casa` are one row. */
const folded = (word: string): string => word.normalize("NFC").toLowerCase();

/**
 * Every headword any dictionary offered, as one ranked list.
 *
 * Three dictionaries holding `casa` is one row naming three sources, not three rows of `casa`.
 * Grouping by dictionary was the alternative and it floods the section: the reader is looking for a
 * word, and which books happen to carry it is a fact about the word, not a way to organise it.
 */
export function mergeHits(query: string, hits: RawHit[]): ExternalRow[] {
  const targets = new Set([folded(query.trim()), folded(unvowelled(query.trim()))]);
  const rows = new Map<string, ExternalRow>();
  for (const hit of hits) {
    const key = folded(hit.word);
    const existing = rows.get(key);
    const source: SourceRef = { dictionaryId: hit.dictionaryId, name: hit.name, origin: hit.origin };
    if (!existing) {
      rows.set(key, { word: hit.word, gloss: hit.gloss?.trim() ?? "", glossLang: hit.glossLang ?? null,
                      sources: [source], origin: hit.origin });
      continue;
    }
    if (!existing.sources.some((candidate) => candidate.dictionaryId === hit.dictionaryId)) {
      existing.sources.push(source);
    }
    // The first gloss offered wins, so the list does not flicker as slower sources land.
    if (!existing.gloss && hit.gloss?.trim()) {
      existing.gloss = hit.gloss.trim();
      existing.glossLang = hit.glossLang ?? null;
    }
    if (ORIGIN_ORDER[hit.origin] < ORIGIN_ORDER[existing.origin]) existing.origin = hit.origin;
  }

  for (const row of rows.values()) {
    row.sources.sort((left, right) => ORIGIN_ORDER[left.origin] - ORIGIN_ORDER[right.origin]
      || left.name.localeCompare(right.name));
  }

  return [...rows.values()].sort((left, right) => {
    // The word actually typed comes first even when it sorts late — it is the answer to the question.
    const exact = Number(targets.has(folded(right.word))) - Number(targets.has(folded(left.word)));
    if (exact) return exact;
    if (left.word.length !== right.word.length) return left.word.length - right.word.length;
    return compareWords(left.word, right.word);
  });
}

/* ── the gloss on a row ─────────────────────────────────────────────────
   One line, from whatever the source actually has. A dictionary's first definition is not a gloss
   in Acervo's sense and is not stored as one; it is the best one-line answer available, and saying
   nothing would make the row unreadable. */

const FIRST_LINE_LIMIT = 140;

function clamp(line: string): string {
  const collapsed = line.replace(/\s+/g, " ").trim();
  return collapsed.length > FIRST_LINE_LIMIT ? `${collapsed.slice(0, FIRST_LINE_LIMIT - 1).trimEnd()}…` : collapsed;
}

/** A dictionary's two languages as the catalogue gives them, for a payload that names neither. */
export const languagesOf = (entry: { sourceLang: string; targetLang: string }): DictionaryLanguages =>
  ({ word: saidLanguage(entry.sourceLang) ?? null, prose: saidLanguage(entry.targetLang) ?? null });

/** The language everything is in, or null: a line in two is marked as neither, since a wrong mark is worse than none. */
function shared(languages: Iterable<string | null>): string | null {
  const [first = null, ...others] = new Set(languages);
  return others.length ? null : first;
}

/** The one-line form of an entry, for the search row. Empty when the payload says nothing useful. */
export function glossOf(entry: DictionaryEntry, languages: DictionaryLanguages): Pick<ExternalRow, "gloss" | "glossLang"> {
  if (entry.tier === "fields") {
    // An article may have a reading and no senses (CC-Canto readings), and the reading is then what it says.
    const senses = (entry.articles ?? [])
      .flatMap((article) => article.senses.map((sense) => ({
        definition: sense.definition.trim(), lang: sense.definitionLang ?? article.definitionLang ?? languages.prose
      })))
      .filter((sense) => sense.definition).slice(0, 3);
    if (senses.length) {
      return { gloss: clamp(senses.map((sense) => sense.definition).join("; ")), glossLang: shared(senses.map((sense) => sense.lang)) };
    }
    const readings = [...new Set((entry.articles ?? []).map((article) => article.reading ?? "").filter(Boolean))];
    return { gloss: clamp(readings.join("; ")), glossLang: null };
  }
  // An html payload has no field to read, so the visible text is the honest answer — but its
  // structure is the only thing separating one meaning from the next, and `textContent` throws that
  // away: `noun`, `brothel`, `whorehouse` came out as `nounbrothelwhorehouse`.
  const body = new DOMParser().parseFromString(
    `<body>${normaliseDictionaryHtml(entry.html ?? "", entry.word, languages)}</body>`, "text/html").body;
  const languagesIn = (block: Element) =>
    [block, ...block.querySelectorAll("*")].filter((node) => node.matches(BLOCK)).map((node) => node.getAttribute("lang"));
  /** Marks that say something *about* the word rather than what it means, and sentences that only use it. A fold holds
      its grammar and etymology, and quotes other languages. */
  const ASIDE = ".ext-gram, .ext-tag, .ext-tags, .ext-links, .ext-formof, .ext-ex, details";
  const parts = new Map<string, (string | null)[]>();
  let length = -2;
  // `div` is in the list because a source that wraps nothing leaves its definition loose inside
  // one; a wrapper contributes nothing anyway, since only a block's own words are taken.
  for (const node of body.querySelectorAll("li, p, div")) {
    if (length > FIRST_LINE_LIMIT) break;
    if (node.closest(ASIDE)) continue;
    // This block's own words: a clone with the nested blocks taken out, so a definition and the
    // translation beneath it are two parts rather than one run-on, and neither is counted twice.
    const own = node.cloneNode(true) as Element;
    own.querySelectorAll("li, p, div, ol, ul, details").forEach((nested) => nested.remove());
    // Many WikDict entries open with a line of transcriptions, up to ten of them, which left no room for the meaning.
    const lead = own.firstChild;
    if (lead?.nextSibling?.nodeName === "BR" && TRANSCRIPTION.test(lead.textContent!.trim())) lead.remove();
    const line = (own.textContent ?? "").replace(/\s+/g, " ").trim();
    if (!line || parts.has(line)) continue;
    parts.set(line, languagesIn(own));
    length += line.length + 2;
  }
  return parts.size
    ? { gloss: clamp([...parts.keys()].join("; ")), glossLang: shared([...parts.values()].flat()) }
    : { gloss: clamp(body.textContent ?? ""), glossLang: shared(languagesIn(body)) };
}

/**
 * How many external rows a search shows.
 *
 * The cap is not tidiness. Every row shown gets its meaning read out of the dictionary that holds
 * it, and a merged search across ten dictionaries produces far more rows than are worth paying that
 * for — `casa` matched thirty-four. Showing what is not described, as a column of em-dashes, is
 * worse than not showing it: it reads as a search that found nothing.
 */
export const EXTERNAL_ROW_LIMIT = 12;

/* ── cleaning what the sources actually contain ─────────────────────────
   Surveyed across all 45 compiled dictionaries rather than guessed at. None of this invents
   anything: it removes markup the source never meant to publish, promotes a label the source
   already wrote to the field it belongs in, and collapses senses that say the same thing twice. A
   source that is genuinely poor stays poor — that is its own business — but it should not also
   look broken. */

/** `[[учебный]] [[пример]]` — FreeDict and TEI carry wiki link syntax straight through. */
const WIKI_LINK = /\[\[([^\]|]*\|)?([^\]]+)\]\]/g;

/**
 * `Química| Compuesto orgánico…` — WikDict writes the domain and the definition into one string.
 *
 * The pipe is only a label when a space follows it and the left side is short and bracket-free.
 * CC-CEDICT's `呂梁市|吕梁市[Lu:3 liang2 Shi4]` is a cross-reference in the middle of a sentence and
 * matches none of that, which is why the test for it is this fussy.
 */
const LABELLED = /^([^|[\]]{1,28})\|[ \t]+(\S[\s\S]*)$/;

function cleanText(value: string): string {
  return accentedPinyinInText(value
    .replace(WIKI_LINK, (_match, _target, label: string) => label)
    .replace(/\s+/g, " ")
    .trim());
}

/**
 * The key two senses are "the same" under.
 *
 * Combining acute is stripped because Russian dictionaries mark stress with it and list the same
 * word twice, once marked and once not. Precomposed accents — Spanish `papá` against `papa` — are
 * untouched by that, which is the whole reason it is `\u0301` and not a diacritic strip.
 */
function senseKey(definition: string): string {
  return definition.normalize("NFC").replace(/\u0301/g, "").toLowerCase();
}

type Sense = DictionaryArticle["senses"][number];

/** A list of words, each once. `undefined` rather than empty, so a merge and a page read the same way. */
function cleanWords(words: string[] | undefined): string[] | undefined {
  const kept = [...new Set((words ?? []).map(cleanText).filter(Boolean))];
  return kept.length ? kept : undefined;
}

function cleanSenses(senses: Sense[]): Sense[] {
  const kept = new Map<string, Sense>();
  for (const sense of senses) {
    let definition = cleanText(sense.definition ?? "");
    let domain = sense.domain?.trim() || undefined;
    const labelled = LABELLED.exec(definition);
    if (labelled) {
      // The source wrote a domain; it belongs in the field the interface already has for one.
      domain = domain ?? cleanText(labelled[1]);
      definition = labelled[2].trim();
    }
    // `inflection of lastimar:` — wiktextract leaves the colon in front of a tag list that the
    // artifact does not carry, so it dangles.
    definition = definition.replace(/[:,;]\s*$/, "");
    if (!definition) continue;

    const examples = (sense.examples ?? [])
      .map((example) => ({ ...example, text: cleanText(example.text),
                           translation: example.translation ? cleanText(example.translation) : example.translation }))
      .filter((example) => example.text);

    const key = senseKey(definition);
    const existing = kept.get(key);
    if (!existing) {
      kept.set(key, { ...sense, definition, domain, examples: examples.length ? examples : undefined,
                      synonyms: cleanWords(sense.synonyms), antonyms: cleanWords(sense.antonyms) });
      continue;
    }
    existing.synonyms = cleanWords([...(existing.synonyms ?? []), ...(sense.synonyms ?? [])]);
    existing.antonyms = cleanWords([...(existing.antonyms ?? []), ...(sense.antonyms ?? [])]);
    // The same sense twice, one copy carrying the examples: `malo` lists "bad (of bad quality)"
    // bare and then again with three sentences. Keeping both loses nothing but reads as a fault.
    const merged = [...(existing.examples ?? []), ...examples];
    const seen = new Set<string>();
    existing.examples = merged.filter((example) => {
      const id = senseKey(example.text);
      if (seen.has(id)) return false;
      seen.add(id);
      return true;
    });
    if (!existing.examples.length) delete existing.examples;
    existing.domain = existing.domain ?? domain;
  }
  return [...kept.values()];
}

/** The dots beside a syllable of Middle Korean (`먹다〮`), in the history of most Korean words. No common font has
    them, and one it lacks takes its syllable with it: both are drawn as boxes. */
const MIDDLE_KOREAN_TONES = /[\u302E\u302F]/g;

export function cleanArticle(article: DictionaryArticle): DictionaryArticle {
  const headword = article.headword?.trim() ?? "";
  const reading = article.reading?.trim();
  const language = article.language ?? "";
  return {
    ...article,
    headword,
    // JMdict stores the reading even when it is the headword — `ゼーマンこうか` under itself — and
    // printing a word twice under itself says nothing. CC-CEDICT stores `Fang1 shan1 Xian4`,
    // which is the storage format rather than the word (`pinyin.ts`). No other
    // language's reading is Pinyin: read so, Jyutping's `saang1` would become `sāang`.
    // A source with no reading gets the one the word itself gives, as a word of the owner's own does.
    reading: !reading || reading === headword
      ? computedReading({ language, headword, ipa: article.ipa, pos: article.pos }) ?? undefined
      : !language || isMandarin(language) ? accentedPinyin(reading) : reading,
    senses: cleanSenses(article.senses ?? []),
    synonyms: cleanWords(article.synonyms),
    antonyms: cleanWords(article.antonyms),
    etymology: article.etymology?.map((text) => text.replace(MIDDLE_KOREAN_TONES, "").split("\n").map(cleanText).filter(Boolean).join("\n")).filter(Boolean)
  };
}

/** The verb *ser* and the noun *ser* have one origin, and a source repeats it over each: said once a section. */
function etymologiesOnce(articles: DictionaryArticle[]): DictionaryArticle[] {
  const said = new Set<string>();
  return articles.map((article) => {
    const fresh = article.etymology?.filter((text) => !said.has(text));
    fresh?.forEach((text) => said.add(text));
    return { ...article, etymology: fresh?.length ? fresh : undefined };
  });
}

/* ── the article ────────────────────────────────────────────────────────
   One page with a section per source, in resolution order, rather than a tab per dictionary. What
   several dictionaries say about a word is worth reading together — that is most of why anyone
   installs more than one — and jumping between sources is navigation, not a change of view. */

/** An online answer is a narrower `DictionaryArticle`, so one renderer serves both. */
function fromOnline(article: OnlineArticle): DictionaryArticle {
  return {
    headword: article.headword,
    language: article.language,
    ipa: article.ipa,
    posLabel: article.posLabel,
    senses: article.senses.map((sense) => ({
      definition: sense.definition,
      examples: sense.examples?.map((example) => ({
        text: example.text,
        translation: example.translation ?? undefined
      }))
    }))
  };
}

/** A mapped entry leads a restyled one: it is the section that looks most like an Acervo article. */
const tierRank = (result: LookupResult) => (result.entry?.tier === "html" ? 1 : 0);

export function externalEntryOf(word: string, results: LookupResult[]): ExternalEntry {
  const sections: ExternalSection[] = results
    .slice()
    .sort((left, right) => ORIGIN_ORDER[left.origin] - ORIGIN_ORDER[right.origin]
      || tierRank(left) - tierRank(right)
      || left.name.localeCompare(right.name))
    .map((result) => ({
      dictionaryId: result.dictionaryId,
      name: result.name,
      origin: result.origin,
      attribution: result.attribution,
      licence: result.licence,
      sourceLang: result.sourceLang,
      targetLang: result.targetLang,
      tier: result.entry?.tier ?? "fields",
      articles: etymologiesOnce((result.articles
        ? result.articles.map(fromOnline)
        : result.entry?.articles ?? []).map(cleanArticle)),
      html: result.entry?.tier === "html"
        ? normaliseDictionaryHtml(result.entry.html ?? "", result.entry.word, languagesOf(result))
        : ""
    }));

  // The masthead takes the first source that knows each fact. Every section still shows its own,
  // so nothing is hidden by the choice — it only decides what is said once, at the top.
  const articles = sections.flatMap((section) => section.articles);
  const firstOf = (pick: (article: DictionaryArticle) => string | undefined): string | null =>
    articles.map(pick).find((value) => value && value.trim())?.trim() ?? null;

  // An `html` section carries no fields at all, so without the catalogue's answer the masthead of
  // a WikDict-only entry could not even say which language the word is in.
  const declared = sections.map((section) => section.sourceLang)
    .find((code) => saidLanguage(code));
  return {
    word,
    language: firstOf((article) => article.language) ?? declared ?? null,
    reading: firstOf((article) => article.reading),
    ipa: firstOf((article) => article.ipa),
    // Every one the first source has, and not only its first article's: `ask` is a verb and a noun.
    posLabel: sections.map((section) => posesOf(section.articles)).find((poses) => poses.length)
      ?.join(" / ") ?? null,
    gender: firstOf((article) => genderOf(article) ?? undefined),
    sections
  };
}

const relatives = ({ synonyms, antonyms }: Pick<Sense, "synonyms" | "antonyms">, indent: string): string[] => [
  ...(synonyms?.length ? [`${indent}Synonyms: ${synonyms.join(", ")}`] : []),
  ...(antonyms?.length ? [`${indent}Antonyms: ${antonyms.join(", ")}`] : [])
];

/**
 * The entry as plain text, for a conversation about what the reader has on screen.
 *
 * Deliberately built from the *rendered* model rather than the raw payloads: what goes to the model
 * should be what is on screen, not a second, richer thing the reader never agreed to. So the etymology
 * and the forms, which are folded, are not in it.
 */
export function referenceTextOf(entry: ExternalEntry): string {
  const lines: string[] = [];
  for (const section of entry.sections) {
    lines.push(`## ${section.name}`);
    for (const article of section.articles) {
      const heading = [article.headword, article.reading, article.ipa,
                       posOf(article), genderOf(article)].filter(Boolean).join(" · ");
      if (heading) lines.push(heading);
      article.senses.forEach((sense, index) => {
        lines.push(`${index + 1}. ${sense.definition}${sense.domain ? ` (${sense.domain})` : ""}`);
        for (const example of sense.examples ?? []) {
          lines.push(`   - ${example.text}${example.translation ? ` — ${example.translation}` : ""}`);
        }
        lines.push(...relatives(sense, "   "));
      });
      lines.push(...relatives(article, ""));
    }
    if (section.html) {
      const body = new DOMParser().parseFromString(`<body>${section.html}</body>`, "text/html");
      for (const node of body.body.querySelectorAll("li, p, div, tr, summary, br")) {
        node.parentNode?.insertBefore(body.createTextNode("\n"), node);
      }
      lines.push(...(body.body.textContent ?? "").split("\n")
        .map((line) => line.replace(/\s+/g, " ").trim()).filter(Boolean));
    }
  }
  return lines.join("\n");
}
