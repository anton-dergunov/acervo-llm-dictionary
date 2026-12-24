/**
 * A word's reading as a learner reads it: what its spelling hides, drawn on the word where it can be.
 *
 * A reading is drawn from its parsed syllables, never from the stored string, so numbered and
 * tone-marked Pinyin look the same (`docs/features/articles.md`, "Readings"). On the word page a
 * Mandarin or Cantonese character stands over its own syllable with its tone's pitch contour above it,
 * and Japanese kanji have their hiragana over them, with a line over the morae said high that steps down
 * where the pitch falls (`accent.ts`); a Russian or Ukrainian word carries its stress mark
 * wherever it is a heading or a row. Elsewhere a reading is one line, with a Mandarin syllable in its
 * tone's colour, a Cantonese tone number raised and a Korean pronunciation in brackets. Any other
 * reading is shown as written. Which reading a word has is `computedReading.ts`.
 *
 * **Whatever is drawn on a headword is generated content**, from a `data-*` attribute, so the
 * element's text stays exactly the headword: what a selection reads aloud, a tap looks up, and a copy
 * takes.
 */

import { Fragment, type ReactNode } from "react";
import { isKana, pitchOf, shareMorae, splitAccent, type Mora } from "./accent";
import type { Lexeme } from "./domain";
import { isMandarin } from "./languages";
import { furigana, isJapanese, type FuriganaRun } from "./furigana";
import { alignJyutping, isCantonese, jyutpingSyllables } from "./jyutping";
import { alignHanzi, pinyinSyllables, type HanziColumn } from "./pinyin";
import { STRESS_MARK, stressedVowels } from "./stress";

type Readable = Pick<Lexeme, "language" | "headword" | "reading">;

/** The headword's characters paired with their syllables, or `null` where they do not pair. */
export function hanziColumns(lexeme: Readable): HanziColumn[] | null {
  if (!lexeme.reading || !isMandarin(lexeme.language)) return null;
  const syllables = pinyinSyllables(lexeme.reading);
  return syllables ? alignHanzi(lexeme.headword, syllables) : null;
}

type JyutpingColumns = NonNullable<ReturnType<typeof alignJyutping>>;

/** A headword that carries its own reading, which is then not said again on a line of its own. */
export type ReadHeadword =
  | { kind: "pinyin"; columns: HanziColumn[] }
  | { kind: "jyutping"; columns: JyutpingColumns }
  | { kind: "furigana"; runs: FuriganaRun[]; pitch: Mora[][] | null }
  | { kind: "kana"; pitch: Mora[] };

/** How the word page draws a headword with its reading, or `null` where the two do not line up. */
export function readHeadword(lexeme: Readable, accent: number | null = null): ReadHeadword | null {
  if (isJapanese(lexeme.language)) return readJapanese(lexeme.headword.trim(), splitAccent(lexeme.reading ?? "").kana, accent);
  if (!lexeme.reading) return null;
  if (isCantonese(lexeme.language)) {
    const syllables = jyutpingSyllables(lexeme.reading);
    const columns = syllables && alignJyutping(lexeme.headword, syllables);
    return columns && { kind: "jyutping", columns };
  }
  const columns = hanziColumns(lexeme);
  return columns && { kind: "pinyin", columns };
}

function readJapanese(headword: string, kana: string, accent: number | null): ReadHeadword | null {
  if (isKana(headword)) {
    const pitch = accent === null || (kana && kana !== headword) ? null : pitchOf(headword, accent);
    return pitch && { kind: "kana", pitch };
  }
  const runs = kana ? furigana(headword, kana) : null;
  if (!runs) return null;
  const spoken = runs.map((run) => run.reading ?? run.text);
  const pitch = accent === null ? null : pitchOf(spoken.join(""), accent);
  return { kind: "furigana", runs, pitch: pitch && shareMorae(pitch, spoken) };
}

const moraClass = ({ high, fall }: Mora) => `mora${high ? " high" : ""}${fall ? " fall" : ""}`;

/** Kana that is the text itself, a mora to an element for its line to stand on. */
function PitchedKana({ morae }: { morae: Mora[] }) {
  return <>{morae.map((mora, index) => <span key={index} className={moraClass(mora)}>{mora.kana}</span>)}</>;
}

