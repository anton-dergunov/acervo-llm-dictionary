#!/usr/bin/env python3
"""Record every starter headword and example once, on this laptop, for the release zips.

    .venv/bin/python scripts/starter/record.py plan --chain vertex:Wavenet,vertex:Standard
    .venv/bin/python scripts/starter/record.py run --chain vertex:Wavenet,vertex:Standard --only es-MX
    .venv/bin/python scripts/starter/record.py run --chain vertex:Wavenet,vertex:Standard   # all twenty

The design is `docs/features/starter-vocabularies.md`, "Recordings". The script reads the builder's
final drafts (`data/starter/<id>/compose/`), exactly the ones `web/scripts/starter-bundle.ts` bundles,
and asks the pronunciation package to say each headword and each example in the vocabulary's variety.
It needs no account and no server: the providers are this laptop's `providers.local.json`.

What it writes, under the ignored `data/starter/<id>/audio/<word key>/`:

- one Ogg Opus file per spoken text, named for the kind and a digest of the words
  (`headword-<digest>.ogg`, `example-<digest>.ogg`), encoded from the provider's master by
  `pronunciation.encode`, as the server does;
- `clips.json`, the word's recordings as a bundle's `clips.yaml` describes them, but keyed by the file
  here. Which name each takes in a bundle is the bundle writer's business (`transfer.ts`,
  `spokenFields`), so the slugs are never worked out twice.

**One voice per vocabulary.** The first pair of `--chain` that speaks the vocabulary's locale, and its
first voice for it, read every clip of that vocabulary — never a backup halfway through, since a
headword's recording is a reference and a change of voice in it is heard. A busy provider is waited
out and asked again; one that keeps refusing stops the run, which picks up where it stopped.

Resumable by looking at the filesystem: a text already recorded is skipped, and a text the draft no
longer says is dropped from `clips.json` with its file. **`--replace`** moves a vocabulary to another
voice: a text recorded by any other pair or voice counts as missing, so the run records the whole
vocabulary again and resumes the same way.

**A voice that takes a direction is listened to** (`acervo.hearing`, Whisper): such a voice now and then
says more than its text, which a plain voice never does. A take heard with words beyond its own
(`hearing.added`, the stories' rule), or with a word said as a longer one («пол» as «половину»,
`hearing.changed`), is recorded once more and the second kept whatever it says; each
check is a line of `data/starter/<id>/heard.jsonl`, so the takes kept anyway can be found and heard.
The Russian, Arabic, Thai and Japanese starters are read by a Gemini voice this way
(`docs/features/starter-vocabularies.md`, "Recordings"):

    .venv/bin/python scripts/starter/record.py run --chain vertex:gemini-3.1-flash-tts-preview \
        --only ru,ar,th-TH,ja-JP --replace --workers 2
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

import yaml

from acervo import hearing
from acervo.hearing import ear
from acervo.models import chain, locales
from acervo.models.errors import ChainExhausted, ProviderRefused
from acervo.models.local import load_local
from acervo.models.providers import Providers
from acervo.pronunciation import encode
from acervo.pronunciation.speak import speak

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILDER = ROOT / "data" / "starter"
VOCABULARIES = HERE / "vocabularies.yaml"
CLIPS = "clips.json"

# Tries of one clip while the provider is busy, before the run stops: about twenty minutes of waiting
# (5, 10, 20, 40, 80, 160, then 300 s), since a Gemini voice's per-minute allowance is spent all the
# time over a run of hours, and a run that stops at night waits for the morning.
ATTEMPTS = 10
FIRST_WAIT = 5.0        # seconds before the second try; doubled each time up to LONGEST_WAIT
LONGEST_WAIT = 300.0


@dataclass(frozen=True)
class Wanted:
    """One thing a word says aloud: the record it belongs to and the words."""

    target: str     # "lexeme" or "example", as a bundle's clips.yaml names it
    text: str


@dataclass(frozen=True)
class Reader:
    """Who reads a vocabulary: one pair, one voice, in the locale it is sent."""

    provider_id: str
    family: str
    model: str
    voice: str | None
    locale: str
    checked: bool = False   # a voice that takes a direction, so may say more than its text: heard


def file_name(wanted: Wanted) -> str:
    """The file a text is kept in. A digest of the words, so an edited sentence is a new file."""
    kind = "headword" if wanted.target == "lexeme" else wanted.target
    return f"{kind}-{hashlib.sha256(wanted.text.encode('utf-8')).hexdigest()[:12]}.ogg"


def wanted_in(draft: dict[str, Any]) -> list[Wanted]:
    """The headword, then every example, senses in their order: what a starter word says aloud."""
    found = [Wanted("lexeme", draft["headword"])]
    for sense in sorted(draft.get("senses") or [], key=lambda one: one.get("order", 0)):
        for example in sense.get("examples") or []:
            if (example.get("text") or "").strip():
                found.append(Wanted("example", example["text"]))
    return found


def missing(wanted: Iterable[Wanted], held: list[dict[str, Any]], folder: Path,
            reader: Reader | None = None) -> list[Wanted]:
    """What is not recorded yet: no entry for its words, or an entry whose file is gone. Given a
    `reader` (`--replace`), also every text recorded by another pair or voice."""
    have = {(entry["target"], entry["text"]) for entry in held if (folder / entry["file"]).exists()
            and (reader is None or by(entry, reader))}
    seen: set[Wanted] = set()
    out = []
    for one in wanted:
        if (one.target, one.text) not in have and one not in seen:
            seen.add(one)
            out.append(one)
    return out


def by(entry: dict[str, Any], reader: Reader) -> bool:
    """Whether a `clips.json` entry was recorded by this reader. A voice the provider chose itself
    (`reader.voice` None) matches any voice of the same pair."""
    return (entry.get("providerId") == reader.family and entry.get("modelId") == reader.model
            and (reader.voice is None or entry.get("voice") == reader.voice))


def current(held: list[dict[str, Any]], wanted: Iterable[Wanted]) -> list[dict[str, Any]]:
    """The entries whose words the draft still says."""
    said = {(one.target, one.text) for one in wanted}
    return [entry for entry in held if (entry["target"], entry["text"]) in said]


def reader_for(candidates: Iterable[chain.Candidate], locale: str) -> Reader | None:
    """The first pair that speaks `locale`, with its first voice for it (`Provider.voice_options`,
    the one place accent is matched)."""
    for candidate in candidates:
        row, model = candidate.row, candidate.model
        if not row.speaks(model, locale):
            continue
        voices = row.voices_for(model, locale)
        return Reader(row.id, row.family.id, model, voices[0] if voices else None, locale,
                      checked=row.takes_direction(model))
    return None


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".", suffix=".part")
    with os.fdopen(handle, "wb") as out:
        out.write(data)
    os.chmod(temporary, 0o644)   # mkstemp's is owner-only
    os.replace(temporary, path)


def write_clips(folder: Path, entries: list[dict[str, Any]]) -> None:
    ordered = sorted(entries, key=lambda entry: (entry["target"] != "lexeme", entry["file"]))
    write_atomic(folder / CLIPS, (json.dumps(ordered, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def read_clips(folder: Path) -> list[dict[str, Any]]:
    path = folder / CLIPS
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def load_vocabularies(path: Path = VOCABULARIES) -> list[dict[str, Any]]:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    return config["vocabularies"]


def drafts(folder: Path) -> list[tuple[str, dict[str, Any]]]:
    """Each word's key and final draft, as `starter-bundle.ts` reads them."""
    found = []
    for path in sorted((folder / "compose").glob("*.json")):
        if path.name.endswith(".failed.json"):
            continue
        composed = json.loads(path.read_text(encoding="utf-8"))
        found.append((composed["word"]["key"], composed["draft"]))
    return found


