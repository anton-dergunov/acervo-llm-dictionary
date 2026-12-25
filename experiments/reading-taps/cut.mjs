/**
 * Number 1: what a tap selects, in Chromium and WebKit, through the application's own `tapWord.ts`.
 *
 *   node experiments/reading-taps/cut.mjs OUT.json [path/to/tapWord.ts]
 *
 * Every character of every labelled word is tapped at a quarter and at three quarters of its width. The second
 * argument measures another copy of the file, which must sit beside `selectionSpeech.ts`.
 */
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

const here = fileURLToPath(new URL(".", import.meta.url));
const web = resolve(here, "../../web");
const need = createRequire(resolve(web, "package.json"));
const playwright = need("playwright");
const [out, source = resolve(web, "src/tapWord.ts")] = process.argv.slice(2);

const bundle = need("esbuild").buildSync({
  entryPoints: [resolve(source)], bundle: true, write: false, format: "iife", globalName: "taps"
}).outputFiles[0].text;
const read = (name) => JSON.parse(readFileSync(resolve(here, name), "utf8"));
const sentences = read("sentences.json");
const words = read("words.json");

async function measure(name) {
  const browser = await playwright[name].launch();
  try {
    const page = await browser.newPage({ viewport: { width: 834, height: 1112 } });
    await page.setContent("<body style='margin:40px;font-size:20px;line-height:1.6'><div id='root'></div>");
    await page.addScriptTag({ content: bundle });
    return { version: browser.version(), taps: await page.evaluate(({ sentences, words }) => {
      const root = document.getElementById("root");
      const answers = [];
      for (const sentence of sentences) {
        const block = document.createElement("p");
        block.lang = sentence.language;
        block.textContent = sentence.text;
        root.replaceChildren(block);
        for (const word of words.filter((one) => one.sentence === sentence.id)) {
          for (let at = word.start; at < word.end; at += 1) {
            const letter = document.createRange();
            letter.setStart(block.firstChild, at);
            letter.setEnd(block.firstChild, at + 1);
            const box = letter.getBoundingClientRect();
            for (const side of [0.25, 0.75]) {
              const point = { clientX: box.left + box.width * side, clientY: box.top + box.height / 2 };
              const found = taps.wordAtPoint(point, root, sentence.language);
              answers.push({ word: word.id, at, side, cut: found && [found.sentence.selection.start, found.sentence.selection.end],
                             whole: found ? found.sentence.text === sentence.text : null });
            }
          }
        }
      }
      return answers;
    }, { sentences, words }) };
  } finally {
    await browser.close();
  }
}

const [chromium, webkit] = await Promise.all([measure("chromium"), measure("webkit")]);
writeFileSync(out, `${JSON.stringify({ chromium, webkit })}\n`);
console.log(out, chromium.taps.length, "taps in Chromium", chromium.version, "and WebKit", webkit.version);
