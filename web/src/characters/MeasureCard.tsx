/**
 * What each of a noun's measure words counts, so a learner can choose between them
 * (`docs/features/articles.md`, "Measure words").
 */

import { ReadingText } from "../Reading";
import { WordPanel } from "../WordPanel";
import { MEASURE_NOTES } from "./measureNotes";
import type { MeasureWord } from "./tables";

export default function MeasureCard({ headword, language, words, onClose }: {
  headword: string; language: string; words: readonly MeasureWord[]; onClose(): void;
}) {
  return <WordPanel label={`Counting ${headword}`} opener=".measure" className=" char-panel" onClose={onClose}
    heading={<div className="measure-heading">Counting <span lang={language}>{headword}</span></div>}>
    <ul className="measure-rows">{words.map((word) => <li key={word.key}>
      <span className="measure-big" lang={language}>{word.character}</span>
      <div>
        <p className="measure-line">
          <ReadingText reading={word.reading} language={language} />
          {/* "One" of it: where the measure word goes, which is what there is to learn. */}
          <span className="measure-phrase" lang={language}>一{word.character}{headword}</span>
        </p>
        <p className="char-meaning" lang="en">{MEASURE_NOTES[word.key]}</p>
      </div>
    </li>)}</ul>
  </WordPanel>;
}
