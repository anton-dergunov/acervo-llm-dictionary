"""Build the experiment's inputs, the reviewed baseline outputs and their corrections.

    .venv/bin/python experiments/writer-faults/dataset.py

Reads the showcase server's database (read-only), `scripts/starter/showcase.yaml`,
`scripts/starter/revisions.yaml`, `fresh.yaml` and the starters' word lists. Writes:

- `inputs.jsonl`: one line per writing to ask for. Each has a split: dev, heldout-a (the showcase
  selections in the other languages) or heldout-b (`fresh.yaml` in every language). It carries what
  the production code reads to build the prompt: the vocabulary's reader facts, the words with their
  gloss and first sense's definition, and the story kind or the loop format.
- `baseline.jsonl`: the texts the review corrected, as the writer produced them: 95, since Russian
  was corrected in the database (several times over some lines) before this experiment began.
- `corrections.jsonl`: each correction, tied to its input and marked `writer` (a line the writer
  wrote) or `translate` (a story translation, which a later call writes and this experiment leaves
  alone).
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DB, EXP, ROOT, render, write_jsonl  # noqa: E402

from acervo.pronunciation.speak import language_name  # noqa: E402
from acervo.stories.types import story_types  # noqa: E402

DEV = ("ru", "es-MX", "en-US", "ko-KR", "zh-CN", "ar")
SHOWCASE = ROOT / "scripts" / "starter" / "showcase.yaml"
REVISIONS = ROOT / "scripts" / "starter" / "revisions.yaml"
STARTERS = ROOT / "data" / "starter"
# Corrected in the database before this experiment, in chained steps that cannot be reversed
# reliably: still an input, but not part of the reviewed baseline.
CORRECTED = ("ru",)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


class Store:
    def __init__(self) -> None:
        self.db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        self.db.row_factory = sqlite3.Row

    def rows(self, sql: str, *args: Any) -> list[sqlite3.Row]:
        return self.db.execute(sql, args).fetchall()

    def vocabularies(self) -> dict[str, sqlite3.Row]:
        """Starter id (es-MX, ru) → the vocabulary row."""
        out = {}
        for row in self.rows("select * from vocabularies where deleted = 0"):
            starter = row["language"] + (f"-{row['region']}" if row["region"] else "")
            out[starter] = row
        return out

    def word(self, lexeme_id: str, fallback_headword: str = "") -> dict[str, Any]:
        """What `services/stories.write_story` reads of a word: gloss, and the first sense's definition."""
        lexeme = self.rows("select * from lexemes where id = ?", lexeme_id)[0]
        sense = self.rows("select definition from senses where lexeme = ? and deleted = 0 "
                          "order by sense_order, id limit 1", lexeme_id)
        return {"id": lexeme_id, "headword": lexeme["headword"] or fallback_headword,
                "lemma": lexeme["lemma"] or "", "pos": lexeme["pos"] or "",
                "gloss": lexeme["short_gloss"] or lexeme["primary_gloss"] or "",
                "primaryGloss": lexeme["primary_gloss"] or "",
                "definition": (sense[0]["definition"] if sense else "") or ""}

    def definition_for(self, lexeme_id: str, gloss: str) -> str:
        """The definition of the sense a loop item speaks: the one whose glosses hold the item's
        gloss, else the first. A loop item names a word, not a sense, and its translation is the
        word's primary gloss; this keeps the writer's sense the one the listener hears."""
        senses = self.rows("select definition, glosses from senses where lexeme = ? and deleted = 0 "
                           "order by sense_order, id", lexeme_id)
        for sense in senses:
            terms = [t.casefold() for g in json.loads(sense["glosses"] or "[]") for t in g.get("terms", [])]
            if gloss.casefold() in terms:
                return sense["definition"] or ""
        return (senses[0]["definition"] if senses else "") or ""

    def lexeme_for(self, vocabulary: str, headword: str, pos: str) -> str:
        found = self.rows("select id from lexemes where vocabulary = ? and headword = ? and pos = ? "
                          "and deleted = 0", vocabulary, headword, pos)
        if len(found) != 1:
            raise SystemExit(f"{vocabulary}: {headword} ({pos}) matches {len(found)} words")
        return found[0]["id"]


