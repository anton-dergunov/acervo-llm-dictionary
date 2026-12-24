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

/** What is only a way of writing it. Wiktionary has ق as `ġ`, joins a Persian compound with hyphens, and in
 *  Hebrew writes `m'` for `me`, `tz` for `ts`, `ḥ` for `kh`, and marks a word's only vowel as stressed. */
function loose(language: string, text: string): string {
  let out = even(text).toLowerCase().replace(/[\s!]/g, "").replace(/š/g, language === "he" ? "sh" : "š");
  if (language === "fa") return out.replace(/ġ/g, "q").replace(/'/g, "");
  out = out.normalize("NFD").replace(/h\u0323/g, "kh").replace(/tz/g, "ts").replace(/q/g, "k").replace(/['ʼʾʿ’]/g, "'")
    .replace(/(?<=[a-z])'(?=[a-z])/g, "").replace(/e(?!\u0301)/g, "").replace(/'/g, "");
  return (out.match(/[aiou]|e\u0301/g)?.length ?? 0) < 2 ? out.replace(/\u0301/g, "") : out;
}

for (const [language, title] of [["fa", "Persian"], ["he", "Hebrew"]]) {
  if (!existsSync(at(`${language}.json`))) continue;
  const every = JSON.parse(readFileSync(at(`${language}.json`), "utf8")) as [string, string, string, string][];
  const counts = { same: 0, "the same, written another way": 0, "differs": 0, "nothing shown": 0 };
  const wrong: string[] = [];
  for (const [headword, , ipa, said] of every) {
    const reading = computedReading({ language, headword, ipa });
    if (reading === null) counts["nothing shown"] += 1;
    else if (reading === said) counts.same += 1;
    else if (loose(language, reading) === loose(language, said)) counts["the same, written another way"] += 1;
    else {
      counts.differs += 1;
      wrong.push(`| ${headword} | ${ipa} | ${reading} | ${said} |`);
    }
  }
  // About sixty are enough to see what kind they are; the whole list is a run away.
  const step = Math.max(1, Math.floor(wrong.length / 60));
  const lines = [`# The ${title} rule over every entry Wiktionary gives both a transcription and a romanisation`, "",
    "| | entries |", "| --- | ---: |", ...Object.entries(counts).map(([kind, count]) => `| ${kind} | ${count} |`), "",
    `## Differences, one in ${step}`, "", "| word | transcription | worked out | Wiktionary |", "| --- | --- | --- | --- |",
    ...wrong.filter((_, index) => index % step === 0)];
  writeFileSync(at(`${language}.md`), `${lines.join("\n")}\n`);
  console.log(title, every.length, counts);
}

// What compose writes as `ipa` for everyday words (`compose_sample.py`), and the reading that gives.
if (existsSync(at("compose_sample.jsonl"))) {
  interface Asked { language: string; arm: string; word: string; pos: string; headword?: string; reading?: string; ipa?: string }
  const asked = readFileSync(at("compose_sample.jsonl"), "utf8").trim().split("\n").map((line) => JSON.parse(line) as Asked);
  const bare = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "");
  const said = new Map<string, Set<string>>();
  for (const language of ["fa", "he"]) {
    for (const [word, , , romanised] of JSON.parse(readFileSync(at(`${language}.json`), "utf8")) as string[][]) {
      const key = `${language} ${bare(word)}`;
      said.set(key, (said.get(key) ?? new Set()).add(loose(language, romanised)));
    }
  }
  const lines = ["# The reading from the `ipa` compose writes", "",
    "| language | dictionary shown | words | a Wiktionary reading of the spelling | another | nothing shown | not in Wiktionary |",
    "| --- | --- | ---: | ---: | ---: | ---: | ---: |"];
  const rows: string[] = [];
  for (const language of ["fa", "he"]) for (const arm of ["dictionary", "none"]) {
    const counts: Record<string, number> = { same: 0, another: 0, nothing: 0, unknown: 0 };
    const of = asked.filter((row) => row.language === language && row.arm === arm);
    for (const row of of) {
      const headword = row.headword ?? row.word;
      const reading = computedReading({ language, headword, ipa: row.ipa });
      const known = said.get(`${language} ${bare(headword)}`);
      const kind = !reading ? "nothing" : !known ? "unknown" : known.has(loose(language, reading)) ? "same" : "another";
      counts[kind] += 1;
      if (kind !== "same") rows.push(`| ${language} | ${arm} | ${headword} | ${row.ipa ?? ""} | ${reading ?? ""} | ${[...known ?? []].join(", ")} |`);
    }
    lines.push(`| ${language} | ${arm} | ${of.length} | ${Object.values(counts).join(" | ")} |`);
  }
  writeFileSync(at("compose_sample.md"), `${[...lines, "", "## Every one that is not a Wiktionary reading", "",
    "| language | dictionary shown | word | ipa written | reading | Wiktionary |", "| --- | --- | --- | --- | --- | --- |", ...rows].join("\n")}\n`);
  console.log(lines.slice(2).join("\n"));
}
