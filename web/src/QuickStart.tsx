/**
 * What a new Acervo opens on (`docs/features/quick-start.md`): what it is, and three steps made of links.
 *
 * With no vocabulary it is the whole page. Once there is one it stays above the list, so that the other two
 * steps are not lost with the first, until the person closes it. The design is the prototype's `?start=empty`
 * and `?start=words`.
 */

import type { ReactNode } from "react";
import catalogue from "../../vocabularies/catalogue.json";
import type { CaptureHealth } from "./api";
import { useFeatures } from "./features";
import { CheckIcon, CloseIcon } from "./icons";
import { SETTINGS, useServerSetting } from "./settings/cache";
import type { Page } from "./settings/Settings";

const onGitHub = (path: string) => `${catalogue.repository}/blob/main/${path}`;

function Step({ number, done, title, children }: { number: number; done: boolean; title: string; children: ReactNode }) {
  return <li className={done ? "done" : undefined}>
    {done ? <span className="qs-mark" role="img" aria-label="Done"><CheckIcon /></span>
      : <span className="qs-mark">{number}</span>}
    <div><h2>{title}</h2>{children}</div>
  </li>;
}

/** Its own component, so that a server with no place for dictionaries is never asked for its list. */
function DictionaryStep({ children }: { children: ReactNode }) {
  const { value: onServer } = useServerSetting(SETTINGS.dictionaries);
  return <Step number={2} done={Boolean(onServer?.length)} title="Add a dictionary">{children}</Step>;
}

export default function QuickStart({ hasVocabulary, captureHealth, onSettings, onClose }: {
  hasVocabulary: boolean;
  /** Unknown is not done: a tick is only ever for what the server has said. */
  captureHealth?: CaptureHealth;
  onSettings(page: Page): void;
  /** Absent while there is no vocabulary, when there is nothing behind it to close it onto. */
  onClose?(): void;
}) {
  const { dictionaries } = useFeatures();
  const to = (page: Page, text: string) =>
    <button type="button" className="link-btn" onClick={() => onSettings(page)}>{text}</button>;
  const out = (path: string, text: string) =>
    <a href={onGitHub(path)} target="_blank" rel="noopener">{text}</a>;

  return <section className="quick-start" aria-label="Quick start">
    <h1>Welcome to Acervo</h1>
    {onClose && <button type="button" className="icon-btn qs-close" aria-label="Close the quick start" onClick={onClose}><CloseIcon /></button>}
    <p className="qs-lead">Your personal vocabulary, written with the help of language models.</p>
    <ol>
      <Step number={1} done={hasVocabulary} title="Start a vocabulary">
        <p>A vocabulary holds the words you are learning, with their meanings, examples and pictures.</p>
        <p><span className="qs-keep">{to("vocabularies", "Create your own")},</span> or {out("vocabularies/README.md", "download a ready-made one")}, leave
          it zipped, and <span className="qs-keep">{to("data", "import it")}.</span></p>
      </Step>
      {dictionaries && <DictionaryStep>
        <p>A dictionary is a reference: Acervo looks words up in it and checks what a model writes. Its words are not
          added to your vocabulary.</p>
        <p>{to("dictionaries", "Choose dictionaries")}</p>
      </DictionaryStep>}
      <Step number={dictionaries ? 3 : 2} done={captureHealth?.available === true} title="Add a provider">
        <p>A provider is a company whose language models write the entries for words you add. Some are free. Reading a
          ready-made vocabulary needs none.</p>
        <p>{to("providers", "Add a provider")} · {out("docs/providers.md", "How to get a key")}</p>
      </Step>
    </ol>
  </section>;
}
