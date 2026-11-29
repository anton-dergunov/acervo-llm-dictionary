"""Shared by this experiment: paths, the drafts, candidates as the app has them, the comparison, the arms.

`same` is not the shipped `ipa_verdict`: that one merges ɑ and a and primary and secondary stress, and
two errors of the gain set are exactly those. Here notation is evened out (marks of narrow detail, ties,
affricate ligatures, ɡ/g, ɹ/r, tones written as diacritics in Thai) and nothing else: ɑ and a stay
apart, stress is the primary one and is compared, by which vowel carries it, only where both sides mark it.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WIKTIONARY = ROOT / "experiments" / "starter-wiktionary"
for folder in (WIKTIONARY, ROOT / "scripts" / "starter", ROOT / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(1, str(folder))    # after this directory, which has a score.py of its own

import common  # noqa: E402  (experiments/starter-wiktionary)
from acervo.services import prompts as prompt_files  # noqa: E402
from acervo.services.capture import compose as compose_module  # noqa: E402
from acervo.services.capture.dictionary_check import _OPTIONAL, _VOWELS, attested, keys_for  # noqa: E402
from acervo.services.dictionaries.lookup import articles_for  # noqa: E402

RESULTS = HERE / "results"
SETS = RESULTS / "sets"
PROMPTS = ROOT / "prompts"
ARMS = HERE / "arms"
DICTIONARIES = common.SERVED
DROP = {("es-MX", "los pantalones"), ("pl-PL", "pieniądze"), ("ru", "отель")}

drafts: dict[tuple[str, str], dict] = {
    (v, w["key"]): w for v in common.VOCABULARIES for w in common.drafts(v)}


def rank(item: str) -> int:
    return int(hashlib.sha256(("dictionary-evidence:" + item).encode()).hexdigest()[:12], 16)


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in open(path, encoding="utf-8")] if path.exists() else []


def write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


# ── the comparison ──────────────────────────────────────────────────────────

#: Marks of narrow detail and tie bars: syllabic, non-syllabic, advanced, retracted, raised, lowered, rounded, dental…
_MARKS = dict.fromkeys(map(ord, "̩̯̟̠̝̞̹̜̪̺̍̈̽̚͜͡"))
_SPELL = {"g": "ɡ", ":": "ː", "'": "ˈ", "ɹ": "r", "ɚ": "ər", "ɝ": "ɜr",
          "ʧ": "tʃ", "ʤ": "dʒ", "ʨ": "tɕ", "ʥ": "dʑ", "ʦ": "ts", "ʣ": "dz"}
_THAI = {"̀": "˨˩", "̂": "˥˩", "́": "˦˥", "̌": "˩˩˦"}
_SKIP = set("/[]. ‿()") | {"ˌ"}
_TONES = set("˥˦˧˨˩")


def tokens(ipa: str, vocabulary: str) -> tuple[list[str], int | None]:
    """The phones, and the number of the vowel the primary stress is on (None when unmarked)."""
    text = unicodedata.normalize("NFD", ipa.strip())
    if vocabulary == "vi-VN":
        text = re.sub("ʔ(?=[ɓɗ])", "", text)
    if vocabulary == "th-TH":
        text = "".join(_THAI.get(c, c) for c in text)
    out: list[str] = []
    stress, vowels, pending = None, 0, False
    for c in text:
        for piece in _SPELL.get(c, c):
            if piece in _SKIP or ord(piece) in _MARKS:
                continue
            if piece == "ˈ":
                pending = True
                continue
            if out and (unicodedata.combining(piece) or unicodedata.category(piece) == "Lm" or piece == "ː"
                        or piece in _TONES):
                out[-1] += piece
                continue
            out.append(piece)
            if piece in _VOWELS:
                if pending and stress is None:
                    stress, pending = vowels, False
                vowels += 1
    return out, stress


def variants(ipa: str) -> list[str]:
    done: list[str] = []
    pending = [part.strip() for part in re.split(r"[,~]", ipa) if part.strip()]
    while pending and len(done) < 16:
        item = pending.pop(0)
        found = _OPTIONAL.search(item)
        if found is None:
            done.append(item)
        else:
            pending += [item[:found.start()] + found[1] + item[found.end():], item[:found.start()] + item[found.end():]]
    return done


def edits(a: list[str], b: list[str]) -> int:
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def distance(a: str, b: str, vocabulary: str) -> int:
    """The fewest edits between two transcriptions; a primary stress on another vowel is one."""
    best = None
    for x in variants(a):
        for y in variants(b):
            (left, s), (right, t) = tokens(x, vocabulary), tokens(y, vocabulary)
            d = edits(left, right) + (s is not None and t is not None and s != t)
            best = d if best is None else min(best, d)
    return 999 if best is None else best


def same(a: str | None, b: str | None, vocabulary: str) -> bool:
    return bool(a and b) and distance(a, b, vocabulary) == 0


def tail(ipa: str | None, words: int) -> str | None:
    """The last `words` words of a transcription, which is what a candidate found without the phrase's
    first word answers for."""
    if not ipa:
        return None
    said = ipa.strip().strip("/[]").split()
    return " ".join(said[-words:]) if len(said) > words else ipa


# ── candidates, as the app has them ─────────────────────────────────────────


def found_for(at: tuple[str, str]) -> list:
    draft = drafts[at]["draft"]
    return [f for f in articles_for(DICTIONARIES, draft["language"], keys_for(draft["headword"], draft["lemma"] or ""))
            if attested(f.articles)[1]]


def entries_for(at: tuple[str, str]) -> list[dict]:
    """One per distinct (word, part of speech, transcriptions): what a line of the block shows."""
    out: list[dict] = []
    for f in found_for(at):
        for a in f.articles:
            listed = attested([a])[1]
            if not listed:
                continue
            definition = next((s.get("definition") for s in a.get("senses") or [] if s.get("definition")), "") or ""
            definition = " ".join(definition.split())
            entry = {"word": a.get("headword") or f.key, "key": f.key, "pos": a.get("posLabel") or a.get("pos") or "",
                     "gloss": definition if len(definition) <= 60 else definition[:59].rstrip() + "…", "ipas": listed}
            if not any(e["word"] == entry["word"] and e["pos"] == entry["pos"] and e["ipas"] == listed for e in out):
                out.append(entry)
    return out


def transcriptions(entries: list[dict]) -> list[str]:
    return list(dict.fromkeys(i for e in entries for i in e["ipas"]))


BLOCK = "Transcriptions a dictionary lists for this spelling, one line per entry:"


def block(entries: list[dict]) -> str:
    lines = [BLOCK]
    for e in entries:
        label = ": ".join(x for x in (e["pos"], e["gloss"]) if x)
        lines.append(f"- {e['word']}" + (f" ({label})" if label else "") + ": " + ", ".join(e["ipas"]))
    return "\n".join(lines)


# ── the arms' prompts: copies, never the prompt itself ──────────────────────

IPA_RULE = ("(`los pantalones` → `/pantaˈlones/`, not its lemma's `/pantaˈlon/`). `null` if you are not confident. "
            "`null` for Mandarin Chinese: its\n  transcription is derived from the reading.\n")
AS_FACT = ("  When the request lists transcriptions from a dictionary, they are how the word is pronounced. Write the\n"
           "  listed transcription for this word, as a broad transcription.\n")
FALLIBLE = ("  When the request lists transcriptions, they come from a community dictionary and are evidence, not the\n"
            "  answer. Any of them may be a mistake, a fragment of a transcription, another word or another form\n"
            "  spelled the same, another variety than this learner's, or narrower than a learner needs, and an entry\n"
            "  may cover only part of the headword. Decide from what you know how this word is pronounced, in this\n"
            "  meaning and form and in this learner's variety, and write its broad transcription. Check each listed\n"
            "  transcription sound by sound and syllable by syllable against that, and use it only where it fits.\n"
            "  Where a listed one differs and you are sure of yours, write yours. Where you are unsure, the listed\n"
            "  one that fits this meaning, form and variety is the better guess. Always transcribe the whole headword.\n")
COMMIT_RULE = ("- `ipaUnaided` — the transcription you would write if no dictionary were listed, by the same rules as\n"
               "  `ipa`. Write it first, from your own knowledge alone, and do not change it to match a listed one. Then\n"
               "  write `ipa`, which may be the same or may correct it.\n")


def arm_prompts() -> None:
    source = (PROMPTS / "acervo_compose.md").read_text(encoding="utf-8")
    assert source.count(IPA_RULE) == 1, "the ipa rule of the prompt is not where it was"
    fields = '  "ipa": "/disˈfɾaθ/",\n'
    assert source.count(fields) == 1 and source.count("- `ipa` —") == 1
    made = {2: source.replace(IPA_RULE, IPA_RULE + AS_FACT), 3: source.replace(IPA_RULE, IPA_RULE + FALLIBLE)}
    made[4] = (made[3].replace(fields, '  "ipaUnaided": "/disˈfɾaθ/",\n' + fields)
               .replace("- `ipa` —", COMMIT_RULE + "- `ipa` —"))
    for arm, text in made.items():
        folder = ARMS / str(arm)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "acervo_compose.md").write_text(text, encoding="utf-8")


def parts(arm: int, at: tuple[str, str], vocabulary: dict, topics: list[dict], entries: list[dict]):
    """The request, as the builder sends it, plus the candidates for arms 2 to 4."""
    import build
    word = drafts[at]["word"]
    draft = drafts[at]["draft"]
    resolution = {"language": vocabulary["language"], "headword": draft["headword"], "lemma": draft["lemma"],
                  "pos": draft["pos"], "sentences": []}
    prompt_files._cache.clear()       # keyed by name, so a second arm would be sent the first's
    system, user, check = compose_module.compose_parts(
        PROMPTS if arm == 1 else ARMS / str(arm), DICTIONARIES, resolution, build.compose_request(word),
        build.record_for(vocabulary), topics)
    prompt_files._cache.clear()
    return system, (user + "\n\n" + block(entries) if arm > 1 and entries else user), check
