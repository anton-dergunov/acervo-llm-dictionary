/**
 * One character of a Mandarin word: what it is made of, which part carries the meaning and which the
 * sound, and the owner's other words written with it (`docs/features/articles.md`, "The character card").
 *
 * **A part is drawn from the character's own strokes**, lit where they are among the rest, never as a
 * letter of its own: parts such as ⺼ and ⺮ are missing from Android's fonts. The strokes are the Write
 * sheet's, which the device already keeps. The letter is shown only where those have not arrived.
 */

import { useCallback, useContext, useEffect, useMemo, useState } from "react";
import { BrushIcon } from "../icons";
import { LookUpContext } from "../LookUpSheet";
import { hanziColumns, ReadingText } from "../Reading";
import { wordsWithCharacter } from "../selectors";
import { WordPanel } from "../WordPanel";
import { BOX, character as characterOf, FLIP, hanCharacters, type CharacterStrokes } from "../writing/strokeData";
import { strokeStore } from "../writing/strokeStore";
import { characterParts, type CharacterParts, type Part, type Role } from "./tables";

const ROLE_WORDS: Record<Role, string> = { meaning: "Meaning", sound: "Sound", both: "Meaning and sound" };
/** What fits beneath the parts without a list to scroll through. */
const FIRST_WORDS = 8;

/** The character with some of its strokes lit, each in its part's colour. */
function Drawn({ character, strokes, parts, dim, className }: {
  character: string; strokes: CharacterStrokes | null; parts: readonly Part[];
  /** Whether the strokes of no lit part stand back. */
  dim: boolean; className: string;
}) {
  if (!strokes) return <span className={`${className} char-letter`} lang="zh" aria-hidden="true">{dim ? parts[0]?.character : character}</span>;
  const roleOf = (stroke: number) => parts.find((part) => part.strokes.includes(stroke));
  return <svg className={className} viewBox={`0 0 ${BOX} ${BOX}`} aria-hidden="true">
    <g transform={FLIP}>{characterOf(character, strokes).strokes.map(({ outline, index }) => {
      const part = roleOf(index);
      return <path key={index} d={outline} className={part ? `lit ${part.role ?? "plain"}` : dim ? "dim" : "lit plain"} />;
    })}</g>
  </svg>;
}

type Loaded =
  | { state: "loading" }
  | { state: "failed"; message: string }
  | { state: "ready"; character: string; found: CharacterParts | null; strokes: CharacterStrokes | null };

export default function CharacterCard({ word, at, onChoose, onWrite, onClose }: {
  word: { id: string; vocabularyId: string; language: string; headword: string; reading: string | null; stored: boolean };
  /** Which of the word's Han characters. */
  at: number;
  onChoose(at: number): void;
  onWrite(at: number): void;
  onClose(): void;
}) {
  const symbols = useMemo(() => hanCharacters(word.headword), [word.headword]);
  const character = symbols[at] ?? symbols[0];
  const services = useContext(LookUpContext);
  const [loaded, setLoaded] = useState<Loaded>({ state: "loading" });
  const [all, setAll] = useState(false);

  useEffect(() => {
    let current = true;
    setAll(false);
    Promise.all([characterParts(character), strokeStore().strokesOf([character], "zh").catch(() => null)]).then(
      ([found, strokes]) => {
        if (current) setLoaded({ state: "ready", character, found, strokes: strokes?.found.get(character) ?? null });
      },
      (error: unknown) => {
        if (current) setLoaded({ state: "failed", message: error instanceof Error ? error.message : "The character table could not be read." });
      });
    return () => { current = false; };
  }, [character]);

  /* The reading it has in this word: 行 is háng in 银行 and xíng in 行李. */
  const said = useMemo(() => {
    const columns = hanziColumns(word);
    return columns?.length === symbols.length ? columns[at]?.syllable.text ?? null : null;
  }, [word, symbols.length, at]);

  const others = useMemo(() => services?.graph
    ? wordsWithCharacter(services.graph, word.vocabularyId, character, word.id) : [],
  [services?.graph, word.vocabularyId, word.id, character]);
  const open = useCallback((id: string) => { onClose(); services?.open(id, null); }, [services, onClose]);

  const ready = loaded.state === "ready" && loaded.character === character ? loaded : null;
  const parts = ready?.found?.parts ?? [];
  const reading = said ?? ready?.found?.reading;

  return <WordPanel label={`The character ${character}`} opener=".char-open" className=" char-panel" onClose={onClose}
    heading={<div className="char-tabs" role="group" aria-label="Characters">
      {symbols.map((one, index) => <button key={index} type="button" lang={word.language}
        className={index === at ? "on" : ""} aria-current={index === at} onClick={() => onChoose(index)}>{one}</button>)}
    </div>}>
    <div className="char-top">
      {ready ? <Drawn character={character} strokes={ready.strokes} parts={parts} dim={false} className="char-big" />
        : <span className="char-big" />}
      <div className="char-about">
        {reading && <p className="char-reading"><ReadingText reading={reading} language={word.language} /></p>}
        {ready?.found?.meaning && <p className="char-meaning" lang="en">{ready.found.meaning}</p>}
        <button type="button" className="tb-btn char-write" onClick={() => onWrite(at)}><BrushIcon />Write</button>
      </div>
    </div>
    {loaded.state === "failed" && <p className="ipa-error" role="status">{loaded.message}</p>}
    {ready && !ready.found && <p className="char-none">There is nothing about this character in the table.</p>}
    {parts.some((part) => part.role || part.times > 1 || parts.length > 1) && <section aria-label="Parts">
      <h3>Parts</h3>
      <ul className="char-parts">{parts.map((part, index) => <li key={index} aria-label={`Part ${part.character}`}>
        <Drawn character={character} strokes={ready?.strokes ?? null} parts={[part]} dim className="char-part" />
        <div>
          <p className="char-part-line">
            {part.reading && <span className="char-part-reading"><ReadingText reading={part.reading} language="zh" /></span>}
            {part.times > 1 && <span className="char-times">×{part.times}</span>}
            {part.role && <span className={`char-role ${part.role}`}>{ROLE_WORDS[part.role]}</span>}
          </p>
          {part.meaning && <p className="char-meaning" lang="en">{part.meaning}</p>}
        </div>
      </li>)}</ul>
    </section>}
    {others.length > 0 && <section aria-label="Your words with it">
      <h3>Your words with it</h3>
      <ul className="char-words">{others.slice(0, all ? undefined : FIRST_WORDS).map((other) => {
        const line = <>
          <span className="char-word" lang={other.language}>{other.headword}</span>
          {other.reading && <span className="char-word-reading"><ReadingText reading={other.reading} language={other.language} /></span>}
          <span className="char-gloss">{other.gloss}</span>
        </>;
        // A proposal is not left for another word: what it holds is not saved.
        return <li key={other.id}>{word.stored
          ? <button type="button" onClick={() => open(other.id)}>{line}</button>
          : <div>{line}</div>}</li>;
      })}</ul>
      {!all && others.length > FIRST_WORDS && <button type="button" className="strip-action char-more"
        onClick={() => setAll(true)}>Show all {others.length}</button>}
    </section>}
  </WordPanel>;
}
