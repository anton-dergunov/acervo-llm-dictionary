/**
 * Settings ▸ Vocabularies ▸ Starter vocabularies: each a link to its zip on the release, which the
 * person then imports from Data ▸ Import. Those of the languages they keep come first, the rest
 * behind More languages, open when they keep none (`docs/features/starter-vocabularies.md`,
 * "Reaching them from the app").
 */

import { useMemo, useState } from "react";
import { languageOf } from "../languages";
import type { ReplicaSnapshot } from "../repository";
import { vocabularies } from "../selectors";
import { starterUrl, startersFor, type Starter, type StarterCatalogue } from "../starters";
import catalogue from "../../../vocabularies/catalogue.json";
import { Action, Download, Group, More } from "./kit";

const STARTERS: StarterCatalogue = catalogue;

export default function StarterList({ snapshot, onImport }: { snapshot: ReplicaSnapshot; onImport(): void }) {
  const { yours, others } = useMemo(() => startersFor(STARTERS.starters, vocabularies(snapshot)), [snapshot]);
  const [open, setOpen] = useState(yours.length === 0);
  const row = (starter: Starter) => <Download
    key={starter.id} label={`${starter.flag} ${starter.displayName}`}
    hint={`Defined in ${languageOf(starter.definitionLang).name} · ${starter.words} words`}
    value={`${Math.round(starter.bytes / 1e6)} MB`}
    href={starterUrl(STARTERS.repository, STARTERS.tag, starter.file)}
  />;
  return <Group title="Starter vocabularies" foot="About 500 everyday words each, with pictures. Download one, then import it.">
    {yours.map(row)}
    {yours.length > 0 && others.length > 0 && <More
      label="More languages" value={String(others.length)} open={open} onToggle={() => setOpen(!open)}
    />}
    {open && others.map(row)}
    <Action onClick={onImport}>Import a downloaded starter…</Action>
  </Group>;
}