/** The inside of a headword's own element, which keeps its `data-say`. */
export function HeadwordWithReading({ read }: { read: ReadHeadword }) {
  if (read.kind === "kana") return <PitchedKana morae={read.pitch} />;
  if (read.kind === "furigana" && read.pitch) return <>{read.runs.map((run, index) => run.reading
    // The hiragana one mora to an element, each empty and drawn from its attribute.
    ? <span key={index} className="kanji pitched"><span className="furi" aria-hidden="true">
      {read.pitch![index].map((mora, at) => <span key={at} className={moraClass(mora)} data-reading={mora.kana} />)}
    </span>{run.text}</span>
    : <PitchedKana key={index} morae={read.pitch![index]} />)}</>;
  if (read.kind === "furigana") return <>{read.runs.map((run, index) => run.reading
    ? <span key={index} className="kanji" data-reading={run.reading}>{run.text}</span>
    : <Fragment key={index}>{run.text}</Fragment>)}</>;
  if (read.kind === "jyutping") return <>{read.columns.map(({ character, syllable }, index) =>
    <span key={index} className={`hz jyut-${syllable.tone}`} data-reading={syllable.letters + syllable.tone}>
      {character}
    </span>)}</>;
  let lastFull: number | null = null;
  return <>{read.columns.map((column, index) => {
    const { tone } = column.syllable;
    // A neutral syllable has no pitch of its own: it lands where the full tone before it leaves the
    // voice, so its dot is drawn at that height (`after-1`…`after-4`). A run of neutral syllables
    // stays at the height of the first; one with no full tone before it sits in the middle.
    const after = tone === 5 && lastFull ? ` after-${lastFull}` : "";
    if (tone !== 5) lastFull = tone;
    return <span key={index} className={`hz tone-${tone}${after}`} data-reading={column.syllable.text}>
      {column.characters}
    </span>;
  })}</>;
}

/**
 * A headword with its stress marked where its transcriptions say, and as written everywhere else. The
 * stressed letter is in the text unmarked, and CSS draws the marked one in its place.
 */
export function StressedHeadword({ headword, ipas, language }: {
  headword: string; ipas: readonly (string | null | undefined)[]; language: string;
}) {
  const pieces: ReactNode[] = [];
  let from = 0;
  for (const at of stressedVowels(headword, ipas, language)) {
    pieces.push(headword.slice(from, at),
      <span key={at} className="stressed" data-stressed={headword[at] + STRESS_MARK}>{headword[at]}</span>);
    from = at + 1;
  }
  pieces.push(headword.slice(from));
  return <>{pieces}</>;
}

/**
 * A reading on one line: Mandarin syllables tone-marked and coloured by tone, Cantonese ones with the
 * tone number raised, Korean between the brackets its dictionaries write a pronunciation in, anything
 * else as written. A Japanese one has its accent drawn where the page gives it, for a word whose
 * hiragana could not be shared out to its kanji.
 */
export function ReadingText({ reading, language, accent = null }: { reading: string; language: string; accent?: number | null }) {
  if (isJapanese(language)) {
    const { kana } = splitAccent(reading);
    const pitch = accent === null ? null : pitchOf(kana, accent);
    return pitch ? <PitchedKana morae={pitch} /> : <>{kana}</>;
  }
  const jyutping = isCantonese(language) ? jyutpingSyllables(reading) : null;
  if (jyutping) return <>{jyutping.map(({ letters, tone }, index) => <Fragment key={index}>
    {index > 0 && " "}{letters}<sup className="tone-digit">{tone}</sup>
  </Fragment>)}</>;
  if (/^ko\b/i.test(language)) return <>[{reading}]</>;
  const syllables = isMandarin(language) ? pinyinSyllables(reading) : null;
  if (!syllables) return <>{reading}</>;
  return <>{syllables.map((syllable, index) => <Fragment key={index}>
    {syllable.before}<span className={`tone-${syllable.tone}`}>{syllable.text}</span>
  </Fragment>)}</>;
}