def reader(vocabulary: sqlite3.Row) -> dict[str, Any]:
    return {"language": vocabulary["language"], "level": vocabulary["level"], "region": vocabulary["region"],
            "learnerNote": vocabulary["learner_note"] or ""}


def gloss_language(vocabulary: sqlite3.Row) -> dict[str, str]:
    code = (json.loads(vocabulary["gloss_langs"] or "[]") or ["en"])[0]
    return {"code": code, "name": language_name(code)}


def story_entry(store: Store, starter: str, vocabulary: sqlite3.Row, idea: str, kind: str, parts: int,
                guidance: str, lexeme_ids: list[str], split: str) -> dict[str, Any]:
    kind_row = story_types().get(kind)
    code = vocabulary["language"]
    return {"id": f"{starter}/{slug(idea)}", "split": split, "starter": starter, "idea": idea,
            "writer": "story", "language": {"code": code, "name": language_name(code)},
            "vocabulary": reader(vocabulary),
            "story": {"kind": kind, "label": kind_row.label, "brief": kind_row.brief, "parts": parts,
                      "guidance": guidance or "", "words": [store.word(one) for one in lexeme_ids]}}


def loop_entry(store: Store, starter: str, vocabulary: sqlite3.Row, idea: str, fmt: str,
               switches: dict[str, Any], items: list[dict[str, Any]], split: str) -> dict[str, Any]:
    code = vocabulary["language"]
    return {"id": f"{starter}/{slug(idea)}", "split": split, "starter": starter, "idea": idea,
            "writer": "loop", "language": {"code": code, "name": language_name(code)},
            "vocabulary": reader(vocabulary),
            "loop": {"format": fmt, "switches": switches, "items": items,
                     "source_language": {"code": code, "name": language_name(code)},
                     "target_language": gloss_language(vocabulary)}}


def showcase(store: Store, vocabularies: dict[str, sqlite3.Row], revisions: dict[str, Any]):
    plan = yaml.safe_load(SHOWCASE.read_text(encoding="utf-8"))
    inputs, baseline, corrections = [], [], []
    for starter, chosen in plan["vocabularies"].items():
        vocabulary = vocabularies[starter]
        split = "dev" if starter in DEV else "heldout-a"
        fixes_by_idea = revisions.get(starter) or {}
        # The collected story with these words: a remade one may have left a second live story behind,
        # and two stories may share a kind.
        collected = json.loads((STARTERS / "showcase" / starter / "showcase.json").read_text(encoding="utf-8"))
        titles = {one["story"]["title"] for one in collected["stories"]}
        live = [row for row in store.rows("select * from stories where vocabulary = ? and deleted = 0",
                                          vocabulary["id"]) if row["title"] in titles or starter in CORRECTED]
        for one in chosen["stories"]:
            wanted = {w["lemma"] if isinstance(w, dict) else w for w in one["words"]}
            row = next(r for r in live if wanted == {
                (x["lemma"] or x["headword"]) for x in store.rows(
                    "select l.lemma, l.headword from story_words w join lexemes l on l.id = w.lexeme "
                    "where w.story = ? and w.deleted = 0", r["id"])})
            ids = [w["lexeme"] for w in store.rows("select lexeme from story_words where story = ? and deleted = 0 "
                                                   "order by word_order", row["id"])]
            entry = story_entry(store, starter, vocabulary, one["idea"], one["kind"], row["parts"],
                                row["guidance"] or "", ids, split)
            parts = store.rows("select heading, text, heading_translation, translation from story_parts "
                               "where story = ? and deleted = 0 order by part_order", row["id"])
            output = {"title": row["title"], "parts": [{"heading": p["heading"], "text": p["text"]} for p in parts]}
            fixes = fixes_by_idea.get(one["idea"]) or []
            translated = "\n".join([row["title_translation"] or ""] + [
                f"{p['heading_translation'] or ''}\n{p['translation'] or ''}" for p in parts])
            inputs.append(entry)
            if starter in CORRECTED:
                continue
            baseline.append({"id": entry["id"], "output": output, "text": render(entry, output)})
            corrections += correction_rows(entry, fixes, render(entry, output), translated)
        loops = {row["format"]: row for row in store.rows(
            "select * from loops where vocabulary = ? and deleted = 0", vocabulary["id"])}
        for one in chosen["loops"]:
            if one["format"] == "classic":
                continue   # no writer
            row = loops[one["format"]]
            items = [{"definition": store.definition_for(i["lexeme"], i["target_text"]),
                      "source": i["source_text"], "target": i["target_text"], "emotion": i["emotion"] or ""}
                     for i in store.rows("select * from loop_items where loop = ? and deleted = 0 "
                                         "order by item_order", row["id"])]
            entry = loop_entry(store, starter, vocabulary, one["idea"], row["format"],
                               json.loads(row["switches"] or "{}"), items, split)
            script = json.loads(store.rows("select script from loop_scripts where loop = ?", row["id"])[0]["script"])
            fixes = fixes_by_idea.get(one["idea"]) or []
            inputs.append(entry)
            if starter in CORRECTED:
                continue
            baseline.append({"id": entry["id"], "output": script, "text": render(entry, script)})
            corrections += correction_rows(entry, fixes, json.dumps(script, ensure_ascii=False), "")
    return inputs, baseline, corrections


