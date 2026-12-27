import { useEffect, useState } from "react";
import type { FormTable } from "./dictionary";
import { fetchForms, findForms, type FormsAnswer, type InflectedWord, type WordForms as Forms } from "./dictionaries";

/**
 * A word's forms, as a dictionary gives them: a conjugation, the cases of a noun, a list of a few.
 *
 * Which tables a language has and what is in them was settled when the dictionary was compiled
 * (`src/acervo/dictionaries/forms.py`), so nothing here knows what a tense or a case is.
 */
export function FormTables({ tables, language }: { tables: FormTable[]; language: string }) {
  return <div className="forms">{tables.map(({ title, columns = [], rows }, index) =>
    <div key={index} className="forms-scroll">
      <table className={columns.length ? undefined : "forms-list"}>
        <caption>{title}</caption>
        {columns.length > 0 && <thead><tr>
          <td />{columns.map((column) => <th key={column} scope="col">{column}</th>)}
        </tr></thead>}
        <tbody>{rows.map(([label, ...cells]) => <tr key={label}>
          <th scope="row">{label}</th>
          {cells.map((cell, at) => <td key={at} lang={language || undefined} dir="auto">{cell}</td>)}
        </tr>)}</tbody>
      </table>
    </div>)}</div>;
}

const NONE: FormsAnswer = { state: "none" };

/** What there is to show for a word, or nothing while that is not known. `null` asks nothing. */
export function useForms(word: InflectedWord | null): FormsAnswer {
  const key = word ? [word.headword, word.lemma, word.language, word.pos].join("\n") : "";
  const [held, setHeld] = useState<{ key: string; answer: FormsAnswer }>({ key: "", answer: NONE });
  useEffect(() => {
    if (!word) return;
    let live = true;
    void findForms(word).then((answer) => { if (live) setHeld({ key, answer }); });
    return () => { live = false; };
    // `key` is everything of the word that decides the answer.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  // The word before this one had another answer, and must not lend it for a moment.
  return held.key === key ? held.answer : NONE;
}

/** The forms of one of the owner's words. Mounting it is what asks the server, when only it has them. */
export function WordForms({ word, answer }: { word: InflectedWord; answer: FormsAnswer }) {
  const [fetched, setFetched] = useState<Forms | "loading" | "none" | "failed">("loading");
  const ask = answer.state === "ask";
  useEffect(() => {
    if (!ask) return;
    let live = true;
    setFetched("loading");
    fetchForms(word).then((forms) => { if (live) setFetched(forms ?? "none"); },
                          () => { if (live) setFetched("failed"); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ask, word.headword, word.lemma, word.language, word.pos]);

  const forms = answer.state === "found" ? answer.forms : fetched;
  if (forms === "loading") return <p className="ext-status">Looking in your server’s dictionaries…</p>;
  if (forms === "none") return <p className="ext-status">Your dictionaries have no forms of this word.</p>;
  if (forms === "failed") return <p className="ext-status">The forms are in a dictionary on your server, which could not be read just now.</p>;
  return <>
    <FormTables tables={forms.tables} language={word.language} />
    <p className="ext-credit">
      <span>{forms.attribution}</span>
      {!forms.attribution.includes(forms.licence) && <><span className="sep">·</span><span>{forms.licence}</span></>}
    </p>
  </>;
}
