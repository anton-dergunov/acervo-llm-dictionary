"""How many of the owner's own articles teach something false, and what corrects them.

    P=.venv/bin/python; O=experiments/own-words/own_words.py
    set -a; . ./credentials.env; set +a
    $P $O pull                     # the owner's graph → out/graph.json (ignored by Git)
    $P $O calibrate                # the changed rubric on the 40 drafts whose mistakes are known
    $P $O judge --pilot            # 75 Spanish and 75 English articles, at random
    $P $O judge                    # the rest, in the same judgment
    $P $O correct                  # one request for each article with a serious finding
    $P $O recheck                  # rule checks, then the judge reads each corrected article
    $P $O rules                    # what a rule finds beside the judge, settled by the corrector too
    $P $O report

`pull` only reads. Nothing here writes to the server.

**What is judged.** The live words of the vocabularies in `LANGUAGES`, after the free fixes (`free_fixes`), as
`compose-judge/judge.py` renders them. Only text a model wrote is judged; the owner's sentences and the
clips are shown under the entry as context. **The judge** is Claude Sonnet and **the corrector** Claude Opus,
both through `claude -p` on the subscription, with the calls and the resuming of `article-benchmark/bench.py`.

Results are keyed by the word's record id and carry its headword. The owner's own sentences are never
written to a tracked file by this script; `out/` holds the graph and is ignored.
"""

from __future__ import annotations

import argparse
import copy
import html
import importlib.util
import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bench = _module("article_bench", HERE.parent / "article-benchmark" / "bench.py")

from acervo.domain.validation import GENDER_VALUES, POS_VALUES, REGISTER_VALUES  # noqa: E402
from acervo.models.locales import language_name  # noqa: E402
from acervo.services.capture.vet import GENDERED_POS, ipa_without_article  # noqa: E402

LANGUAGES = ("es", "en", "zh-Hans")
GRAPH = HERE / "out" / "graph.json"
CORRECT = HERE / "correct.md"
CORRECTIONS = HERE / "corrections.jsonl"
RECHECK = HERE / "recheck.jsonl"
RULES = HERE / "rules.jsonl"
JUDGE = "claude-sonnet-5-6"
CORRECTOR = "claude-opus-5-6"
SEED = 20261224
PILOT = {"es": 75, "en": 75}
SERIOUS = 3
MISSING = "sense.missing"
# Changed by hand after they were made (`editedAt` later than `createdAt`, by a device, one word at a time):
# findings are reported and never corrected.
BY_HAND = {"tantrum", "que se mejoren", "el tobillo", "se suele", "tierno", "la pelota", "el pincel"}
# Phrases whose article belongs to the expression, so it is transcribed with the rest.
ARTICLE_STAYS = {"un día de por medio", "un fuego"}
ARTICLES = {"el", "la", "los", "las", "un", "una"}

bench.JUDGED = HERE / "judged"
bench.RUBRIC = HERE / "rubric.md"


# ── the words ───────────────────────────────────────────────────────────────


def live(rows: list[dict]) -> list[dict]:
    return [row for row in rows if not row["deleted"]]


def words(changes: dict[str, list[dict]]) -> dict[str, dict[str, Any]]:
    """Each word in scope by id: its records, senses in order, and a sense's examples apart by who wrote them."""
    vocabularies = {v["id"]: v for v in live(changes["vocabularies"]) if v["language"] in LANGUAGES}
    out = {row["id"]: {"lexeme": row, "vocabulary": vocabularies[row["vocabularyId"]], "senses": []}
           for row in live(changes["lexemes"]) if row["vocabularyId"] in vocabularies}
    senses = {}
    for row in sorted(live(changes["senses"]), key=lambda r: (r["order"], r["id"])):
        if row["lexemeId"] in out:
            senses[row["id"]] = {"record": row, "examples": [], "context": []}
            out[row["lexemeId"]]["senses"].append(senses[row["id"]])
    for row in sorted(live(changes["examples"]), key=lambda r: (r["createdAt"], r["id"])):
        if row["senseId"] in senses:
            senses[row["senseId"]]["examples" if row["origin"] == "llm" else "context"].append(row)
    return out


