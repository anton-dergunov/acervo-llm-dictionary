"""What every stage shares: files, seeds, the words as articles, and the clips as candidates."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import random
import sys
import threading
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from acervo.article import ArticleView, SenseView  # noqa: E402
from acervo.clips.corpus import Candidate  # noqa: E402

WORDS = HERE / "words.json"
CANDIDATES = HERE / "candidates.jsonl"
JUDGE_PROMPT = HERE / "judge-prompt.md"
JUDGEMENTS = HERE / "judgements.jsonl"
REPLIES = HERE / "judge-replies.jsonl"
OWNER = HERE / "owner-labels.json"
RUNS = HERE / "runs"
DATA = HERE / "data"                    # ignored: the copy of the index, and the labelling page
# Where the corpus's own repository is checked out: its judged clips and the page for the owner's labels.
CLIPS_V1 = Path(os.environ.get("SPOKEN_USAGE_RETRIEVAL", ROOT.parent / "spoken-usage-retrieval")) / "evaluation/clips-v1"
CORPUS_URL = "http://127.0.0.1:8797/api/v1"

_lock = threading.Lock()


def config() -> dict[str, Any]:
    return json.loads((HERE / "config.json").read_text(encoding="utf-8"))


def digest(*parts: Any) -> str:
    return hashlib.sha256("\0".join(map(str, parts)).encode()).hexdigest()


def shuffled(items: Iterable[Any], *seed: Any) -> list[Any]:
    result = list(items)
    random.Random(digest(*seed)).shuffle(result)
    return result


def read(path: Path) -> Any:
    if not path.exists():
        raise SystemExit(f"{path.name} is missing: run the earlier stages first")
    return json.loads(path.read_text(encoding="utf-8"))


def lines(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def save(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def save_lines(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def append(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock, path.open("a", encoding="utf-8") as out:
        out.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


def screen(path: Path | None) -> Any:
    """Whether a row holds something the owner does not want in a repository. The words are private."""
    if path is None or not path.exists():
        raise SystemExit("--unwanted <private word list> is needed: nothing is saved without this check")
    spec = importlib.util.spec_from_file_location("private_words", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return lambda row: bool(module.W.search(json.dumps(row, ensure_ascii=False)) or module.is_bad(row["video"]))


# ── a word, as Acervo's article ─────────────────────────────────────────────


def sense_id(word: Mapping[str, Any], number: int) -> str:
    return "s" + digest(word["key"], number)[:14]


def article_of(word: Mapping[str, Any]) -> ArticleView:
    """The starter's article, in the shape the server hands to the selector."""
    raw = word["article"]
    return ArticleView(
        lexeme={"id": "l" + digest(word["key"])[:14], "headword": raw["headword"], "lemma": raw["lemma"],
                "language": word["language"], "pos": raw.get("pos"), "register": raw.get("register"),
                "shortGloss": raw.get("shortGloss")},
        vocabulary={"glossLangs": word["glossLangs"], "region": word["region"]},
        topics=[],
        senses=[SenseView(id=sense_id(word, sense["number"]), definition=sense["definition"],
                          definition_lang=sense["definitionLang"], domain=sense.get("domain"),
                          glosses=sense["glosses"], order=sense["number"] - 1, examples=sense["examples"])
                for sense in raw["senses"]],
    )


def candidate_of(row: Mapping[str, Any]) -> Candidate:
    fields = {**row["candidate"]}
    fields["speech_style"], fields["varieties"] = tuple(fields["speech_style"]), tuple(fields["varieties"])
    return Candidate(**fields)


def clips_of(rows: Sequence[Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Each word's candidates in the order the corpus gave them."""
    found: dict[str, list[dict[str, Any]]] = {}
    for row in sorted(rows, key=lambda row: row["place"]):
        found.setdefault(row["word"], []).append(dict(row))
    return found
