/**
 * What "Add to my words" sends as the reference for each word of a list, built by the app's own code.
 *
 *   web/node_modules/.bin/tsx experiments/article-benchmark/references.ts experiments/article-benchmark/lists/dictionary-reference.json
 *
 * Writes `out/references.json` (id → text, ignored: it is the dictionaries' own text, and this makes it
 * again). Every compiled dictionary of the word's language answers, as for a device that has switched none
 * off; the online sources are left out, since they answer only after ⏎. The server cuts the text at 8,000
 * characters itself.
 */
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..", "..");
const { JSDOM } = createRequire(join(root, "web", "package.json"))("jsdom");
const { window } = new JSDOM("");
for (const name of ["DOMParser", "Node", "NodeFilter", "Element", "HTMLElement", "document"]) {
  (globalThis as Record<string, unknown>)[name] = window[name];
}

const main = async () => {
  const { Dictionary, blobSource } = await import("../../web/src/dictionary");
  const { externalEntryOf, referenceTextOf } = await import("../../web/src/externalEntries");
  const catalogue = JSON.parse(readFileSync(join(root, "dictionaries", "catalogue.json"), "utf8")).dictionaries;
  const compiled = join(root, "data", "dictionaries", "out");
  const primary = (tag: string) => tag.split("-")[0].toLowerCase();
  const opened = new Map<string, Promise<InstanceType<typeof Dictionary>>>();
  const open = (id: string) => {
    if (!opened.has(id)) {
      const source = (extension: string) => blobSource(new Blob([readFileSync(join(compiled, `${id}.${extension}`))]));
      opened.set(id, Dictionary.open(id, source("dict"), source("idx")));
    }
    return opened.get(id)!;
  };

  const texts: Record<string, string> = {};
  for (const word of JSON.parse(readFileSync(process.argv[2], "utf8"))) {
    const results = [];
    for (const row of catalogue) {
      if (row.kind !== "offline" || primary(row.sourceLang) !== primary(word.vocabulary)) continue;
      if (!existsSync(join(compiled, `${row.id}.dict`))) continue;
      // The page is opened from a dictionary's own headword, which is the lemma: `cuchillo`, not `el cuchillo`.
      const entry = await (await open(row.id)).lookup(word.lemma);
      if (entry) {
        results.push({ dictionaryId: row.id, name: row.name, sourceLang: row.sourceLang, origin: "server" as const,
                       attribution: row.attribution, licence: row.licence, entry });
      }
    }
    if (!results.length) { console.log(`${word.id}: no dictionary holds it`); continue; }
    texts[word.id] = referenceTextOf(externalEntryOf(word.lemma, results));
    console.log(`${word.id}: ${results.length} dictionaries, ${texts[word.id].length} characters`);
  }
  writeFileSync(join(here, "out", "references.json"), JSON.stringify(texts, null, 1) + "\n");
};
void main();