def without_article(lexeme: dict[str, Any], ipa: str) -> str:
    """The transcription without the article the headword starts with. The shipped rule covers an article and
    one word, and takes any first word for one; longer phrases are mostly stored without it already."""
    first = lexeme["headword"].split()[0].lower()
    if first not in ARTICLES:
        return ipa
    if len(lexeme["headword"].split()) > 2:
        return re.sub(rf"^/{first}\s+", "/", ipa)
    return ipa_without_article(lexeme["headword"], lexeme["lemma"], ipa, lexeme["pos"]) or ipa


def free_fixes(lexeme: dict[str, Any]) -> dict[str, tuple[str | None, str | None]]:
    """The fields a rule corrects, as (old, new)."""
    fixes = {}
    if lexeme.get("gender") and lexeme["pos"] not in GENDERED_POS:
        fixes["gender"] = (lexeme["gender"], None)
    old = ipa = lexeme.get("ipa")
    if ipa and lexeme["language"] == "es":
        if lexeme["headword"] not in ARTICLE_STAYS and lexeme["headword"] not in BY_HAND:
            ipa = without_article(lexeme, ipa)
        ipa = ipa.replace("θ", "s")
        if ipa != old:
            fixes["ipa"] = (old, ipa)
    if lexeme["headword"] in BY_HAND:
        fixes.pop("gender", None)
    return fixes


def fixed(word: dict[str, Any]) -> dict[str, Any]:
    word = copy.deepcopy(word)
    for name, (_, new) in free_fixes(word["lexeme"]).items():
        word["lexeme"][name] = new
    return word


def load() -> dict[str, dict[str, Any]]:
    return {key: fixed(word) for key, word in words(json.loads(GRAPH.read_text(encoding="utf-8"))).items()}


def cmd_pull(args: argparse.Namespace) -> int:
    from acervo.client import AcervoClient

    client = AcervoClient(os.environ["ACERVO_SERVER_URL"])
    client.sign_in(os.environ["ACERVO_OWNER_EMAIL"], os.environ["ACERVO_OWNER_PASSWORD"])
    changes = client.pull_graph(since=0)["changes"]
    GRAPH.parent.mkdir(exist_ok=True)
    GRAPH.write_text(json.dumps(changes, ensure_ascii=False), encoding="utf-8")
    held = words(changes)
    fixes = [free_fixes(word["lexeme"]) for word in held.values()]
    for language in LANGUAGES:
        print(language, sum(w["lexeme"]["language"] == language for w in held.values()), "words")
    print("gender cleared:", sum("gender" in f for f in fixes))
    print("θ → s:", sum("θ" in (f["ipa"][0] if "ipa" in f else "") for f in fixes))
    print("article taken out of the transcription:",
          [f["ipa"] for f in fixes if "ipa" in f and f["ipa"][0].replace("θ", "s") != f["ipa"][1]])
    return 0


# ── what a model reads ──────────────────────────────────────────────────────


def shown(word: dict[str, Any]) -> str:
    """The article with its header and dictionary hint, and the sentences nobody is to judge."""
    lexeme, vocabulary = word["lexeme"], word["vocabulary"]
    glosses = ", ".join(language_name(g) for g in vocabulary["glossLangs"])
    variety = f", vocabulary of the {vocabulary['region']} variety" if vocabulary.get("region") else ""
    # Stored notes are in English in every vocabulary, whatever `notesLang` now asks of new ones.
    header = (f"A word in {language_name(lexeme['language'])} ({lexeme['language']}{variety}). Definitions are written in "
              f"{language_name(vocabulary['definitionLang'])}, glosses and example translations in {glosses}, notes in English.")
    draft = {**lexeme, "senses": [{**s["record"], "examples": s["examples"]} for s in word["senses"]]}
    body = bench.shown.render({"vocabulary": lexeme["language"], "word": {"key": lexeme["id"]}, "draft": draft})
    context = [f"  sense [{i}]: {row['text']} — {row.get('translation') or '–'}"
               for i, s in enumerate(word["senses"]) for row in s["context"]]
    if context:
        body += "\nsentences the owner collected for it — context only, NOT to be judged or changed:\n" + "\n".join(context)
    return f"{header}\n\n{body}"


# ── judging ─────────────────────────────────────────────────────────────────


def pilot(held: dict[str, dict[str, Any]]) -> list[str]:
    draw = random.Random(SEED)
    return [key for language, n in PILOT.items()
            for key in draw.sample(sorted(k for k, w in held.items() if w["lexeme"]["language"] == language), n)]


