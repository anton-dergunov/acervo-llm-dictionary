"""What the quick look-up answers for every tap, through the shipped prompt and parser.

    .venv/bin/python experiments/photo-capture-cjk/look_up.py SCORES RUN [--provider ID] [--model ID]

`SCORES` is a run of `score.py`: the word each tap selected and the sentence it is in, as the app would send them. One
call for each distinct sentence and selection. An answer is right when its headword or lemma is one the label accepts.
Replies are kept in `private/look-ups/RUN.jsonl`, and a second start asks only what is missing. A tap that selected
nothing asks nothing, and counts as wrong.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from acervo.errors import ApiError
from acervo.models import call
from acervo.models.errors import ProviderError
from acervo.models.local import load_local
from acervo.services.capture import resolve as resolving
from common import PRIVATE, ROOT, folded

NAMES = {"zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scores")
    parser.add_argument("run")
    parser.add_argument("--provider", default="vertex")
    parser.add_argument("--model", default="gemini-3.5-flash-lite")
    args = parser.parse_args()
    rows = json.loads((PRIVATE / "scores" / f"{args.scores}.json").read_text(encoding="utf-8"))
    out = PRIVATE / "look-ups" / f"{args.run}.jsonl"
    out.parent.mkdir(exist_ok=True)
    kept = {one["key"]: one for one in map(json.loads, out.read_text(encoding="utf-8").splitlines())} if out.exists() else {}
    provider, lock, tokens = load_local().find(args.provider), threading.Lock(), collections.Counter()

    def answered(settings, owner, system, user, **_):
        result = call.text(user, row=provider, model=args.model, system=system, as_json=True, timeout=30)
        tokens["in"] += result.answer.spent.input_tokens
        tokens["out"] += result.answer.spent.output_tokens
        return result.parsed, result

    resolving.llm_json = answered
    settings = SimpleNamespace(prompts_path=ROOT / "prompts")
    asked = {key(row): row for row in rows if row["selection"] and key(row) not in kept}

    def one(item) -> None:
        name, row = item
        request = {"text": row["sentence"], "source": "photo", "language": row["language"], "selection": row["selection"]}
        vocabulary = [{"language": row["language"], "displayName": NAMES[row["language"]], "glossLangs": ["en"]}]
        for attempt in range(4):
            began, answer, error = time.perf_counter(), None, None
            try:
                answer, _ = resolving.resolve(settings, "", request, vocabulary, quick=True)
                break
            except ApiError as refused:
                if refused.code != "unreadable_input":
                    raise
                error = refused.code
                break
            except ProviderError as refused:
                error = str(refused)[:200]
                if attempt == 3:
                    print(row["id"], error[:80], flush=True)
                    return
                time.sleep(5 * (attempt + 1))
        entry = {"key": name, "seconds": round(time.perf_counter() - began, 3), "error": error, "answer": answer}
        with lock, out.open("a", encoding="utf-8") as file:
            kept[name] = entry
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, asked.items()))
    report(rows, kept)
    print(f"asked {len(asked)}, tokens {dict(tokens)}")


def key(row: dict) -> str:
    where = row["selection"] or {}
    return f"{row['photo']}:{where.get('start')}-{where.get('end')}:{row['sentence']}"


def right(row: dict, kept: dict) -> bool:
    answer = (kept.get(key(row)) or {}).get("answer") or {}
    return bool({plain(answer.get(name)) for name in ("headword", "lemma")} & {plain(one) for one in row["accept"]} - {""})


def plain(text: str | None) -> str:
    """A word as it is compared: without the reading a headword may carry in brackets."""
    return re.sub(r"[(\[].*?[)\]]", "", folded(text or ""))


def report(rows: list[dict], kept: dict) -> None:
    groups = collections.defaultdict(list)
    for row in rows:
        groups[f"{row['language']} {row['kind']}"].append(row)
    print("| group | taps | right word |\n| --- | --- | --- |")
    for name, group in groups.items():
        print(f"| {name} | {len(group)} | {100 * sum(right(row, kept) for row in group) / len(group):.0f}% |")
    for row in rows:
        if row["selection"] and not right(row, kept):
            answer = (kept.get(key(row)) or {}).get("answer") or {}
            print(f"- {row['id']} want {'|'.join(row['accept'])}, tapped {row['selected']} ({row['cut']}): "
                  f"{answer.get('headword')} / {answer.get('lemma')} — {answer.get('gloss')}")


if __name__ == "__main__":
    main()