def parse_chain(text: str) -> list[chain.Choice]:
    chosen: list[chain.Choice] = []
    for item in (part.strip() for part in text.split(",")):
        if item:
            provider, _, model = item.partition(":")
            chosen.append((provider, model) if model else provider)
    if not chosen:
        raise SystemExit("--chain names no provider, e.g. --chain vertex:Wavenet,vertex:Standard")
    return chosen


class Stop(Exception):
    """The run cannot go on: a refusal, or a provider that stayed busy through every try."""


def heard(text: str, reader: Reader, master: bytes, listen: hearing.Transcriber) -> dict[str, Any]:
    """What Whisper heard in one take, the words it said beyond its text and those it said as longer
    ones (both empty when right). A check
    that cannot run (a transcript in another script) says so and counts as right."""
    try:
        found = hearing.check(listen, master, reader.locale, text, "")
    except hearing.OtherScript as error:
        return {"heard": None, "added": [], "changed": [], "unchecked": str(error)}
    return {"heard": found.heard, "added": list(found.added), "changed": list(found.changed)}


def take(text: str, reader: Reader, catalogue: Providers, listen: hearing.Transcriber | None,
         wait: Callable[[float], None] = time.sleep) -> tuple[bytes, str | None, dict[str, Any] | None]:
    """One clip, compressed as the server stores it, and what was heard in it: by a voice that may say
    something else than its text, a take heard doing so is recorded once more, and the second kept."""
    master, mime, voice = say(text, reader, catalogue, wait)
    check = heard(text, reader, master, listen) if listen is not None else None
    if check and (check["added"] or check["changed"]):
        master, mime, voice = say(text, reader, catalogue, wait)
        again = heard(text, reader, master, listen)
        check = {**check, "retook": 1, "reheard": again["heard"], "readded": again["added"],
                 "rechanged": again["changed"]}
    data, _ = encode.compact(master, mime)
    return data, voice, check


