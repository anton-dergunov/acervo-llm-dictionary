"""Compile a language of the English Wiktionary from kaikki.org's raw file and from its old per-language file, and
say what differs between the two dictionaries, field by field.

    nice -n 15 .venv/bin/python experiments/wiktextract-raw/compare.py split WORK
    nice -n 15 .venv/bin/python experiments/wiktextract-raw/compare.py compare WORK es de fr

`split` reads the raw file once and writes each language's lines to WORK, so that a changed converter is a short
re-run. `compare` compiles both into WORK and writes `results/<language>.json`.
"""

from __future__ import annotations

import gzip
import json
import random
import re
import subprocess
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from acervo.dictionaries.catalogue import CatalogueEntry, load_catalogue  # noqa: E402
from acervo.dictionaries.container import BuildReport, build_artifact, parse_index, read_varint  # noqa: E402
from acervo.dictionaries.converters import source_entries  # noqa: E402

SOURCES = ROOT / "data" / "dictionaries" / "src"
RAW = "kaikki-enwiktionary.jsonl.gz"
#: The old files, of the same extraction (30 October 2026) as the raw one.
OLD = SOURCES / "postprocessed-2026-10"
RESULTS = Path(__file__).parent / "results"
EXAMPLES = 8


def rows() -> dict[str, CatalogueEntry]:
    return {row.sourceLang: row for row in load_catalogue() if row.option("filename") == RAW}


def old_file(row: CatalogueEntry) -> Path:
    name = re.search(r"Wiktionary (\w+) \(", row.name)[1]
    return OLD / f"kaikki.org-dictionary-{name}.jsonl.gz"


def split(work: Path) -> None:
    """One pass over the raw file. Unpacking and packing are processes of their own, since this one is busy enough."""
    work.mkdir(parents=True, exist_ok=True)
    packers = {}
    for code in rows():
        with open(work / f"raw-{code}.jsonl.gz", "wb") as target:
            packers[code.encode()] = subprocess.Popen(["gzip", "-1"], stdin=subprocess.PIPE, stdout=target)
    named = re.compile(rb'"lang_code": "([^"]+)"')
    counts: Counter[bytes] = Counter()
    with subprocess.Popen(["gunzip", "-c", str(SOURCES / RAW)], stdout=subprocess.PIPE, bufsize=1 << 20) as unpacked:
        for line in unpacked.stdout:
            codes = set(named.findall(line))
            if codes.isdisjoint(packers):
                continue
            # Another word's language can be named inside a record, so more than one needs the record parsed.
            code = codes.pop() if len(codes) == 1 else (json.loads(line).get("lang_code") or "").encode()
            if code in packers:
                packers[code].stdin.write(line)
                counts[code] += 1
    for packer in packers.values():
        packer.stdin.close()
    if unpacked.returncode or any(packer.wait() for packer in packers.values()):
        raise SystemExit("the split did not finish")
    print({code.decode(): count for code, count in counts.items()})


def compiled(source: Path, row: CatalogueEntry, where: Path) -> dict:
    report = BuildReport()
    build_artifact(source_entries(source, row, report), destination=where, dictionary_id=row.id, tier=row.tier,
                   metadata={"id": row.id}, report=report)
    return {"entries": report.entry_count, "bytes": report.blob_bytes + report.index_bytes, "skipped": report.skipped,
            "formsFor": report.forms_for, "forms": report.forms, "unmapped": sorted(report.unmapped_pos)}


def walk(where: Path, name: str) -> Iterator[tuple[bytes, list[dict]]]:
    """Every headword with its articles, in key order, one frame in memory at a time."""
    layout = parse_index((where / f"{name}.idx").read_bytes())
    cursor = entry = 0
    with open(where / f"{name}.dict", "rb") as blob:
        for length in layout.frame_lengths:
            frame, at = zlib.decompress(blob.read(length), -15), 0
            for _ in range(min(layout.frame_size, layout.entry_count - entry)):
                size, cursor = read_varint(layout.payloads, cursor)
                articles = json.loads(frame[at:at + size])
                yield articles[0]["headword"].encode(), articles
                at, entry = at + size, entry + 1


def words(listed: list[str]) -> list[str]:
    return [re.sub(r" \([^()]*\)$", "", item) for item in listed]