def answers(name: str = "all") -> dict[str, list[dict[str, Any]]]:
    return {row["key"]: row["faults"] for row in bench.jsonl(bench.JUDGED / name / "faults.jsonl")}


def cmd_judge(args: argparse.Namespace) -> int:
    held = load()
    keys = pilot(held) if args.pilot else sorted(held)
    left = bench.judge_all("all", [(key, shown(held[key])) for key in keys], JUDGE, None, args.workers)
    found = answers()
    for key in keys if args.pilot else []:
        for f in found.get(key, []):
            if f["severity"] >= SERIOUS:
                print(f"\n{key} {held[key]['lexeme']['headword']}: {f['category']} {f.get('path')} «{f.get('quote')}» {f.get('why')}")
    return 1 if left else 0


def cmd_calibrate(args: argparse.Namespace) -> int:
    return bench.cmd_calibrate(argparse.Namespace(name=args.name, judge_model=JUDGE, effort=None, workers=args.workers))


# ── correcting ──────────────────────────────────────────────────────────────


FIELDS = ("headword", "shortGloss", "primaryGloss", "ipa", "gender", "register", "pos", "reading", "lemma")
CHOICES = {"gender": GENDER_VALUES, "register": REGISTER_VALUES, "pos": POS_VALUES}
EXAMPLE = ("text", "translation", "matchedForm", "matchedTranslationForm")
CYRILLIC = re.compile(r"[а-яё]", re.I)


class Refused(ValueError):
    """An edit that does not fit the article it names, and why."""


def _example(new: Any, language: str) -> dict[str, str]:
    if not isinstance(new, dict) or not all(isinstance(new.get(k) or "", str) for k in EXAMPLE) \
            or not (new.get("text") or "").strip() or not (new.get("translation") or "").strip():
        raise Refused("an example needs a text and a translation")
    new = {k: (new.get(k) or "").strip() for k in EXAMPLE}
    if new["matchedForm"] not in new["text"] or new["matchedTranslationForm"] not in new["translation"]:
        raise Refused("a matched form is not in its sentence")
    _in_language(new["text"], language)
    _in_language(new["translation"], "ru" if language == "en" else "en")
    return new


def _in_language(text: str, language: str) -> None:
    """The one mix-up a script can show here: Russian where another language belongs, or the reverse."""
    if (language == "ru") != bool(CYRILLIC.search(text)):
        raise Refused(f"«{text[:60]}» is not in {language}")


def _terms(new: Any, language: str) -> list[str]:
    if not isinstance(new, list) or not new or not all(isinstance(t, str) and t.strip() for t in new):
        raise Refused("glosses are a list of terms")
    for term in new:
        _in_language(term, language)
    return [t.strip() for t in new]