def say(text: str, reader: Reader, catalogue: Providers,
        wait: Callable[[float], None] = time.sleep) -> tuple[bytes, str, str | None]:
    """One take's master, by this vocabulary's reader only, its type, and the voice that read it."""
    delay = FIRST_WAIT
    for attempt in range(1, ATTEMPTS + 1):
        try:
            spoken = speak(text, reader.locale, chosen=[(reader.provider_id, reader.model)], catalogue=catalogue,
                           voice=lambda provider, model, lang: reader.voice, caller="pronounce-word")
        except ProviderRefused as error:
            raise Stop(f"{reader.provider_id}/{reader.model} refused: {error}") from error
        except ChainExhausted as error:
            if attempt == ATTEMPTS:
                raise Stop(f"{reader.provider_id}/{reader.model} stayed unavailable after {ATTEMPTS} tries: "
                           f"{error.last}") from error
            wait(delay)
            delay = min(delay * 2, LONGEST_WAIT)
            continue
        return spoken.result.data, spoken.result.mime, spoken.result.voice
    raise AssertionError("unreachable")


def vocabulary_work(vocabulary: dict[str, Any], out: Path, replacing: Reader | None = None
                    ) -> tuple[str, list[tuple[Path, list[Wanted], list[Wanted]]]]:
    """The vocabulary's locale, and per word its folder, everything it says, and what is missing
    (with `replacing`, also what another reader recorded)."""
    locale = locales.with_region(vocabulary["language"], vocabulary.get("region"))
    folder = BUILDER / vocabulary["id"]
    words = []
    for key, draft in drafts(folder):
        word_folder = out / vocabulary["id"] / "audio" / key
        wanted = wanted_in(draft)
        words.append((word_folder, wanted, missing(wanted, read_clips(word_folder), word_folder, replacing)))
    return locale, words


def chosen_vocabularies(only: str) -> list[dict[str, Any]]:
    everything = load_vocabularies()
    if not only:
        return everything
    ids = [one.strip() for one in only.split(",") if one.strip()]
    unknown = [one for one in ids if not any(entry["id"] == one for entry in everything)]
    if unknown:
        raise SystemExit(f"unknown vocabulary: {', '.join(unknown)}")
    return [entry for entry in everything if entry["id"] in ids]


def command_plan(args: argparse.Namespace) -> int:
    catalogue = load_local()
    candidates = chain.resolve("audio", parse_chain(args.chain), catalogue)
    total_clips = total_chars = 0
    print(f"{'vocabulary':<8} {'locale':<7} {'reader':<38} {'missing':>8} {'chars':>8}")
    for vocabulary in chosen_vocabularies(args.only):
        locale = locales.with_region(vocabulary["language"], vocabulary.get("region"))
        reader = reader_for(candidates, locale)
        _, words = vocabulary_work(vocabulary, BUILDER, reader if args.replace else None)
        todo = [one for _, _, missing_ in words for one in missing_]
        chars = sum(len(one.text) for one in todo)
        total_clips += len(todo)
        total_chars += chars
        who = f"{reader.provider_id}/{reader.model} · {reader.voice}" if reader else "NO VOICE"
        print(f"{vocabulary['id']:<8} {locale:<7} {who:<38} {len(todo):>8} {chars:>8}")
    print(f"{'':<54} {total_clips:>8} {total_chars:>8}")
    return 0


def command_run(args: argparse.Namespace) -> int:
    catalogue = load_local()
    candidates = chain.resolve("audio", parse_chain(args.chain), catalogue)
    vocabularies = chosen_vocabularies(args.only)
    readers = {}
    for vocabulary in vocabularies:
        locale = locales.with_region(vocabulary["language"], vocabulary.get("region"))
        reader = reader_for(candidates, locale)
        if reader is None:
            raise SystemExit(f"Nothing in --chain speaks {locale} ({vocabulary['id']}); nothing was recorded.")
        readers[vocabulary["id"]] = reader

    for vocabulary in vocabularies:
        try:
            record_vocabulary(vocabulary, readers[vocabulary["id"]], catalogue, args.workers, args.replace)
        except Stop as error:
            print(f"Stopped: {error}\nRun the same command again to carry on.", file=sys.stderr)
            return 1
    return 0