def facts(article: dict) -> dict:
    """What a reader sees of an article, in parts that can differ on their own."""
    senses = article.get("senses") or []
    seen = {key: article.get(key) for key in ("ipa", "reading", "register")}
    seen |= {key: article.get(key) or [] for key in ("ipas", "genders", "etymology", "forms")}
    seen["definitions"] = [sense["definition"] for sense in senses]
    seen["domains"] = [sense.get("domain") for sense in senses] if any(sense.get("domain") for sense in senses) else []
    seen["examples"] = [example["text"] for sense in senses for example in sense.get("examples") or []]
    for key in ("synonyms", "antonyms"):
        placed = [word for sense in senses for word in words(sense.get(key) or [])]
        seen[f"{key} anywhere"] = sorted(set(placed + words(article.get(key) or [])))
        seen[f"{key} by meaning"] = [words(sense.get(key) or []) for sense in senses] if placed else []
    return seen


def without_relatives(article: dict) -> dict:
    """All of an article but its synonyms and antonyms, to compare strictly."""
    left = {key: value for key, value in article.items() if key not in ("synonyms", "antonyms")}
    left["senses"] = [{key: value for key, value in sense.items() if key not in ("synonyms", "antonyms")}
                      for sense in article["senses"]]
    return left


def relatives(*articles: dict) -> list:
    return [[article.get("synonyms"), *(sense.get("synonyms") for sense in article["senses"])] for article in articles]


class Sample:
    """A few examples of each kind, drawn evenly over the whole dictionary."""

    def __init__(self) -> None:
        self.seen: Counter[str] = Counter()
        self.kept: dict[str, list] = defaultdict(list)
        self.draw = random.Random(7)

    def add(self, kind: str, item) -> None:
        self.seen[kind] += 1
        if len(self.kept[kind]) < EXAMPLES:
            self.kept[kind].append(item)
        elif (at := self.draw.randrange(self.seen[kind])) < EXAMPLES:
            self.kept[kind][at] = item


def short(value) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 300 else text[:300] + "…"


def compare(work: Path, code: str) -> dict:
    row = rows()[code]
    before, after = work / "old", work / "raw"
    result = {"old": compiled(old_file(row), row, before), "raw": compiled(work / f"raw-{code}.jsonl.gz", row, after)}
    sample, same, articles = Sample(), 0, 0
    left, right = walk(before, row.id), walk(after, row.id)
    a, b = next(left, None), next(right, None)
    while a or b:
        if b is None or (a and a[0] < b[0]):
            sample.add("headword lost", [a[0].decode(), short(facts(a[1][0])["definitions"])])
            a = next(left, None)
            continue
        if a is None or b[0] < a[0]:
            sample.add("headword gained", [b[0].decode(), short(facts(b[1][0])["definitions"])])
            b = next(right, None)
            continue
        word = a[0].decode()
        was = {article.get("posLabel") or article.get("pos"): article for article in a[1]}
        now = {article.get("posLabel") or article.get("pos"): article for article in b[1]}
        for pos in was.keys() - now.keys():
            sample.add("part of speech lost", [word, pos, short(facts(was[pos])["definitions"])])
        for pos in now.keys() - was.keys():
            sample.add("part of speech gained", [word, pos, short(facts(now[pos])["definitions"])])
        if was.keys() == now.keys() and list(was) != list(now):
            sample.add("parts of speech in another order", [word, list(was), list(now)])
        for pos in [pos for pos in was if pos in now]:
            articles += 1
            if was[pos] == now[pos]:
                same += 1
                continue
            if without_relatives(was[pos]) != without_relatives(now[pos]):
                sample.add("something other than synonyms and antonyms", [word, pos])
            old, new = facts(was[pos]), facts(now[pos])
            if old == new:
                sample.add("only the labels or the order of synonyms", [word, pos, *map(short, relatives(was[pos], now[pos]))])
            for key in old:
                if old[key] == new[key]:
                    continue
                kind = "gained" if not old[key] else "lost" if not new[key] else "changed"
                if kind == "changed" and isinstance(old[key], list) and key != "forms":
                    one, two = Counter(map(str, old[key])), Counter(map(str, new[key]))
                    kind = "in another order" if one == two else "lost some" if not two - one else "gained some" if not one - two else kind
                sample.add(f"{key}: {kind}", [word, pos, short(old[key]), short(new[key])])
        a, b = next(left, None), next(right, None)
    result |= {"articles in both": articles, "identical": same, "counts": dict(sorted(sample.seen.items())),
               "examples": dict(sorted(sample.kept.items()))}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{code}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return result


def main() -> None:
    command, work, *codes = sys.argv[1:]
    if command == "split":
        return split(Path(work))
    for code in codes:
        result = compare(Path(work), code)
        print(f"{code}: {result['old']['entries']:,} -> {result['raw']['entries']:,} headwords, "
              f"{result['identical'] / max(1, result['articles in both']):.2%} of articles identical")
        print("   ", ", ".join(f"{kind} {count:,}" for kind, count in result["counts"].items()), flush=True)


if __name__ == "__main__":
    main()
