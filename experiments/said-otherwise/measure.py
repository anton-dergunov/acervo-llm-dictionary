"""Both rules over every transcript in hand, per language and threshold: `results/report.md`, `results/firings.jsonl`.

    .venv/bin/python experiments/said-otherwise/measure.py

**`unheard`** runs over loop lines: the 2,032 the server held in November, heard by base in
`take-verification/` (`results/signals-base.jsonl`, 82 of them judged by ear in `results/labels.json`),
and the starters' directed loop takes (`results/starter-loops-base.jsonl`, `transcribe.py`).
**`changed`** runs over the word and example takes a Gemini voice read for the Russian, Arabic, Thai and
Japanese starters (`data/starter/<id>/heard.jsonl`, the first take's transcript).

The faults the owner heard are added by hand, since the takes themselves were recorded again: «F you!»
for the English *angry* of the Turkish starter's "How do you feel?" (a loop line), and «Я – мою
половину.», «Ванкисти нужно указать половину.», «Работа-прайс.» for three Russian takes
(`docs/plans/issues.md`). They count as known faults; whether a cell catches them is in the report.

The report ends with the rules as they ship (`acervo.hearing.rule.unheard`, `changed`) against every label
the owner gave (`results/labels.json`, `keep` counted as wrong: the word was not said).

`firings.jsonl` holds every row either rule fires on at its loosest listed cell, with its scores, so
the labels the owner gives cover every tighter cell (`goldset_task.py` reads it).
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import rules  # noqa: E402

from acervo.hearing import rule as shipped  # noqa: E402

RESULTS = HERE / "results"
VERIFY = ROOT / "experiments" / "take-verification" / "results"
STARTER = ROOT / "data" / "starter"
TAUS = (0.5, 0.6, 0.67, 0.75, 0.8, 0.9, 1.0)
KS = (2, 3, 4, 5)
THETAS = (0.5, 0.6, 0.7, 0.8, 9.0)       # 9.0: "unlike" off, only "longer" counts
MS = (2, 3, 4, 5, 6)
LOOSE_TAU, LOOSE_K, LOOSE_THETA, LOOSE_M = 0.6, 3, 0.6, 3

KNOWN_LOOP = [{"key": "fault/angry", "lang": "en-US", "text": "angry", "heard": "F you!", "source": "known",
               "verdict": "wrong"}]
KNOWN_WORD = [
    {"key": "fault/pol-1", "lang": "ru", "text": "Я мою пол.", "heard": "Я – мою половину."},
    {"key": "fault/pol-2", "lang": "ru", "text": "В анкете нужно указать пол.", "heard": "Ванкисти нужно указать половину."},
    {"key": "fault/rabota", "lang": "ru", "text": "работа", "heard": "Работа-прайс."},
]


def loop_rows() -> list[dict]:
    labels = json.loads((VERIFY / "labels.json").read_text(encoding="utf-8"))
    rows = []
    for line in (VERIFY / "signals-base.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["kind"] == "take":
            rows.append({"key": row["key"], "lang": row["lang"], "text": row["text"], "heard": row["heard"],
                         "source": "stored", "verdict": labels.get(row["key"], {}).get("verdict")})
    starter = RESULTS / "starter-loops-base.jsonl"
    if starter.exists():
        for line in starter.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("heard") is not None:
                rows.append({"key": "starter/" + row["key"], "lang": row["lang"], "text": row["text"],
                             "heard": row["heard"], "source": "starter", "verdict": None,
                             "path": row["path"], "direction": row["direction"]})
    return rows + [dict(one) for one in KNOWN_LOOP]


def word_rows() -> list[dict]:
    rows = []
    for path in sorted(STARTER.glob("*/heard.jsonl")):
        vocabulary = path.parent.name
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("heard") is None:
                continue
            rows.append({"key": f"word/{vocabulary}/{row['file']}", "lang": vocabulary, "text": row["text"],
                         "heard": row["heard"], "source": "starter", "target": row.get("target"),
                         "path": str((path.parent / "audio" / row["file"]).relative_to(ROOT))})
    return rows + [{**one, "source": "known", "verdict": "wrong"} for one in KNOWN_WORD]


def primary(lang: str) -> str:
    return lang.split("-")[0].lower()


def table(header: list[str], body: list[list]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in body]
    return lines


def judged() -> dict[str, str]:
    """`right` or `wrong` for every take judged by ear, here or in `take-verification/`."""
    path = RESULTS / "labels.json"
    labels = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    named = {"right": "right", "retake": "wrong", "keep": "wrong"}
    return {key: named[one["verdict"]] for key, one in labels.items() if one.get("verdict") in named}


def as_shipped(loops: list[dict], words: list[dict]) -> list[str]:
    """The labels against each threshold, and what the shipped functions fire on per language."""
    ear = judged()
    verdict = {row["key"]: ear.get(row["key"]) or row.get("verdict") for row in loops}
    out = ["## Against every label", "",
           "`unheard` by threshold, over the loop lines judged by ear here and in `take-verification/`.", ""]
    body = []
    for tau in TAUS:
        fired = Counter(verdict[row["key"]] for row in loops if row["unheard"] is not None and row["unheard"] >= tau)
        body.append([tau, fired["wrong"], fired["right"]])
    out += table(["τ", "wrong caught", "right fired on"], body) + [""]
    out += ["`unheard` as it ships (τ 0.6; in a script written without spaces only a silent take or six characters "
            "more than the text; a transcript of three words more held to whole words), rows fired per language; "
            "and `added` (three words heard outside the text), rows it fires on that `unheard` does not and that "
            "did not leak a word of a known direction:", ""]
    count: dict[str, Counter] = defaultdict(Counter)
    more: list[list[str]] = []
    for row in loops:
        lang = primary(row["lang"])
        count[lang]["rows"] += 1
        if shipped.unheard(row["heard"], row["text"], lang) is not None:
            count[lang]["fired"] += 1
            count[lang][verdict[row["key"]] or "unjudged"] += 1
        elif (shipped.comparable(row["heard"], row["text"]) and shipped.added(row["heard"], row["text"], lang)
              and not shipped.leaked(row["heard"], row["text"], row.get("direction", ""), lang)):
            count[lang]["added"] += 1
            more.append([lang, row["text"][:40], row["heard"][:90]])
    out += table(["lang", "rows", "fired", "judged wrong", "judged right", "not judged", "added"],
                 [[lang, one["rows"], one["fired"], one["wrong"], one["right"], one["unjudged"], one["added"]]
                  for lang, one in sorted(count.items())]) + [""]
    out += ["What `added` alone fires on, none of it judged by ear:", ""]
    out += table(["lang", "text", "heard"], more) + [""]
    out += ["Over the word and example takes, `changed` as it ships (four letters longer) and what `unheard` "
            "would fire on:", ""]
    count = defaultdict(Counter)
    for row in words:
        if row["source"] == "known":
            continue
        lang = primary(row["lang"])
        count[lang]["rows"] += 1
        count[lang]["changed"] += bool(shipped.changed(row["heard"], row["text"], lang))
        if shipped.unheard(row["heard"], row["text"], lang) is not None:
            count[lang]["unheard"] += 1
            count[lang]["right"] += ear.get(row["key"]) == "right"
    out += table(["lang", "rows", "changed", "unheard", "of those judged right"],
                 [[lang, one["rows"], one["changed"], one["unheard"], one["right"]]
                  for lang, one in sorted(count.items())])
    known = sum(bool(shipped.changed(row["heard"], row["text"], "ru")) for row in words if row["source"] == "known")
    return out + ["", f"Known changed words caught: {known} of {len(KNOWN_WORD)}.", ""]


def main() -> int:
    report = ["# Said otherwise: results", ""]
    firings = []

    # ── unheard, over loop lines ──
    loops = loop_rows()
    for row in loops:
        row["unheard"] = rules.unheard_score(row["heard"], row["text"], primary(row["lang"]))
    by_source = defaultdict(list)
    for row in loops:
        by_source[row["source"]].append(row)
    report += ["## `unheard`, over loop lines", "",
               "Rows fired per threshold τ (share of the text's letters the closest stretch is away). "
               "`n/c`: cannot compare (digits, or a script of the text missing from the transcript).", ""]
    for source in ("stored", "starter", "known"):
        rows = by_source.get(source, [])
        if not rows:
            continue
        langs = sorted({row["lang"] for row in rows})
        body = []
        for lang in langs:
            mine = [row for row in rows if row["lang"] == lang]
            cells = [sum(1 for row in mine if row["unheard"] is not None and row["unheard"] >= tau) for tau in TAUS]
            body.append([lang, len(mine), sum(1 for row in mine if row["unheard"] is None), *cells])
        total = [sum(1 for row in rows if row["unheard"] is not None and row["unheard"] >= tau) for tau in TAUS]
        body.append(["**all**", len(rows), sum(1 for row in rows if row["unheard"] is None), *total])
        report += [f"### {source}", ""] + table(["lang", "rows", "n/c", *[f"τ {tau}" for tau in TAUS]], body) + [""]
    judged = [row for row in loops if row.get("verdict")]
    body = []
    for tau in TAUS:
        fired = Counter(row["verdict"] for row in judged if row["unheard"] is not None and row["unheard"] >= tau)
        body.append([tau, fired["wrong"], fired["right"], fired["unsure"]])
    report += ["### Against what was judged by ear (the 82, and «F you!»)", ""]
    report += table(["τ", "wrong", "right", "unsure"], body) + [""]
    for row in loops:
        if row["unheard"] is not None and row["unheard"] >= LOOSE_TAU:
            firings.append({**row, "rule": "unheard"})

    # ── changed, over word and example takes ──
    words = word_rows()
    for row in words:
        lang = primary(row["lang"])
        row["by_char"] = rules.by_character(row["text"], lang)
        row["comparable"] = rules.comparable(row["heard"], row["text"])
        if not row["comparable"]:
            continue
        if row["by_char"]:
            row["runs"] = rules.align_characters(row["heard"], row["text"], lang)
        else:
            row["pairs"] = rules.align_words(row["heard"], row["text"], lang)

    def fires(row, k, theta, m):
        if not row["comparable"]:
            return []
        if row["by_char"]:
            return [run for run in row["runs"] if len(run) >= m]
        return rules.word_faults(row["pairs"], k, theta)

    report += ["## `changed`, over word and example takes", "",
               "Spaced scripts: rows fired per `k` (letters longer) and θ (unlike, share of the longer; "
               "`off` counts only longer). The known faults are the three Russian takes.", ""]
    spaced = [row for row in words if not row["by_char"]]
    langs = sorted({row["lang"] for row in spaced})
    header = ["k", "θ", *langs, "known caught"]
    body = []
    for k in KS:
        for theta in THETAS:
            counts = [sum(1 for row in spaced if row["lang"] == lang and row["source"] != "known" and fires(row, k, theta, 0))
                      for lang in langs]
            caught = sum(1 for row in spaced if row["source"] == "known" and fires(row, k, theta, 0))
            body.append([k, "off" if theta > 1 else theta, *counts, f"{caught}/3"])
    sizes = [sum(1 for row in spaced if row["lang"] == lang and row["source"] != "known") for lang in langs]
    report += [f"Rows: {dict(zip(langs, sizes))}; not comparable: "
               f"{sum(1 for row in spaced if not row['comparable'])}.", ""]
    report += table(header, body) + [""]
    unspaced = [row for row in words if row["by_char"]]
    langs = sorted({row["lang"] for row in unspaced})
    body = [[m, *[sum(1 for row in unspaced if row["lang"] == lang and fires(row, 0, 0, m)) for lang in langs]] for m in MS]
    sizes = [sum(1 for row in unspaced if row["lang"] == lang) for lang in langs]
    report += ["Scripts written without spaces: rows fired per `m` (characters heard beyond the text, in one run).",
               f"Rows: {dict(zip(langs, sizes))}; not comparable: "
               f"{sum(1 for row in unspaced if not row['comparable'])}.", ""]
    report += table(["m", *langs], body) + [""]
    for row in words:
        found = fires(row, LOOSE_K, LOOSE_THETA, LOOSE_M)
        if found:
            out = {key: value for key, value in row.items() if key not in ("pairs", "runs")}
            out["pairs"] = [[pair.text, pair.heard] for pair in row.get("pairs", [])]
            out["runs"] = row.get("runs", [])
            firings.append({**out, "rule": "changed", "found": found})

    report += ["## Loose cell sent to the ear", "",
               f"`unheard` τ ≥ {LOOSE_TAU}; `changed` k = {LOOSE_K}, θ = {LOOSE_THETA}, m = {LOOSE_M}. "
               f"{len(firings)} rows fired: "
               f"{dict(Counter((row['rule'], row['lang']) for row in firings).most_common())}", ""]
    report += as_shipped(loops, words)
    (RESULTS / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    with (RESULTS / "firings.jsonl").open("w", encoding="utf-8") as out:
        for row in firings:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