def record_vocabulary(vocabulary: dict[str, Any], reader: Reader, catalogue: Providers, workers: int,
                      replace: bool = False) -> None:
    started = time.monotonic()
    locale, words = vocabulary_work(vocabulary, BUILDER, reader if replace else None)
    todo = [(folder, one) for folder, _, missing_ in words for one in missing_]
    print(f"{vocabulary['id']}: {len(todo)} to record in {locale} by {reader.provider_id}/{reader.model} "
          f"· {reader.voice}" + (", each take heard" if reader.checked else ""), flush=True)
    listen = ear.shared() if reader.checked and todo else None
    journal_path = BUILDER / vocabulary["id"] / "heard.jsonl"
    retook = kept_anyway = 0

    # Entries per word folder, written after each clip so an interrupted run keeps what it made.
    entries = {folder: current(read_clips(folder), wanted) for folder, wanted, _ in words}
    for folder, wanted, _ in words:
        if folder.exists() and entries[folder] != read_clips(folder):
            write_clips(folder, entries[folder])
    lock = threading.Lock()
    done = chars = size = 0

    def one(folder: Path, wanted: Wanted) -> None:
        nonlocal done, chars, size, retook, kept_anyway
        data, voice, check = take(wanted.text, reader, catalogue, listen)
        name = file_name(wanted)
        write_atomic(folder / name, data)
        entry = {"file": name, "target": wanted.target, "text": wanted.text, "lang": vocabulary["language"],
                 "emotion": None, "providerId": reader.family, "modelId": reader.model, "voice": voice}
        with lock:
            if check is not None:
                retook += int(bool(check.get("retook")))
                kept_anyway += int(bool(check.get("readded") or check.get("rechanged")))
                with journal_path.open("a", encoding="utf-8") as out:
                    out.write(json.dumps({"file": f"{folder.name}/{name}", "target": wanted.target,
                                          "text": wanted.text, "voice": voice, **check},
                                         ensure_ascii=False) + "\n")
            kept = [held for held in entries[folder] if (held["target"], held["text"]) != (wanted.target, wanted.text)]
            entries[folder] = kept + [entry]
            write_clips(folder, entries[folder])
            done += 1
            chars += len(wanted.text)
            size += len(data)
            if done % 100 == 0 or done == len(todo):
                print(f"  {done}/{len(todo)} · {chars:,} characters · {size / 1e6:.1f} MB", flush=True)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, folder, wanted) for folder, wanted in todo]
        try:
            for future in as_completed(futures):
                future.result()
        except Stop:
            for future in futures:
                future.cancel()
            raise
    removed = remove_orphans(words)
    print(f"{vocabulary['id']}: {done} recorded, {chars:,} characters, {size / 1e6:.1f} MB "
          f"in {time.monotonic() - started:.0f}s" + (f"; {removed} stale files removed" if removed else ""),
          flush=True)
    if listen is not None:
        print(f"{vocabulary['id']}: {retook} heard saying something else and recorded again, {kept_anyway} "
              f"of them kept doing so (\"readded\", \"rechanged\" in {journal_path.relative_to(ROOT)})", flush=True)


def remove_orphans(words: list[tuple[Path, list[Wanted], list[Wanted]]]) -> int:
    """Files no entry names: the recording of a text the draft no longer says."""
    removed = 0
    for folder, _, _ in words:
        if not folder.exists():
            continue
        named = {entry["file"] for entry in read_clips(folder)}
        for path in folder.glob("*.ogg"):
            if path.name not in named:
                path.unlink()
                removed += 1
    return removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, handler, text in (("plan", command_plan, "Say who would read each vocabulary and what is missing; "
                                                       "spends nothing"),
                                ("run", command_run, "Record what is missing")):
        command = sub.add_parser(name, help=text)
        command.add_argument("--chain", required=True,
                             help="The voices to choose from, in order, e.g. vertex:Wavenet,vertex:Standard")
        command.add_argument("--only", default="", help="Comma-separated vocabulary ids (default: all)")
        command.add_argument("--replace", action="store_true",
                             help="Count a text recorded by another pair or voice as missing, so the "
                                  "vocabulary moves to this reader")
        command.set_defaults(handler=handler)
        if name == "run":
            command.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
