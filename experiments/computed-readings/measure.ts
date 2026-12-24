/**
 * How often the readings the interface works out are the ones Wiktionary gives.
 *
 *     web/node_modules/.bin/tsx experiments/computed-readings/measure.ts
 *
 * Runs the shipped rules (`web/src/computedReading.ts`) over the starter words in `wiktionary.json`
 * and writes `results.json` (a row per word) and `report.md` (the counts and every difference). With
 * `korean.json` beside it, the Korean rule is also run over every word Wiktionary has, into `korean.md`.
 */

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { computedReading } from "../../web/src/computedReading";
import { koreanReading } from "../../web/src/koreanReading";

interface Row { headword: string; lemma?: string; pos?: string; ipa?: string; wiktionary: string[] }

const at = (name: string) => new URL(name, import.meta.url);
const words = JSON.parse(readFileSync(at("wiktionary.json"), "utf8")) as Record<string, Row[]>;

/** Written apart, said together: Wiktionary joins some phrases with a hyphen or a tie. */
const even = (text: string) => text.normalize("NFC").replace(/[-‿]/g, " ");

function judge(language: string, row: Row, reading: string | null): string {
  if (!row.wiktionary.length) return reading ? "not in Wiktionary" : "none, not in Wiktionary";
  const said = row.wiktionary.map(even);
  // Korean draws nothing for a word said as it is spelled, so there "nothing" is an answer too.
  if (!reading) return language === "ko" && said.includes(even(row.headword)) ? "same" : "none";
  return said.includes(even(reading)) ? "same" : "differs";
}

const KINDS = ["same", "differs", "none", "not in Wiktionary", "none, not in Wiktionary"];
const results: Record<string, unknown[]> = {};
const report = ["# Every starter word, against Wiktionary", "",
  `| Language | words | ${KINDS.join(" | ")} |`, `| --- | ${"---: | ".repeat(KINDS.length + 1).trim()}`];
const details: string[] = [];
for (const [language, rows] of Object.entries(words)) {
  const judged = rows.map((row) => {
    const reading = computedReading({ ...row, language });
    return { ...row, reading, judged: judge(language, row, reading) };
  });
  results[language] = judged.map(({ headword, reading, judged: kind }) => ({ headword, reading, judged: kind }));
  const of = (kind: string) => judged.filter((row) => row.judged === kind);
  report.push(`| ${language} | ${rows.length} | ${KINDS.map((kind) => of(kind).length).join(" | ")} |`);
  for (const kind of ["differs", "none", "none, not in Wiktionary", "not in Wiktionary"]) {
    details.push("", `## ${language}: ${kind}`, "", "| word | transcription | worked out | Wiktionary |", "| --- | --- | --- | --- |",
      ...of(kind).map((row) => `| ${row.headword} | ${row.ipa ?? ""} | ${row.reading ?? ""} | ${row.wiktionary.join(", ")} |`));
  }
}
const lines = Object.entries(results).map(([language, rows]) =>
  `"${language}": [\n${rows.map((row) => JSON.stringify(row)).join(",\n")}\n]`);
writeFileSync(at("results.json"), `{\n${lines.join(",\n")}\n}\n`);
writeFileSync(at("report.md"), `${[...report, ...details].join("\n")}\n`);
console.log(report.slice(2).join("\n"));

if (existsSync(at("korean.json"))) {
  const every = JSON.parse(readFileSync(at("korean.json"), "utf8")) as [string, string, string[]][];
  const counts = { "shown, as Wiktionary has it": 0, "shown, and Wiktionary differs": 0, "nothing shown, said as spelled": 0, "nothing shown, said otherwise": 0 };
  const wrong: string[] = [];
  for (const [word, pos, said] of every) {
    const reading = koreanReading(word, pos === "verb" || pos === "adj");
    if (reading === null) counts[said.includes(word) ? "nothing shown, said as spelled" : "nothing shown, said otherwise"] += 1;
    else if (said.includes(reading)) counts["shown, as Wiktionary has it"] += 1;
    else {
      counts["shown, and Wiktionary differs"] += 1;
      wrong.push(`| ${word} | ${reading} | ${said.join(", ")} |`);
    }
  }
  const lines = ["# The Korean rule over every word Wiktionary has", "", "| | words |", "| --- | ---: |",
    ...Object.entries(counts).map(([kind, count]) => `| ${kind} | ${count} |`), "",
    "## Every difference", "", "| word | worked out | Wiktionary |", "| --- | --- | --- |", ...wrong];
  writeFileSync(at("korean.md"), `${lines.join("\n")}\n`);
  console.log(every.length, counts);
}