def apply_edit(word: dict[str, Any], path: str, new: Any) -> tuple[Any, Any]:
    """Apply one edit to a word in memory, by position as the corrector saw it. Returns (old, new) as text
    to show. A removed part stays in place as `None` until `settled`, so later positions still hold."""
    lexeme, language = word["lexeme"], word["lexeme"]["language"]
    gloss = word["vocabulary"]["glossLangs"][0]
    if path in FIELDS:
        if not isinstance(new, str) and new is not None:
            raise Refused(f"{path} is a text")
        value = (new or "").strip() or None
        if path in CHOICES and value is not None and value not in CHOICES[path]:
            raise Refused(f"{value} is no {path}")
        if value is None and path in ("headword", "shortGloss", "pos", "lemma"):
            raise Refused(f"{path} cannot be empty")
        if path == "ipa" and language == "es" and "θ" in (value or ""):
            raise Refused("a Spanish transcription here has /s/, not /θ/")
        if path in ("shortGloss", "primaryGloss") and value:
            _in_language(value, gloss)
        old, lexeme[path] = lexeme.get(path), value
        return old, value
    where = re.fullmatch(r"notes\[(\d+|\+)\]", path)
    if where:
        if new is not None and (not isinstance(new, str) or not new.strip()):
            raise Refused("a note is a text")
        if where[1] == "+":
            if new is None:
                raise Refused("nothing to add")
            lexeme["notes"].append(new.strip())
            return None, new.strip()
        n = int(where[1])
        if n >= len(lexeme["notes"]):
            raise Refused(f"there is no {path}")
        old, lexeme["notes"][n] = lexeme["notes"][n], new.strip() if new else None
        return old, lexeme["notes"][n]
    if path == "senses[+]":
        if not isinstance(new, dict) or not (new.get("definition") or "").strip():
            raise Refused("a new sense needs a definition")
        _in_language(new["definition"], language if word["vocabulary"]["definitionLang"] == language else "en")
        sense = {"definition": new["definition"].strip(), "domain": (new.get("domain") or "").strip(),
                 "emoji": (new.get("emoji") or "").strip(), "glosses": [{"lang": gloss, "terms": _terms(new.get("glosses"), gloss)}]}
        examples = [_example(e, language) for e in new.get("examples") or []]
        word["senses"].append({"record": sense, "examples": examples, "context": [], "added": True})
        return None, {**sense, "examples": examples}
    where = re.fullmatch(r"senses\[(\d+)\](?:\.(definition|domain|glosses|examples\[(\d+|\+)\]))?", path)
    if not where or int(where[1]) >= len(word["senses"]):
        raise Refused(f"there is no {path}")
    sense = word["senses"][int(where[1])]
    record = sense["record"]
    if where[2] is None:
        if new is not None:
            raise Refused("a whole sense can only be removed")
        if sense["context"]:
            raise Refused("this sense holds a sentence or a clip of the owner's")
        if len(live_senses(word)) < 2:
            raise Refused("a word keeps at least one sense")
        sense["removed"] = True
        return record["definition"], None
    if where[2] == "definition":
        if not isinstance(new, str) or not new.strip():
            raise Refused("a definition is a text")
        old, record["definition"] = record["definition"], new.strip()
        return old, record["definition"]
    if where[2] == "domain":
        if not isinstance(new, str):
            raise Refused("a domain is a text")
        old, record["domain"] = record.get("domain"), new.strip() or None
        return old, record["domain"]
    if where[2] == "glosses":
        old = [t for g in record["glosses"] for t in g["terms"]]
        record["glosses"] = [{"lang": gloss, "terms": _terms(new, gloss)}]
        return old, record["glosses"][0]["terms"]
    if where[3] == "+":
        sense["examples"].append(_example(new, language))
        return None, sense["examples"][-1]
    n = int(where[3])
    if n >= len(sense["examples"]):
        raise Refused(f"there is no {path}")
    old = sense["examples"][n]
    sense["examples"][n] = {**old, **_example(new, language)} if new is not None else None
    return ({k: old.get(k) for k in EXAMPLE},
            {k: sense["examples"][n][k] for k in EXAMPLE} if new is not None else None)


def live_senses(word: dict[str, Any]) -> list[dict[str, Any]]:
    return [s for s in word["senses"] if not s.get("removed")]


def settled(word: dict[str, Any]) -> dict[str, Any]:
    """The word with what was removed really gone, as the judge reads it again."""
    word = copy.deepcopy(word)
    word["lexeme"]["notes"] = [n for n in word["lexeme"]["notes"] if n is not None]
    word["senses"] = live_senses(word)
    for sense in word["senses"]:
        sense["examples"] = [e for e in sense["examples"] if e is not None]
    return word


