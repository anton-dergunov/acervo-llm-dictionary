/**
 * What each tap selects, through the application's own `photoText.ts`.
 *
 *   node experiments/photo-capture-cjk/hit.mjs IN.json OUT.json
 *
 * IN is `{ photo: { reading, taps: [{ id, point }] } }`, written by `score.py`; OUT is `{ tap id: { word, sentence, selection } }`.
 */
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

const web = resolve(fileURLToPath(new URL(".", import.meta.url)), "../../web");
const { buildSync } = createRequire(resolve(web, "package.json"))("esbuild");
const [from, to] = process.argv.slice(2);
const bundle = buildSync({
  entryPoints: [resolve(web, "src/photoText.ts")], bundle: true, write: false, format: "esm"
}).outputFiles[0].text;
const { hitTest, sentenceOf, selectionIn } = await import(`data:text/javascript;base64,${Buffer.from(bundle).toString("base64")}`);

const found = {};
for (const { reading, taps } of Object.values(JSON.parse(readFileSync(from, "utf8")))) {
  for (const { id, point } of taps) {
    const word = hitTest(reading, point);
    const sentence = word ? sentenceOf(reading, [word]) : null;
    found[id] = { word, sentence: sentence?.id ?? null, selection: sentence ? selectionIn(reading, sentence, [word]) : null };
  }
}
writeFileSync(to, JSON.stringify(found));