def correction_rows(entry: dict[str, Any], fixes: list[dict[str, Any]], written: str,
                    translated: str) -> list[dict[str, Any]]:
    rows = []
    for fix in fixes:
        source = fix.get("from")
        if not source:
            continue   # a forms-only entry: not a fault in the text
        if source in written or json.dumps(source, ensure_ascii=False)[1:-1] in written:
            where = "writer"
        elif source in translated:
            where = "translate"
        else:
            raise SystemExit(f"{entry['id']}: correction not found in the text: {source[:80]}")
        rows.append({"id": entry["id"], "writer": entry["writer"], "where": where, "from": source,
                     "to": fix.get("to", ""), "why": fix.get("why", "")})
    return rows


def fresh(store: Store, vocabularies: dict[str, sqlite3.Row]) -> list[dict[str, Any]]:
    plan = yaml.safe_load((EXP / "fresh.yaml").read_text(encoding="utf-8"))
    inputs = []
    for starter, vocabulary in sorted(vocabularies.items()):
        words = json.loads((STARTERS / starter / "words.json").read_text(encoding="utf-8"))["words"]
        by_concept = {w["concepts"][0]: w for w in words if len(w["concepts"]) == 1}

        def lexeme(concept: str) -> str:
            w = by_concept[concept]
            return store.lexeme_for(vocabulary["id"], w["headword"], w["pos"])

        for one in plan["stories"]:
            inputs.append(story_entry(store, starter, vocabulary, one["idea"], one["kind"], 4, "",
                                      [lexeme(c) for c in one["concepts"]], "heldout-b"))
        for one in plan["loops"]:
            items = []
            for concept in one["concepts"]:
                word = store.word(lexeme(concept))
                items.append({"source": word["headword"], "target": word["primaryGloss"], "emotion": "",
                              "definition": store.definition_for(word["id"], word["primaryGloss"])})
            inputs.append(loop_entry(store, starter, vocabulary, one["idea"], one["format"], {}, items, "heldout-b"))
    return inputs


def main() -> None:
    store = Store()
    vocabularies = store.vocabularies()
    revisions = yaml.safe_load(REVISIONS.read_text(encoding="utf-8"))
    inputs, baseline, corrections = showcase(store, vocabularies, revisions)
    inputs += fresh(store, vocabularies)
    ids = [one["id"] for one in inputs]
    assert len(ids) == len(set(ids)), "duplicate input ids"
    write_jsonl(EXP / "inputs.jsonl", inputs)
    write_jsonl(EXP / "baseline.jsonl", baseline)
    write_jsonl(EXP / "corrections.jsonl", corrections)
    count: dict[str, int] = {}
    for one in inputs:
        count[f"{one['split']}/{one['writer']}"] = count.get(f"{one['split']}/{one['writer']}", 0) + 1
    print(f"{len(inputs)} inputs {count}; {len(baseline)} baseline outputs; {len(corrections)} corrections "
          f"({sum(c['where'] == 'writer' for c in corrections)} on writer lines)")


if __name__ == "__main__":
    main()