def corrected(word: dict[str, Any], findings: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The word with every edit applied, and the edits as (path, old, new). Raises `Refused`."""
    word = copy.deepcopy(word)
    edits = []
    for finding in findings:
        for edit in finding["edits"] if finding["verdict"] == "right" else []:
            old, new = apply_edit(word, edit["path"], edit.get("new"))
            if old != new:
                edits.append({"path": edit["path"], "old": old, "new": new})
    return word, edits


def read_correction(text: str, faults: int) -> list[dict[str, Any]]:
    start, end = text.find("{"), text.rfind("}")
    try:
        found = json.loads(text[start:end + 1])["findings"]
        assert [f["n"] for f in found] == list(range(faults))
        for f in found:
            assert f["verdict"] in ("right", "rejected") and isinstance(f["edits"], list)
            assert all(isinstance(e["path"], str) for e in f["edits"])
    except (ValueError, KeyError, TypeError, AssertionError):
        raise Refused("not the object asked for") from None
    return found


def request(word: dict[str, Any], faults: list[dict[str, Any]], again: str = "") -> str:
    listed = "\n".join(f"{n}. {f['category']} at {f.get('path')}: «{f.get('quote') or ''}» — {f.get('why')}"
                       for n, f in enumerate(faults))
    return f"{shown(word)}\n\n## The reviewer's faults\n\n{listed}{again}"


def ask_correction(word: dict[str, Any], faults: list[dict[str, Any]], again: str = "") -> dict[str, Any]:
    """The corrector's answer, asked again when an edit does not fit; `failed` says why none did."""
    system, said, problem = CORRECT.read_text(encoding="utf-8"), again, ""
    for attempt in range(3):
        try:
            reply, usage = bench.ask_claude(system, request(word, faults, said), CORRECTOR, None)
        except Exception as error:  # noqa: BLE001 — a failed call is waited out and asked again
            problem = str(error)[:200]
            time.sleep(20 * (attempt + 1))
            continue
        try:
            findings = read_correction(reply, len(faults))
            _, edits = corrected(word, findings)
            return {"findings": findings, "edits": edits, "usage": usage}
        except Refused as refusal:
            problem = str(refusal)
            said = f"{again}\n\nAn earlier answer could not be used: {problem}. Answer again in full."
    return {"failed": problem}


def serious(faults: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [f for f in faults if f["severity"] >= SERIOUS]


def each(todo: list[Any], one, workers: int) -> None:
    done, lock = [0], threading.Lock()

    def step(item) -> None:
        one(item)
        with lock:
            done[0] += 1
            if done[0] % 20 == 0:
                print(f"  {done[0]} of {len(todo)}", flush=True)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(step, todo))


def cmd_correct(args: argparse.Namespace) -> int:
    held, found = load(), answers()
    done = {row["key"] for row in bench.jsonl(CORRECTIONS)}
    todo = [key for key in sorted(found) if key in held and key not in done and serious(found[key])
            and held[key]["lexeme"]["headword"] not in BY_HAND and (not args.pilot or key in pilot(held))]
    print(f"{len(done)} corrected, {len(todo)} to ask ({CORRECTOR})", flush=True)

    def one(key: str) -> None:
        faults = serious(found[key])
        answer = ask_correction(held[key], faults)
        if "failed" in answer:
            print(f"  {held[key]['lexeme']['headword']}: {answer['failed']}", flush=True)
            return
        bench.append(CORRECTIONS, {"key": key, "headword": held[key]["lexeme"]["headword"],
                                   "language": held[key]["lexeme"]["language"], "faults": faults, **answer})

    each(todo, one, args.workers)
    return 0


def latest(path: Path) -> dict[str, dict[str, Any]]:
    return {row["key"]: row for row in bench.jsonl(path)}


def cmd_recheck(args: argparse.Namespace) -> int:
    """The judge on every corrected article. What it finds goes back to the corrector once."""
    held, corrections = load(), latest(CORRECTIONS)
    done = latest(RECHECK)
    todo = [key for key, row in corrections.items() if row["edits"] and key not in done]
    rubric = bench.RUBRIC.read_text(encoding="utf-8")
    print(f"{len(done)} rechecked, {len(todo)} to ask", flush=True)

    def judged(word: dict[str, Any]) -> list[dict[str, Any]]:
        for attempt in range(3):
            try:
                faults = bench.read_faults(bench.ask_claude(rubric, shown(settled(word)), JUDGE, None)[0])
                if faults is not None:
                    return serious(faults)
            except Exception as error:  # noqa: BLE001
                print(f"  {str(error)[:120]}", flush=True)
            time.sleep(20 * (attempt + 1))
        raise RuntimeError("no judgment")

    def one(key: str) -> None:
        row = corrections[key]
        try:
            after = judged(corrected(held[key], row["findings"])[0])
            entry: dict[str, Any] = {"key": key, "headword": row["headword"], "after": after}
            if after:
                # What it finds is mostly not about the correction but a mistake the first judgment missed, so
                # it joins the list and is settled like the rest.
                faults = row["faults"] + after
                second = ask_correction(held[key], faults, "\n\n## Your earlier correction\n\n"
                                        f"{json.dumps(row['findings'], ensure_ascii=False)}\n\nThe corrected entry was reviewed again, and faults "
                                        f"{len(row['faults'])} to {len(faults) - 1} above are what the reviewer said of it; their paths are those of the "
                                        "corrected entry, while yours are always those of the entry shown above. Answer again in full, for every fault. Keep your "
                                        "earlier edits unless one of the new remarks is right about them.")
                entry["second"] = {**second, "faults": faults}
                if "failed" not in second:
                    entry["afterSecond"] = judged(corrected(held[key], second["findings"])[0]) if second["edits"] else []
            bench.append(RECHECK, entry)
        except (RuntimeError, Refused) as error:
            print(f"  {row['headword']}: {error}", flush=True)

    each(todo, one, args.workers)
    rows = latest(RECHECK).values()
    print(f"{len(rows)} rechecked; serious again {sum(bool(r['after']) for r in rows)}, "
          f"after a second correction {sum(bool(r.get('afterSecond')) for r in rows)}")
    return 0


def accepted() -> dict[str, dict[str, Any]]:
    """Each word's correction as it is to be saved: the second one where the judge sent the first back.
    `decided.json` holds what the session settled by reading: a word left out (`null`) or other findings."""
    rechecked, decided = latest(RECHECK), {}
    path = HERE / "decided.json"
    if path.exists():
        decided = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for key, row in latest(CORRECTIONS).items():
        second = rechecked.get(key, {}).get("second")
        chosen = decided[key] if key in decided else second if second and "failed" not in second else row
        if chosen:
            out[key] = {"headword": row["headword"], "language": row["language"],
                        "faults": chosen.get("faults", row["faults"]), "findings": chosen["findings"]}
    for key, row in latest(RULES).items():
        if key not in decided:
            out[key] = {name: row[name] for name in ("headword", "language", "faults", "findings")}
    return out


# ── mistakes a rule finds ───────────────────────────────────────────────────


def _plain(text: str | None) -> str:
    text = re.sub(r"\([^)]*\)", "", text or "").strip().lower().replace("ё", "е").rstrip("?!. ")
    return re.sub(r"^(to|a|an|the) ", "", text).strip()


def cut_gloss(word: dict[str, Any]) -> bool:
    """Whether `primaryGloss` is a piece of one of the word's glosses and none of them itself: *quinientos*
    as "five". An earlier script that filled the field in kept one word of the gloss."""
    lexeme = word["lexeme"]
    piece = _plain(lexeme.get("primaryGloss"))
    terms = {_plain(t) for s in word["senses"] for g in s["record"]["glosses"] for t in g["terms"]}
    terms |= {_plain(t) for t in re.split("[;,]", lexeme.get("shortGloss") or "")}
    return bool(piece) and piece not in terms and any(re.search(rf"(^|\W){re.escape(piece)}(\W|$)", t) for t in terms)


def russian_notes(word: dict[str, Any]) -> list[int]:
    return [n for n, note in enumerate(word["lexeme"]["notes"]) if note and len(CYRILLIC.findall(note)) > len(note) / 3]


def by_rule(word: dict[str, Any]) -> list[dict[str, Any]]:
    faults = []
    if cut_gloss(word):
        faults.append({"severity": SERIOUS, "category": "rule:cut-gloss", "path": "primaryGloss", "quote": word["lexeme"]["primaryGloss"],
                       "why": "One word cut out of a longer gloss. Give the shortest full translation; reject if this word alone already is one."})
    faults += [{"severity": SERIOUS, "category": "rule:russian-note", "path": f"notes[{n}]", "quote": "",
                "why": "The owner wants the notes of English words in English. Translate it faithfully."} for n in russian_notes(word)]
    return faults


def cmd_rules(args: argparse.Namespace) -> int:
    """What the rules still find once the corrections are in, settled by the corrector with the faults before."""
    held, saved, done = load(), accepted(), latest(RULES)
    todo = {}
    for key, word in held.items():
        if key in done or word["lexeme"]["headword"] in BY_HAND:
            continue
        before = saved.get(key, {"faults": [], "findings": []})
        faults = by_rule(settled(corrected(word, before["findings"])[0]))
        if faults:
            todo[key] = (before, faults)
    print(f"{len(done)} settled, {len(todo)} to ask", flush=True)

    def one(key: str) -> None:
        before, faults = todo[key]
        again = ("\n\n## Your earlier correction\n\n" + json.dumps(before["findings"], ensure_ascii=False)
                 + f"\n\nKeep those edits as they are. Faults {len(before['faults'])} and later are new; paths are those of the entry "
                 "shown above. Answer again in full, for every fault.") if before["faults"] else ""
        answer = ask_correction(held[key], before["faults"] + faults, again)
        if "failed" in answer:
            print(f"  {held[key]['lexeme']['headword']}: {answer['failed']}", flush=True)
            return
        bench.append(RULES, {"key": key, "headword": held[key]["lexeme"]["headword"], "language": held[key]["lexeme"]["language"],
                             "faults": before["faults"] + faults, **answer})

    each(list(todo), one, args.workers)
    return 0


# ── the report ──────────────────────────────────────────────────────────────


def rates(held: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Per language: articles the judge flagged, and those where the corrector agreed. A false statement and a
    missing meaning are counted apart."""
    found, corrections = answers(), latest(CORRECTIONS)
    out = []
    for language in LANGUAGES:
        keys = [k for k, w in held.items() if w["lexeme"]["language"] == language and k in found]
        row = {"language": language, "articles": len(keys)}
        for name, wanted in (("false", False), ("missing", True)):
            row[f"{name}Judged"] = sum(any((f["category"] == MISSING) == wanted for f in serious(found[k])) for k in keys)
            row[f"{name}Agreed"] = sum(
                any(x["verdict"] == "right" and (corrections[k]["faults"][x["n"]]["category"] == MISSING) == wanted
                    for x in corrections[k]["findings"]) for k in keys if k in corrections)
        row["mild"] = sum(any(f["severity"] == 2 for f in found[k]) for k in keys)
        out.append(row)
    return out


def _text(value: Any) -> str:
    """An old or new value as a reader sees it."""
    if value in (None, ""):
        return "<i>nothing</i>"
    if isinstance(value, list):
        return html.escape(", ".join(value))
    if isinstance(value, dict) and "definition" in value:
        terms = ", ".join(t for g in value["glosses"] for t in g["terms"])
        lines = [f"{value['emoji']} {value['definition']}", f"→ {terms}"] + [f"“{e['text']}” — {e['translation']}" for e in value["examples"]]
        return "<br>".join(map(html.escape, lines))
    if isinstance(value, dict):
        return f"“{html.escape(value['text'])}”<br>{html.escape(value.get('translation') or '')}"
    return html.escape(str(value))


STYLE = """:root{color-scheme:light dark;--line:#8884;--old:#b4231822;--new:#1a7f3722}
body{font:17px/1.5 system-ui,sans-serif;max-width:46rem;margin:0 auto;padding:1.2rem}
h1{font-size:1.5rem}h2{margin-top:2.5rem;font-size:1.2rem}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid var(--line);padding:.35rem;text-align:left}
article{border-top:1px solid var(--line);padding:.8rem 0}article h3{margin:0;font-size:1.05rem}
.why{opacity:.75;font-size:.92rem;margin:.2rem 0 .5rem}.old,.new{padding:.35rem .6rem;border-radius:.3rem;margin:.2rem 0}
.old{background:var(--old)}.new{background:var(--new)}small{opacity:.7}"""


def cmd_report(args: argparse.Namespace) -> int:
    """`out/spot-check.html`: the rate, and every correction as old beside new, numbered for the owner's answer."""
    held, saved, corrections = load(), accepted(), latest(CORRECTIONS)
    table = rates(held)
    for row in table:
        print(row)
    shown_words = []
    for key, row in saved.items():
        _, edits = corrected(held[key], row["findings"])
        if edits:
            shown_words.append({"key": key, **row, "edits": edits, "adds": any(e["path"] == "senses[+]" for e in edits)})
    ruled = {k for k, r in saved.items() if all(f["category"].startswith("rule:") for f in r["faults"])}
    shown_words.sort(key=lambda r: (r["adds"], LANGUAGES.index(r["language"]), r["headword"].lower()))
    numbers = {r["key"]: n for n, r in enumerate(shown_words, 1)}
    (GRAPH.parent / "numbers.json").write_text(json.dumps({n: k for k, n in numbers.items()}), encoding="utf-8")

    def block(row: dict[str, Any]) -> str:
        why = " ".join(html.escape(f["why"]) for f in row["findings"] if f["verdict"] == "right")
        parts = "".join(f"<small>{html.escape(e['path'])}</small><div class=old>{_text(e['old'])}</div><div class=new>{_text(e['new'])}</div>"
                        for e in row["edits"])
        return f"<article><h3>{numbers[row['key']]}. {html.escape(row['headword'])}</h3><p class=why>{why}</p>{parts}</article>"

    def listed(items: list[str]) -> str:
        return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else "<p>None.</p>"

    def named(row: dict[str, Any], text: str) -> str:
        return f"<b>{html.escape(row['headword'])}</b>: {html.escape(text)}"

    fixes = [free_fixes(w["lexeme"]) for w in words(json.loads(GRAPH.read_text(encoding="utf-8"))).values()]
    redefined = [f"{numbers[r['key']]}. {html.escape(r['headword'])}" for r in shown_words
                 if any(e["path"].endswith("definition") for e in r["edits"])]
    removed = [named(r, str(e["old"])) for r in shown_words for e in r["edits"] if re.fullmatch(r"senses\[\d+\]", e["path"])]
    rejected = [named(r, f"{r['faults'][f['n']]['why']} — {f['why']}") for r in {**corrections, **saved}.values()
                for f in r["findings"] if f["verdict"] == "rejected" and not r["faults"][f["n"]]["category"].startswith("rule:")]
    left_out = [named(r, "; ".join(f["why"] for f in r["faults"])) for k, r in corrections.items() if r["edits"] and k not in numbers]
    by_hand = [f"<b>{html.escape(held[k]['lexeme']['headword'])}</b>: {html.escape(f['why'])}" for k, found in answers().items()
               if k in held and held[k]["lexeme"]["headword"] in BY_HAND for f in serious(found)]
    respelled = [f"{numbers[r['key']]}. {html.escape(str(e['old']))} → {html.escape(str(e['new']))}" for r in shown_words for e in r["edits"]
                 if e["path"] == "headword"]
    small = [f"{numbers[r['key']]}. <b>{html.escape(r['headword'])}</b>: " + "; ".join(f"{_text(e['old'])} → {_text(e['new'])}" for e in r["edits"])
             for r in shown_words if r["key"] in ruled]
    plain = [r for r in shown_words if not r["adds"] and r["key"] not in ruled]
    adding = [r for r in shown_words if r["adds"]]
    first = random.Random(SEED).sample(plain + adding, min(20, len(plain + adding)))
    body = "".join([
        f"<h1>Corrections to your words</h1><p>{len(shown_words)} words change: {len(plain)} corrected, {len(adding)} gain a meaning, "
        f"{len(small)} get a small fix. "
        "Red is stored now, green is what would replace it. To leave some out, name their numbers.</p>",
        "<table><tr><th>Language<th>Articles<th>Teach something false<th>Lack an everyday meaning</tr>",
        *(f"<tr><td>{r['language']}<td>{r['articles']}<td>{r['falseAgreed']} ({r['falseAgreed'] / max(1, r['articles']):.1%})"
          f"<td>{r['missingAgreed']} ({r['missingAgreed'] / max(1, r['articles']):.1%})</tr>" for r in table), "</table>",
        f"<p>By rule, not listed one by one: {sum('gender' in f for f in fixes)} genders cleared, "
        f"{sum('ipa' in f for f in fixes)} transcriptions changed (θ to s, and no article).</p>",
        "<h2>Twenty at random</h2>", *map(block, first),
        "<h2>Headwords respelled</h2>", listed(respelled), "<h2>Meanings removed</h2>", listed(removed),
        "<h2>Redefined, so the picture may no longer fit</h2>", listed(redefined),
        "<h2>Words you edited by hand: reported, not changed</h2>", listed(by_hand),
        "<h2>Small fixes: a main translation cut to one word, or a note in Russian</h2>", listed(small),
        "<h2>All corrections</h2>", *map(block, plain), "<h2>All new meanings</h2>", *map(block, adding),
        "<h2>Corrections left out</h2>", listed(left_out),
        "<h2>Findings the corrector rejected</h2>", listed(rejected)])
    page = GRAPH.parent / "spot-check.html"
    page.write_text("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                    f"<title>Corrections to your words</title><style>{STYLE}</style><body>{body}", encoding="utf-8")
    print(f"{len(small)} small, {len(plain)} corrected, {len(adding)} gain a meaning, {len(removed)} meanings removed, {len(redefined)} redefined, "
          f"{len(respelled)} respelled, {len(rejected)} findings rejected, {len(left_out)} left out → {page}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, run in (("pull", cmd_pull), ("calibrate", cmd_calibrate), ("judge", cmd_judge),
                      ("correct", cmd_correct), ("recheck", cmd_recheck), ("rules", cmd_rules), ("report", cmd_report)):
        command = commands.add_parser(name)
        command.set_defaults(run=run)
        command.add_argument("--workers", type=int, default=3)
        if name in ("judge", "correct"):
            command.add_argument("--pilot", action="store_true")
        if name == "calibrate":
            command.add_argument("--name", default="calibration")
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
