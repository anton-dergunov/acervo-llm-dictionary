/**
 * The starter vocabularies a person can download from Settings ▸ Vocabularies and import from
 * Settings ▸ Data ▸ Import (`docs/features/starter-vocabularies.md`, "Reaching them from the app").
 *
 * The list is `vocabularies/catalogue.json`, compiled into the build, so showing it makes no network
 * call. Each starter is a link to its zip on the GitHub release: the browser downloads it and the
 * person chooses it with the import panel's picker. The app never fetches a zip itself, because
 * github.com's redirect to a release asset carries no CORS header. Pure, so the laptop's bundler
 * builds the same links for the README.
 */

import type { Vocabulary } from "./domain";

export interface Starter {
  id: string;
  language: string;
  region: string | null;
  displayName: string;
  flag: string;
  definitionLang: string;
  words: number;
  file: string;
  bytes: number;
}

export interface StarterCatalogue {
  repository: string;
  tag: string;
  starters: Starter[];
}

/** Where a release keeps one of its assets on GitHub. */
export function starterUrl(repository: string, tag: string, file: string): string {
  return `${repository}/releases/download/${tag}/${file}`;
}

/**
 * The starters of the languages the person keeps first, in their vocabularies' order, and within a
 * language the one of the vocabulary's variety first; then the rest, in the catalogue's order.
 */
export function startersFor(
  starters: readonly Starter[],
  kept: readonly Pick<Vocabulary, "language" | "region">[]
): { yours: Starter[]; others: Starter[] } {
  const yours: Starter[] = [];
  for (const vocabulary of kept) {
    const ofLanguage = starters.filter((starter) => starter.language === vocabulary.language && !yours.includes(starter));
    const variety = ofLanguage.filter((starter) => starter.region !== null && starter.region === vocabulary.region);
    yours.push(...variety, ...ofLanguage.filter((starter) => !variety.includes(starter)));
  }
  return { yours, others: starters.filter((starter) => !yours.includes(starter)) };
}
