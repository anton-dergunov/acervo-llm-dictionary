"""The meaning map's binding layer: the graph in, a stored map out, and its regions named later.

`acervo.meaning` knows how to draw a map and nothing about whose. This module reads the owner's
senses, keeps the embedding cache and the drawn map beside the database (`Settings.maps_path`), and
says on the wire what a missing vocabulary is called. A map is of one vocabulary, by id: two of one
language are two maps.

**A map is computed when it is asked for and its input has changed**, never on a timer. It is seconds
of work, and the job runner does one thing at a time, so a map queued behind an import's enrichment
would be an hour out of date. The one slow draw is the first, when every sense of a vocabulary is
embedded; after that only the senses whose words changed are. One lock per owner and vocabulary keeps
two devices from drawing the same map.

**Whose model reads the senses is `map_model`'s answer**: the server's own encoder, or a provider's. A
provider may stop partway, when its allowance is spent. Every batch is kept as it arrives, so nothing
is read twice, and the caller is told to `draw` the rest as a job, which waits as every job does. Until
then the device is given the last map drawn, or how far this one has got.

**Names come after, from a job**, because they are a model call: the map is stored with the words
nearest each region's centre as its labels and `names: "pending"`, and `map.name` fills the names in
when it runs. A name job for a layout that has since been replaced does nothing — the newer layout
asked for its own.
"""

from __future__ import annotations

import json
import os
import re
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from acervo import activity
from acervo.errors import ApiError
from acervo.meaning import artifact, names
from acervo.meaning.artifact import MapSense
from acervo.meaning.cache import EmbeddingCache
from acervo.meaning.encoder import Encoder, SentenceEncoder, load_pin
from acervo.meaning.text import TASK, digest, gloss_terms
from acervo.models import ChainExhausted, EmbedResult, ProviderError, chain, embeddings
from acervo.models import call as provider
from acervo.models.cooldown import retry_after_of
from acervo.repository import graph
from acervo.services import map_model
from acervo.services.models import PASSING, llm_json, load, refusal
from acervo.services.prompts import prompt_text
from acervo.settings import Settings

NAMES_PROMPT = "acervo_map_names"
# How many members of each region the naming call sees, most central first: enough to name a place,
# few enough that thirty-eight groups stay one request.
NAMED_FROM = 25

_encoder: Encoder | None = None
_encoder_lock = threading.Lock()
_locks: dict[tuple[str, str], threading.Lock] = {}
_locks_guard = threading.Lock()


class ProviderEncoder:
    """A provider's embedding model, asked through the chain like every other model call, so that the
    call log and Usage see it. The chain holds one pair: see `map_model` for why it never holds two."""

    def __init__(self, settings: Settings, choice: map_model.Choice) -> None:
        self._settings = settings
        self._pair = choice.pair

    @property
    def model(self) -> str:
        return embeddings.identity(self._pair[1], TASK)

    def encode(self, texts: list[str]) -> np.ndarray:
        def ask(candidate: chain.Candidate) -> EmbedResult:
            return provider.embed(texts, row=candidate.row, model=candidate.model, task=TASK)

        try:
            result = chain.walk("embed", [self._pair], load(self._settings), ask, chain.stamped, caller="map")
        except (ProviderError, ChainExhausted) as error:
            refused = refusal(error, "embed")
            # One model was asked, so its own "come back in 54 seconds" is when to come back — and a moment
            # later, because Google refused a request a third of a second after the time it had named.
            said = retry_after_of(error.last if isinstance(error, ChainExhausted) else error)
            refused.retry_after = None if said is None else said + 2
            raise refused from None
        return np.asarray(result.vectors, dtype=np.float32)


def encoder(settings: Settings, owner: str) -> Encoder:
    """What reads this owner's senses: the model they chose, or the one that draws where nobody has."""
    choice, _ = map_model.choose(settings, owner)
    if choice is None:
        raise ApiError(503, "map_unavailable",
                       "No provider here has a model for the map. Add one in Settings, under Providers.")
    return _own_encoder() if choice.provider is None else ProviderEncoder(settings, choice)


def _own_encoder() -> Encoder:
    global _encoder
    with _encoder_lock:
        if _encoder is None:
            _encoder = SentenceEncoder(load_pin())
        return _encoder


def use_encoder(replacement: Encoder | None) -> None:
    """Swap the server's own encoder — for tests, which must not load torch — or reset it with `None`."""
    global _encoder
    with _encoder_lock:
        _encoder = replacement


def _lock(owner: str, vocabulary: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault((owner, vocabulary), threading.Lock())


def owner_maps(settings: Settings, owner: str) -> Path:
    """The directory of one owner's drawn maps, which `services/accounts` removes with the account."""
    return Path(settings.maps_path) / "artifacts" / owner


def _map_path(settings: Settings, owner: str, vocabulary: str) -> Path:
    return owner_maps(settings, owner) / f"{vocabulary}.json"


def _cache(settings: Settings, model: str) -> EmbeddingCache:
    return EmbeddingCache(Path(settings.maps_path) / "embeddings" / re.sub(r"[^A-Za-z0-9._-]+", "-", model))


def _read(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(path: Path, body: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.part")
    partial.write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(partial, path)


def _vocabulary(owner: str, vocabulary_id: str) -> dict[str, Any]:
    for vocabulary in graph.owner_vocabularies(owner):
        if vocabulary["id"] == vocabulary_id:
            return vocabulary
    raise ApiError(404, "unknown_vocabulary", "That vocabulary is not one of yours, so there is no map of it.",
                   noted={"vocabulary": vocabulary_id})


def _senses(owner: str, vocabulary: str) -> list[MapSense]:
    return [
        MapSense(sense=row["sense"], lexeme=row["lexeme"], headword=row["headword"], pos=row["pos"] or "",
                 definition=row["definition"] or "", glosses=tuple(row["glosses"]))
        for row in graph.map_senses(owner, vocabulary)
    ]


def _embed(settings: Settings, model: Encoder, senses: list[MapSense], keys: list[str],
           before: Callable[[], None] | None = None,
           progress: Callable[[int, int], None] | None = None) -> np.ndarray:
    """Unit vectors for every sense, encoding only what the cache has not seen.

    A batch at a time, each stored before the next is asked for, so a model that stops answering costs
    only the batch it stopped at. `before` runs ahead of each batch, and `progress` says how many
    senses are read out of all of them, first with what was held already.
    """
    cache = _cache(settings, model.model)
    found = [cache.find(key) for key in keys]
    missing = [i for i, vector in enumerate(found) if vector is None]
    for start in range(0, len(missing), embeddings.BATCH):
        if progress:
            progress(len(keys) - len(missing) + start, len(keys))
        if before:
            before()
        batch = missing[start:start + embeddings.BATCH]
        for i, vector in zip(batch, model.encode([senses[i].text for i in batch]), strict=True):
            cache.store(keys[i], vector)
            found[i] = vector
    if not found:
        return np.zeros((0, 1), dtype=np.float32)
    matrix = np.stack([np.asarray(vector, dtype=np.float32) for vector in found])
    return matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-12)


def version(body: dict[str, Any]) -> str:
    """What a device holds, as far as currency goes: the layout's fingerprint **and** whether its
    regions are named. Naming changes the map without changing the layout, so a device asking about
    the fingerprint alone would be told its unnamed map was current and never see the names."""
    return f"{body['fingerprint']}.{body.get('names', 'none')}"


def _answer(body: dict[str, Any], have: str | None) -> dict[str, Any]:
    if have and have == version(body):
        return {"current": True, "version": version(body)}
    return {**body, "version": version(body)}


def _names_pending(body: dict[str, Any]) -> str | None:
    return "name" if body.get("names") == "pending" else None


def _draw(settings: Settings, owner: str, vocabulary: dict[str, Any], model: Encoder,
          before: Callable[[], None] | None = None,
          progress: Callable[[int, int], None] | None = None) -> tuple[dict[str, Any], bool]:
    """This vocabulary's map as its words stand, and whether it had to be drawn. Raises what the model
    refused with; the senses it had read by then are kept."""
    senses = _senses(owner, vocabulary["id"])
    keys = [digest(model.model, sense.text) for sense in senses]
    wanted = artifact.fingerprint(model.model, [(sense.sense, key) for sense, key in zip(senses, keys)])
    path = _map_path(settings, owner, vocabulary["id"])
    stored = _read(path)
    if stored and stored.get("fingerprint") == wanted:
        return stored, False
    with _lock(owner, vocabulary["id"]):
        stored = _read(path)
        if stored and stored.get("fingerprint") == wanted:
            return stored, False
        vectors = _embed(settings, model, senses, keys, before, progress)
        previous = {p["sense"]: (p["x"], p["y"]) for p in stored["points"]} if stored else None
        body = artifact.build(senses, vectors, previous=previous,
                              warm=bool(stored) and stored.get("model") == model.model,
                              definition_lang=vocabulary.get("definitionLang") or vocabulary["language"])
        body.update(language=vocabulary["language"], model=model.model, fingerprint=wanted,
                    names="pending" if body["regions"] else "none")
        _write(path, body)
    return body, True


def current_map(settings: Settings, owner: str, vocabulary_id: str, *, have: str | None = None,
                waiting_for: str | None = None) -> tuple[dict[str, Any], str | None]:
    """What a device asking for this map is told, and the job it leaves to do: `name` the regions of a
    map this call drew, `draw` the rest of one the model stopped partway through, or None.

    `have` is the `version` a device already holds; when it is still current the answer says so and
    carries nothing else. `waiting_for` is the model an open drawing job is waiting on: that model is
    not asked again here, or every opening of the map would spend the allowance the job waits for.

    With no map to show yet the answer is `{"drawing": true, "read", "senses"}`. A model that refused for
    good is an error only then; with an earlier map on the server that one is shown, and the activity
    log says why it is not newer.
    """
    vocabulary = _vocabulary(owner, vocabulary_id)
    read = [0, 0]

    def progress(done: int, of: int) -> None:
        read[:] = done, of

    def not_now() -> None:
        raise ApiError(503, "llm_rate_limited", "This map is waiting for its model.")

    path = _map_path(settings, owner, vocabulary_id)
    asked_already = False
    try:
        model = encoder(settings, owner)
        asked_already = model.model == waiting_for
        body, drawn = _draw(settings, owner, vocabulary, model, not_now if asked_already else None, progress)
    except ApiError as refused:
        passing = refused.code in PASSING
        stored = _read(path)
        if stored is None and not passing:
            raise
        if not asked_already:
            activity.note("map not drawn", failed=not passing, vocabulary=vocabulary_id, error=refused.code,
                          message=refused.message, read=read[0], senses=read[1], shown="earlier" if stored else "none",
                          **(refused.noted or {}))
        follow = "draw" if passing else None
        if stored is None:
            return {"drawing": True, "read": read[0], "senses": read[1]}, follow
        return _answer(stored, have), follow
    return _answer(body, have), _names_pending(body) if drawn else None


def draw(settings: Settings, owner: str, vocabulary_id: str, before: Callable[[], None],
         progress: Callable[[int, int], None]) -> tuple[bool, str | None]:
    """Draw a map to its end, for the job that waits out an allowance: whether it drew one, with its
    fingerprint when the regions still need names. A refusal is the job's to rest on."""
    body, drawn = _draw(settings, owner, _vocabulary(owner, vocabulary_id), encoder(settings, owner), before, progress)
    return drawn, body["fingerprint"] if drawn and _names_pending(body) else None


def model_name(settings: Settings, owner: str) -> str | None:
    """What a drawing job is said to wait on, so that a model chosen since is asked at once."""
    try:
        return encoder(settings, owner).model
    except ApiError:
        return None


def _members(stored: dict[str, Any], owner: str, vocabulary: str, gloss_lang: str | None) -> dict[str, list[str]]:
    """Each region's senses as `headword — gloss`, most central first."""
    rows = {row["sense"]: row for row in graph.map_senses(owner, vocabulary)}

    def line(sense: str) -> str | None:
        row = rows.get(sense)
        if row is None:
            return None
        preferred = [g for g in row["glosses"] if g.get("lang") == gloss_lang] or row["glosses"]
        gloss = "; ".join(gloss_terms(preferred[:1])) or row["definition"]
        return f"{row['headword']} — {gloss}"

    out: dict[str, list[str]] = {}
    for region in stored["regions"]:
        key = "r" if region["level"] == "region" else "h"
        inside = [p for p in stored["points"] if p[key] == region["index"]]
        inside.sort(key=lambda p: -p["rank"])
        out[region["id"]] = [text for text in (line(p["sense"]) for p in inside[:NAMED_FROM]) if text]
    return out


def name_regions(settings: Settings, owner: str, vocabulary_id: str, wanted: str) -> str:
    """Ask a model to name the regions of the map drawn with fingerprint `wanted`.

    Returns `stale` when that map has been replaced, `nothing` when it has no regions, and `named`.
    The owner's standing rules are not appended: like resolve, this only labels, and a rule about how
    notes are written has no business deciding what a region is called.
    """
    path = _map_path(settings, owner, vocabulary_id)
    stored = _read(path)
    if not stored or stored.get("fingerprint") != wanted:
        return "stale"
    if not stored.get("regions"):
        return "nothing"
    vocabulary = _vocabulary(owner, vocabulary_id)
    definition_lang = vocabulary.get("definitionLang") or vocabulary["language"]
    named_in = next((v.get("displayName") for v in graph.owner_vocabularies(owner)
                     if v["language"] == definition_lang and v.get("displayName")), definition_lang)
    members = _members(stored, owner, vocabulary_id, (vocabulary.get("glossLangs") or [None])[0])
    user = f"Write every name in {named_in}.\n\n{names.groups(stored['regions'], members)}"
    reply, _ = llm_json(settings, owner, prompt_text(settings.prompts_path, NAMES_PROMPT), user,
                        caller="map_names")
    named = names.parse_reply(reply, [region["id"] for region in stored["regions"]])
    with _lock(owner, vocabulary_id):
        current = _read(path)
        if not current or current.get("fingerprint") != wanted:
            return "stale"
        for region in current["regions"]:
            if region["id"] in named:
                region["labels"]["name"] = named[region["id"]]
        current["names"] = "ready" if named else "none"
        _write(path, current)
    return "named"


def give_up_naming(settings: Settings, owner: str, vocabulary: str, wanted: str) -> None:
    """A naming that failed for good leaves the map with its central words, and says so, so a device
    stops waiting for names that are not coming."""
    path = _map_path(settings, owner, vocabulary)
    with _lock(owner, vocabulary):
        current = _read(path)
        if current and current.get("fingerprint") == wanted and current.get("names") == "pending":
            current["names"] = "none"
            _write(path, current)


def stored_map(settings: Settings, owner: str, vocabulary: str) -> dict[str, Any] | None:
    """The map as last drawn, without drawing — for `admin map show`."""
    return _read(_map_path(settings, owner, vocabulary))


def vectors(settings: Settings, owner: str, vocabulary: str) -> list[dict[str, Any]]:
    """Every sense with its text and vector, for the discovery experiment (`admin map export`)."""
    _vocabulary(owner, vocabulary)
    senses = _senses(owner, vocabulary)
    model = encoder(settings, owner)
    keys = [digest(model.model, sense.text) for sense in senses]
    matrix = _embed(settings, model, senses, keys)
    return [
        {"sense": sense.sense, "lexeme": sense.lexeme, "text": sense.text, "model": model.model,
         "vector": [round(float(v), 6) for v in row]}
        for sense, row in zip(senses, matrix)
    ]
