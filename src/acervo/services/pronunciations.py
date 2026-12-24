"""Acervo's binding to pronunciation: the graph and settings in, a clip on disk and a row out.

The other half of the split `acervo.pronunciation` makes, exactly as `services/images.py` is for
pictures. That package knows what to say and how to ask for it; this module knows whose word it is,
which chain reads it, where the file goes and what Acervo's API calls a failure.

**A clip is written by the server, file and row together**, for the reason a picture is: nobody else
holds both. The file lands first, under a name that changes with every recording, and the row second
through `graph.merge_graph` — the same write every phone makes. So a device that cached the previous
recording by its reference simply misses the new one and fetches it, and the previous file is removed
only once the row naming its successor has landed.

Every operation is read (transaction) → model call (**no** transaction) → write (transaction).

A selection is the one thing said and not kept: it names no record, so there is no row to put it in
and nothing to make stale. It is spoken and returned, and the call log is its only trace.
"""

from __future__ import annotations

import hashlib
import os
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from acervo import hearing
from acervo.domain.ids import is_language, now_instant
from acervo.errors import ApiError
from acervo.models import ChainExhausted, ProviderError, journal, locales
from acervo.models.providers import Voice
from acervo.pronunciation import encode, speak as speaking
from acervo.pronunciation.ids import pronunciation_id
from acervo.pronunciation.targets import COLLECTION, Target, current, target_in
from acervo.pronunciation import takes as take_store
from acervo.repository import graph, pronunciation_settings
from acervo.repository.pronunciation_settings import ORDERS, SWITCHES, USES
from acervo.services import media as media_files
from acervo.services.models import PASSING, chain_for, refusal, speech_chain
from acervo.services.prompts import prompt_text
from acervo.settings import Settings
from acervo.services.providers import load as load_providers

STYLE_PROMPT = "acervo_pronounce_style"
# What an instruction-taking voice is told when there is no emotion to give but there is an accent:
# a headword, a definition, a selection. Without an accent nothing is sent, as before.
ACCENT_PROMPT = "acervo_pronounce_accent"

# A loop take is framed differently from an example, and it has to be. What arrives in `direction`
# there is not an adjective written on a record — it is the generator's whole director note for this
# repetition, pace and pitch included ("Speak warmly, as if teaching someone, but clearly, slightly
# briskly, with a slightly brighter pitch."). Dropping that into `acervo_pronounce_style`'s
# `sounding {emotion}` slot produced a sentence that was not one, and the template's own "Keep a
# natural pace" then cancelled the one clause that made a word's three takes differ. This template
# relays the note and says nothing about pace, and nothing about how many repetitions there are —
# that is the generator's business, not ours.
TAKE_PROMPT = "acervo_pronounce_take"

# Route segment → target kind. The route is addressed by the record being read.
ROUTE_KINDS = {plural: kind for kind, plural in COLLECTION.items()}

# The two orders, named here for the chains they are. The orders themselves are named for their
# *capability* — a clear even voice, and one that takes a direction — and which of them reads each of
# the three uses is the owner's answer in `pronunciation_settings.delivery`.
CHAINS = {"plain": "audioPlain", "expressive": "audioExpressive"}

# How long a pair may stay silent before the next is asked beside it. Measured on 2026-09-15 against
# Cloud TTS: WaveNet and Standard answered a word in 0.3–1.2 s, a Gemini voice a sentence in 2–3 s.
# Somebody pressed a button and is waiting, so both are set just above the healthy tail. Keyed by
# *order* rather than by use, because it is a fact about how fast that chain answers.
HEDGE = {"plain": 3.0, "expressive": 8.0}

# A take is one line of a loop. Nobody is watching it arrive — the job polls an operation — so the
# bound is on how long one line may take, not on how long a person will wait.
TAKE_LIMIT = 500
TAKES = 8
# How many times a wrong take is asked for again: once of the next directed voice, once with the accent
# alone, which put 54 of 58 wrong lines right (`experiments/said-otherwise/`, "Retakes").
RETAKES = 2

# A selection is read aloud from the page, not stored; this bounds what one press can cost.
UTTERANCE_LIMIT = 2000
CLIP_LIMIT = 4 * 1024 * 1024


# ── settings ────────────────────────────────────────────────────────────────


def settings_view(settings: Settings, owner: str) -> dict[str, Any]:
    """What the owner chose, every voice each model in each order offers, and who actually reads in
    each order — per locale heard: `es-AR` and `es-ES` where two vocabularies are two varieties.

    The voice lists travel with the settings for `images.settings_view`'s reason: the selects are
    meaningless without them, and one round trip cannot show a half-loaded screen. `readers` is the
    walk itself — first voice, then backups — computed here by the rule the recording follows, so
    the page never restates that rule and cannot drift from it.
    """
    catalogue = load_providers(settings)
    chosen = pronunciation_settings.settings(owner)
    vocabularies = graph.owner_vocabularies(owner)
    languages = list(dict.fromkeys(
        _locale_in(vocabularies, vocabulary["language"], vocabulary["id"]) for vocabulary in vocabularies))
    # What a loop's guide says its lines in: each vocabulary's first gloss language, as a render
    # asks for its translations. The guide voice is chosen per one of these.
    guide_languages = list(dict.fromkeys(
        _locale_in(vocabularies, (vocabulary.get("glossLangs") or ["en"])[0]) for vocabulary in vocabularies))
    offered = list(dict.fromkeys([*languages, *guide_languages]))
    orders: dict[str, list[dict[str, Any]]] = {}
    for reading in CHAINS:
        entries = []
        for candidate in _pairs(settings, owner, reading, catalogue):
            row, model = candidate
            entries.append({
                "provider": row.id,
                "providerLabel": row.label,
                "model": model,
                "available": row.available,
                "style": "instruction" if row.takes_direction(model) else "none",
                "voices": {
                    language: [_option(voice, match) for voice, match in row.voice_options(model, language)]
                    for language in offered if row.speaks(model, language)
                },
            })
        orders[reading] = entries
    guide = chosen.for_guide()
    return {
        **chosen, "languages": languages, "guideLanguages": guide_languages,
        "orders": orders,
        "readers": {order: {language: _walk(settings, owner, order, language, chosen, catalogue)
                            for language in languages} for order in CHAINS},
        "guideReaders": {order: {language: _walk(settings, owner, order, language, guide, catalogue)
                                 for language in guide_languages} for order in CHAINS},
    }


def _option(voice: Voice, match: str) -> dict[str, Any]:
    return {"name": voice.name, "label": voice.label, "locale": voice.locale, "gender": voice.gender,
            "note": voice.note, "match": match}


def _walk(settings: Settings, owner: str, order: str, language: str, preferences,
          catalogue) -> list[dict[str, Any]]:
    """Who reads `language` in `order`, first voice first, each with the voice it would be asked
    for. The order's own walk: the expressive order is not replaced by the plain one here, so a
    page can say that nothing in it takes a direction rather than show the clear voices instead."""
    found = []
    for provider_id, model in _ordered(_order_speakers(settings, owner, order, language, catalogue),
                                       preferences, order, language):
        row = catalogue.find(provider_id)
        asked, _ = speaking.asked_of(row, model, language, None, preferences.reader(order))
        options = row.voice_options(model, language)
        option = next((pair for pair in options if pair[0].name == asked), options[0] if options else None)
        found.append({
            "provider": row.id, "providerLabel": row.label, "model": model,
            "voice": _option(*option) if option else None,
        })
    return found


def _order_speakers(settings: Settings, owner: str, order: str, language: str, catalogue) -> list[tuple[str, str]]:
    """The pairs of `order` that would be asked for `language`, in Providers order."""
    pairs = [candidate.named for candidate in speaking.speakers(order_of(settings, owner, order), catalogue, language)]
    if order == "expressive":
        pairs = [pair for pair in pairs if catalogue.find(pair[0]).takes_direction(pair[1])]
    return pairs


def _ordered(pairs: list[tuple[str, str]], preferences, order: str, language: str) -> list[tuple[str, str]]:
    """`pairs` with the one chosen to read `language` first moved to the front. A choice naming a
    pair the order no longer holds is ignored rather than refused: the order is the owner's too."""
    first = preferences.first_for(order, language)
    if not first or first not in pairs:
        return pairs
    return [first, *(pair for pair in pairs if pair != first)]


def _locale_in(vocabularies: list[dict[str, Any]], language: str, vocabulary_id: str | None = None) -> str:
    """The locale `language` is heard in.

    The variety of the vocabulary it is read for, when that vocabulary is in this language — two
    Spanish vocabularies may be Argentine and Mexican, and each word is heard in its own. Otherwise,
    for text with no vocabulary of its own in this language (a definition written in another of the
    owner's languages, a loop's guide line), the variety of the first vocabulary in it that has one; else the
    bare language.
    """
    own = next((one for one in vocabularies
                if vocabulary_id and one["id"] == vocabulary_id and one["language"] == language), None)
    if own is not None:
        return locales.with_region(language, own["region"]) if own.get("region") else language
    for vocabulary in vocabularies:
        if vocabulary["language"] == language and vocabulary.get("region"):
            return locales.with_region(language, vocabulary["region"])
    return language


def spoken_locale(owner: str, language: str, vocabulary_id: str | None = None) -> str:
    """The locale this owner hears `language` in — `es-AR` once Spanish is set to Argentina — for a
    word, a sentence, a story or a loop of the vocabulary `vocabulary_id` when one is named. A language
    already carrying a region is kept as it is."""
    if locales.parse(language).region:
        return language
    return _locale_in(graph.owner_vocabularies(owner), language, vocabulary_id)


def directed(settings: Settings, language: str, style: str | None) -> str | None:
    """The direction to send: the one given, else the accent alone when one was chosen, else none.

    A direction reaches only a voice that takes one (`speak.asked_of`), so a voice made for a locale
    is never sent this: its accent is the locale it was made for.
    """
    if style or not speaking.accented(language):
        return style
    return speaking.direction(prompt_text(Path(settings.prompts_path), ACCENT_PROMPT), "", language)


def _pairs(settings: Settings, owner: str, order: str, catalogue) -> list[tuple[Any, str]]:
    """Every pair that may read an order, credentialed or not, so a voice can be chosen before a key
    is set. For the expressive order that is only the pairs that take a direction (`readers`)."""
    found = []
    for choice in order_of(settings, owner, order) or [
        (row.id, model) for row in catalogue.serving("audio") for model in row.models_for("audio")
    ]:
        identifier, model = (choice, None) if isinstance(choice, str) else choice
        row = catalogue.find(identifier)
        for one in ([model] if model else row.models_for("audio")):
            if order == "expressive" and not row.takes_direction(one):
                continue
            found.append((row, one))
    return found


def apply_settings(settings: Settings, owner: str, body: dict[str, Any]) -> dict[str, Any]:
    """Validate a submitted document, store it, and answer with the whole readout."""
    changes: dict[str, Any] = {}
    if "pregenerate" in body:
        submitted = body["pregenerate"]
        if not isinstance(submitted, dict) or any(
            name not in SWITCHES or not isinstance(value, bool) for name, value in submitted.items()
        ):
            raise ApiError(
                400, "invalid_input",
                f"Recording in advance takes true or false for {', '.join(SWITCHES)}.",
            )
        changes["pregenerate"] = submitted
    if "delivery" in body:
        submitted = body["delivery"]
        if not isinstance(submitted, dict) or any(
            use not in USES or order not in ORDERS for use, order in submitted.items()
        ):
            raise ApiError(
                400, "invalid_input",
                f"Delivery takes {' or '.join(ORDERS)} for {', '.join(USES)}.",
            )
        changes["delivery"] = submitted
    if "voices" in body:
        changes["voices"] = _voices(settings, body["voices"])
    if "guideVoices" in body:
        changes["guide_voices"] = _voices(settings, body["guideVoices"])
    if "first" in body:
        changes["first"] = _firsts(settings, body["first"])
    if "guideFirst" in body:
        changes["guide_first"] = _firsts(settings, body["guideFirst"])
    pronunciation_settings.save(owner, **changes)
    return settings_view(settings, owner)


def _voices(settings: Settings, submitted: Any) -> dict[str, dict[str, dict[str, str]]]:
    """A voice document held to the catalogue: every provider, model and voice must exist."""
    if not isinstance(submitted, dict):
        raise ApiError(400, "invalid_input", "Voices must be {provider: {model: {language: voice}}}.")
    catalogue = load_providers(settings)
    kept: dict[str, dict[str, dict[str, str]]] = {}
    for provider_id, models in submitted.items():
        try:
            row = catalogue.find(str(provider_id))
        except KeyError:
            raise ApiError(400, "unknown_provider", f"This server has no provider called {provider_id}.") from None
        if not row.serves("audio") or not isinstance(models, dict):
            raise ApiError(400, "unsupported_kind", f"{row.label} does not speak.")
        for model, languages in models.items():
            if model not in row.models_for("audio") or not isinstance(languages, dict):
                raise ApiError(400, "unknown_model", f"{row.label} does not offer {model} for speech.")
            for language, voice in languages.items():
                if voice in (None, ""):
                    continue
                offered = row.voices_for(model, str(language))
                if not is_language(str(language)) or (offered and voice not in offered):
                    raise ApiError(400, "unknown_voice", f"{model} has no voice {voice!r} for {language}.")
                kept.setdefault(row.id, {}).setdefault(model, {})[str(language)] = str(voice)
    return kept


def _firsts(settings: Settings, submitted: Any) -> dict[str, dict[str, list[str]]]:
    """Which pair reads each language first, held to the catalogue. An empty value lets go."""
    if not isinstance(submitted, dict):
        raise ApiError(400, "invalid_input", "First voices must be {order: {language: [provider, model]}}.")
    catalogue = load_providers(settings)
    kept: dict[str, dict[str, list[str]]] = {}
    for order, languages in submitted.items():
        if order not in ORDERS or not isinstance(languages, dict):
            raise ApiError(400, "invalid_input", f"First voices are chosen per {' or '.join(ORDERS)} order.")
        for language, pair in languages.items():
            if pair in (None, "", []):
                continue
            if not is_language(str(language)) or not isinstance(pair, list) or len(pair) != 2:
                raise ApiError(400, "invalid_input", "A first voice is a language and a [provider, model] pair.")
            provider_id, model = str(pair[0]), str(pair[1])
            try:
                row = catalogue.find(provider_id)
            except KeyError:
                raise ApiError(400, "unknown_provider", f"This server has no provider called {provider_id}.") from None
            if not row.serves("audio") or model not in row.models_for("audio"):
                raise ApiError(400, "unknown_model", f"{row.label} does not offer {model} for speech.")
            if order == "expressive" and not row.takes_direction(model):
                raise ApiError(400, "undirected_voice",
                               f"{row.label} · {model} cannot take a direction, so it cannot be the expressive voice.")
            kept.setdefault(order, {})[str(language)] = [row.id, model]
    return kept


# ── saying a record ─────────────────────────────────────────────────────────


def pronounce(settings: Settings, owner: str, device: str, route_kind: str, target_id: str,
              again: bool = False) -> dict[str, Any]:
    """The clip for one spoken field: the stored one while it is current, otherwise a new recording.

    `again` records it anew even when the stored clip is current — "Record again" after hearing a bad
    one. The row is rewritten at its derived id, so there is still exactly one clip per field.
    """
    started = time.monotonic()
    target, records = _target(owner, route_kind, target_id)
    clip_id = pronunciation_id(target.kind, target.id)
    existing = next((row for row in records.get("pronunciations", []) if row["id"] == clip_id), None)
    caller = speaking.CALLERS[target.use]
    log = _logger(caller, target)

    if not again and current(existing, target):
        log(started, source="reused", clip=existing, result="stored")
        return existing  # type: ignore[return-value]
    source = "again" if again else ("stale" if existing and not existing.get("deleted") else "generated")

    preferences = pronunciation_settings.settings(owner)
    # Which order reads this is the owner's answer, per use. Choosing the directed order *is* asking
    # for emotion — there is no second switch, which is why turning emotion off no longer leaves the
    # expensive voice reading every sentence.
    order = preferences.order_for(target.use)
    locale = spoken_locale(owner, target.language, target.vocabulary_id)
    emotional = None
    if target.kind == "example" and target.emotion and order == "expressive":
        emotional = speaking.direction(
            prompt_text(Path(settings.prompts_path), STYLE_PROMPT), target.emotion, locale
        )
    style = directed(settings, locale, emotional)
    spoken = _speak(
        settings, owner, target.text, locale, order, style, caller,
        lambda error, **noted: log(started, source=source, result=error, failed=True, **noted),
        preferences=preferences,
    )
    result = spoken.result
    # The provider answered with a master; what is kept is Opus. An answer that was already
    # compressed passes through untouched — see `pronunciation/encode.py`.
    kept, mime = encode.compact(result.data, result.mime)
    return _store(
        settings, owner, device, target, existing, clip_id, kept, mime,
        provider_id=result.answer.provider_id, model_id=result.answer.model, voice=result.voice,
        # The emotion only when it was what was sent: an accent alone is a direction too.
        emotion=target.emotion if speaking.carried(spoken.direction, emotional) else None,
        on_logged=lambda clip, outcome: log(
            started, source=source, clip=clip, result=outcome, failed=outcome != "stored",
            bytes=len(kept), answered=f"{result.mime}:{len(result.data)}",
            attempts=len(result.answer.attempts), passed_over=_passed(result.answer),
            warnings="; ".join(result.answer.warnings), style="yes" if spoken.direction else ("dropped" if style else "no"),
        ),
    )


def utterance(settings: Settings, owner: str, text: str, language: str,
              vocabulary_id: str | None = None) -> tuple[bytes, str, dict[str, str]]:
    """Say a selection, in the variety of the vocabulary it was selected in. Nothing is stored; the
    answer is the audio and who said it."""
    started = time.monotonic()
    words = (text or "").strip()
    if not words or len(words) > UTTERANCE_LIMIT:
        raise ApiError(400, "invalid_input", f"Select between 1 and {UTTERANCE_LIMIT} characters to listen to.")
    if not is_language(language or ""):
        raise ApiError(400, "invalid_input", "language must be a BCP-47 language tag.")

    def failed(error: str, **noted: Any) -> None:
        journal.outcome("pronounce-selection", True, lang=language, chars=len(words), text=words,
                        result=error, seconds=time.monotonic() - started, **noted)

    order = pronunciation_settings.settings(owner).order_for("words")
    locale = spoken_locale(owner, language, vocabulary_id)
    spoken = _speak(settings, owner, words, locale, order, directed(settings, locale, None),
                    "pronounce-selection", failed)
    # Compressed like a stored clip, though nothing is stored: this one is downloaded before it can
    # be heard, and a master is four times the wait on a phone for audio that lives one playback.
    result = spoken.result
    audio, mime = encode.compact(result.data, result.mime)
    journal.outcome(
        "pronounce-selection", lang=locale, chars=len(words), text=words,
        pair=f"{result.answer.provider_id}:{result.answer.model}", voice=result.voice,
        bytes=len(audio), answered=f"{result.mime}:{len(result.data)}", mime=mime, result="spoken",
        seconds=time.monotonic() - started,
    )
    return audio, mime, {
        "provider": result.answer.provider_id, "model": result.answer.model, "voice": result.voice or "",
    }


def preview(settings: Settings, owner: str, body: dict[str, Any]) -> tuple[bytes, str, dict[str, str]]:
    """One voice reading `text`, so it can be heard before it is chosen.

    The page chooses the text — something of the owner's own, from the replica, and with it the
    example's `emotion` — so a sample it keeps is kept under the words it says. Read in exactly the
    voice asked for — the pair is pinned, so nothing falls through to a backup and what is heard is
    what was pressed — in the locale the page names, with the emotion for the expressive order. Nothing
    is stored, as for a selection; the call log is its only trace.
    """
    started = time.monotonic()
    order, language = str(body.get("order") or ""), str(body.get("language") or "")
    provider_id, model = str(body.get("provider") or ""), str(body.get("model") or "")
    voice = str(body.get("voice") or "") or None
    words = str(body.get("text") or "").strip()
    emotion = str(body.get("emotion") or "").strip() or None
    if not words or len(words) > TAKE_LIMIT or (emotion and len(emotion) > 300):
        raise ApiError(400, "invalid_input", f"A sample is between 1 and {TAKE_LIMIT} characters.")
    if order not in ORDERS:
        raise ApiError(400, "invalid_input", f"order is {' or '.join(ORDERS)}.")
    if not is_language(language):
        raise ApiError(400, "invalid_input", "language must be a BCP-47 language tag.")
    catalogue = load_providers(settings)
    try:
        row = catalogue.find(provider_id)
    except KeyError:
        raise ApiError(400, "unknown_provider", f"This server has no provider called {provider_id}.") from None
    if not row.serves("audio") or model not in row.models_for("audio"):
        raise ApiError(400, "unknown_model", f"{row.label} does not offer {model} for speech.")
    offered = row.voices_for(model, language)
    if voice and offered and voice not in offered:
        raise ApiError(400, "unknown_voice", f"{model} has no voice {voice!r} for {language}.")

    def failed(error: str, **noted: Any) -> None:
        journal.outcome(speaking.CALLERS["preview"], True, lang=language, order=order,
                        pair=f"{provider_id}:{model}", voice=voice, result=error,
                        seconds=time.monotonic() - started, **noted)

    style = None
    if order == "expressive" and emotion:
        style = speaking.direction(prompt_text(Path(settings.prompts_path), STYLE_PROMPT), emotion, language)
    spoken = _speak(settings, owner, words, language, order, directed(settings, language, style),
                    speaking.CALLERS["preview"], failed, pinned=(row.id, model, voice))
    result = spoken.result
    audio, mime = encode.compact(result.data, result.mime)
    journal.outcome(
        speaking.CALLERS["preview"], lang=language, order=order, chars=len(words), text=words,
        pair=f"{result.answer.provider_id}:{result.answer.model}", voice=result.voice,
        style="sent" if spoken.direction else "none", bytes=len(audio), mime=mime, result="spoken",
        seconds=time.monotonic() - started,
    )
    return audio, mime, {
        "provider": result.answer.provider_id, "model": result.answer.model, "voice": result.voice or "",
    }


def take(settings: Settings, owner: str, body: dict[str, Any],
         loop_id: str | None = None) -> tuple[bytes, str, dict[str, str]]:
    """One line of a loop, as the **master**, cached by what it is a recording of.

    Not `utterance`, and the difference is the whole point. A selection is downloaded before it can
    be heard, so it is compressed; a take is about to be time-stretched, pitch-shifted and mixed into
    a track that is itself encoded, so it wants the master and the only lossy generation in a loop is
    the final MP3.

    Not a plain-or-directed choice made by the caller, either. This reads the owner's **loop**
    delivery setting and reports whether the direction was honoured — and **a dropped direction is a
    useful answer, not a failure**. LexiBeat falls back to its own pitch and speed variation, so a
    deployment with no instruction-following voice still gets loops, with three distinguishable takes
    and no emotion. That requirement is met by this contract rather than by a branch on either side.
    **A directed voice that is only out of allowance, busy or unreachable is not a dropped
    direction**: the route answers that refusal (`llm_rate_limited` and its two siblings), and the
    caller waits and asks again (`deploy/acervo/lexibeat/serve.py`), so the line keeps its voice.

    `loop_id` is the loop the render token was minted for, and its vocabulary's variety is what the
    line is heard in. A session names none, and a loop deleted mid-render has none; either is read as
    text of no vocabulary (`_locale_in`). The generator names a language and never learns of varieties.

    A stored pronunciation is deliberately not read through. A plain headword take has the same text,
    language, model and voice as the clip the article already holds — but that clip is Opus at about
    51 kbps, compressed for a phone, and stretching it would put a second lossy generation in front
    of the master. It would save one call per word in the plain case and none in the directed case.

    **A new take that was sent a direction is listened to before it is kept** (`acervo.hearing`), and
    recorded again, by the next directed voice in the order, up to `RETAKES` times, while it speaks part
    of that direction, goes on in words of its own or does not say its text, the last time with the
    accent alone — faults the owner cannot fix, since a loop line has no "Record again". The first right
    take is kept, else the closest; a cached take was checked when it was recorded. Only here: a word is waited on, and two seconds of Whisper on the NAS is too much for that.
    """
    started = time.monotonic()
    words = str(body.get("text") or "").strip()
    language = str(body.get("language") or "")
    direction_text = (str(body.get("direction")) if body.get("direction") is not None else "").strip()
    if not words or len(words) > TAKE_LIMIT:
        raise ApiError(400, "invalid_input", f"A take is between 1 and {TAKE_LIMIT} characters.")
    if not is_language(language):
        raise ApiError(400, "invalid_input", "language must be a BCP-47 language tag.")
    try:
        index = int(body.get("take") or 0)
    except (TypeError, ValueError):
        index = -1
    if not 0 <= index < TAKES:
        raise ApiError(400, "invalid_input", f"take must be between 0 and {TAKES - 1}.")

    preferences = pronunciation_settings.settings(owner)
    # A loop's guide lines — translations, remarks, announcements — in the owner's guide voice where
    # one is chosen. The voice is in the cache key, so the two voices never share a take.
    role = str(body.get("role") or "native")
    if role not in ("native", "guide"):
        raise ApiError(400, "invalid_input", "role is native or guide.")
    if role == "guide":
        preferences = preferences.for_guide()
    order = preferences.order_for("loops")
    # The line is heard in the variety of the loop's vocabulary, and a guide line in English in that of
    # the owner's English one, where there is one. Everything below speaks and keys on this.
    loop = graph.owned_records(owner, "loops", [loop_id]).get(loop_id) if loop_id else None
    language = spoken_locale(owner, language, loop["vocabularyId"] if loop else None)
    style = None
    if direction_text and order == "expressive":
        style = speaking.direction(
            prompt_text(Path(settings.prompts_path), TAKE_PROMPT), direction_text, language
        )
    style = directed(settings, language, style)

    def log(**extra: Any) -> None:
        journal.outcome(
            speaking.CALLERS["loops"], extra.pop("failed", False), lang=language, chars=len(words),
            text=words, emotion=direction_text or None, take=index, order=order,
            seconds=time.monotonic() - started, **extra,
        )

    cache = Path(settings.takes_path)
    catalogue = load_providers(settings)

    def kept(reading: str, asked_style: str | None) -> tuple[bytes, str, dict[str, str]] | None:
        """The take already recorded for this line by a pair of `reading`, if there is one.

        Which pair answers is not known until it has, so every pair of the order is tried: a
        fall-through yesterday still answers today, which is most of what makes the cache worth
        having.
        """
        for row, model in _pairs(settings, owner, reading, catalogue):
            if not row.speaks(model, language):
                continue
            # Keyed on what this pair would be *sent*, by the same function the call itself uses —
            # so a pair that cannot take a direction looks the same up as it stores down, and a take
            # recorded under the provider's own default voice is found again.
            asked_voice, would_send = speaking.asked_of(row, model, language, asked_style,
                                                        preferences.reader(reading))
            found = take_store.find(cache, take_store.key(
                text=words, language=language, direction=would_send, take=index,
                provider=row.id, model=model, voice=asked_voice,
            ))
            if found is None:
                continue
            data, mime = found
            log(result="cached", pair=f"{row.id}:{model}", bytes=len(data), mime=mime)
            return data, mime, _spoken_headers(row.id, model, asked_voice, direction_text,
                                               sent=bool(would_send))
        return None

    def failed(error: str, **noted: Any) -> None:
        log(result=error, failed=True, **noted)

    if (found := kept(order, style)) is not None:
        return found
    # What the voice was asked with, kept for a second take of the same line.
    asked, asked_order = style, order
    try:
        spoken = _speak(
            settings, owner, words, language, order, style, speaking.CALLERS["loops"], failed,
            preferences=preferences, directed_only=True,
        )
    except Undirected:
        # **A take recorded without its direction is looked for only here**, once no directed voice
        # can read the line. Looked for before the directed voices were asked, it answered for ever:
        # one day without a directed voice left every line it recorded flat in each later loop that
        # used the same words, with the directed voice back and never asked.
        accent = directed(settings, language, None)
        if (found := kept("plain", accent)) is not None:
            return found
        asked, asked_order = accent, "plain"
        spoken = _speak(
            settings, owner, words, language, "plain", accent, speaking.CALLERS["loops"], failed,
            preferences=preferences,
        )
    result = spoken.result
    # The master, not Opus: this is the one place in Acervo that keeps audio uncompressed on purpose.
    data, mime = encode.master(result.data, result.mime)
    heard = _heard(data, language, words, direction_text) if spoken.direction else {}
    if _wrong(heard):
        # Asked of the next directed pair, and round to the first again: a line one model cannot say with
        # a given direction it mostly cannot say when asked again, and another can. The last is asked with
        # the accent alone: a line no voice can say with that feeling is better said without it. Only the
        # take kept is stored, under its own pair and the direction asked for, where `kept` finds it.
        tries = [(heard, spoken, data, mime)]
        refused = ""
        while _wrong(tries[-1][0]) and len(tries) <= RETAKES:
            try:
                again = _speak(settings, owner, words, language, asked_order,
                               asked if len(tries) < RETAKES else directed(settings, language, None),
                               speaking.CALLERS["loops"], lambda *_, **__: None, preferences=preferences,
                               among=_after(settings, owner, asked_order, language, preferences,
                                            tries[-1][1].result.answer))
            except ApiError as refusal_:
                refused = refusal_.code
                break
            master, kind = encode.master(again.result.data, again.result.mime)
            tries.append((_heard(master, language, words, direction_text), again, master, kind))
        kept, spoken, data, mime = min(tries, key=lambda one: _distance(one[0]))
        result = spoken.result
        _, would_send = speaking.asked_of(catalogue.find(result.answer.provider_id), result.answer.model, language,
                                          asked, preferences.reader(asked_order))
        accent_only = spoken.direction != would_send
        spoken = replace(spoken, direction=would_send)
        heard = {**tries[0][0], "retook": len(tries) - 1 or None,
                 "accent_only": 1 if accent_only else None,
                 "check_s": sum(one[0].get("check_s", 0.0) for one in tries)}
        if refused:
            heard["retake"] = f"refused:{refused}"
        if _wrong(kept):
            heard.update(
                result="kept-wrong", failed=True, kept_heard=kept["heard"],
                kept_leaked=kept.get("leaked"), kept_added=kept.get("added"), kept_unheard=kept.get("unheard"),
                message=f"None of {len(tries)} takes said only its text; the closest was kept."
                if len(tries) > 1 else "The take did not say only its text and could not be recorded again; it was kept.",
            )
        elif kept.get("check"):
            heard.update(result="unchecked", failed=True, check=kept["check"])
    digest = take_store.key(
        text=words, language=language, direction=spoken.direction, take=index,
        provider=result.answer.provider_id, model=result.answer.model, voice=spoken.asked_voice,
    )
    take_store.store(cache, digest, data, mime)
    log(**{"result": "recorded", **heard}, pair=f"{result.answer.provider_id}:{result.answer.model}",
        voice=result.voice, bytes=len(data), mime=mime,
        answered=f"{result.mime}:{len(result.data)}",
        style="sent" if spoken.direction else ("dropped" if style else "none"))
    return data, mime, _spoken_headers(
        result.answer.provider_id, result.answer.model, spoken.asked_voice, direction_text,
        sent=bool(spoken.direction),
    )


def _after(settings: Settings, owner: str, order: str, language: str, preferences, answered) -> list[tuple[str, str]]:
    """The pairs of `order` that take a direction in `language`, beginning after the one that
    `answered` and coming round to it last."""
    _, chosen = readers(settings, owner, order, language, preferences=preferences)
    pairs = [(candidate.row.id, candidate.model)
             for candidate in speaking.speakers(chosen, load_providers(settings), language)
             if candidate.row.takes_direction(candidate.model)]
    last = (answered.provider_id, answered.model)
    start = pairs.index(last) + 1 if last in pairs else 0
    return pairs[start:] + pairs[:start] or [last]


def _heard(audio: bytes, language: str, text: str, direction: str) -> dict[str, Any]:
    """What the take's log line says about listening to it: how long it took; when it is wrong, the
    transcript with what is wrong — words of its direction around the text (`leaked`), a run of any
    other words around it (`added`), or how far it is from its text (`unheard`, `acervo.hearing`); and
    the sentence when the check could not run at all — which lets the take through, because the check is
    never why a loop fails."""
    started = time.monotonic()
    try:
        found = hearing.check(hearing.shared(), audio, language, text, direction)
    except Exception as failure:  # noqa: BLE001 — any reason it could not listen is the same answer
        return {"result": "unchecked", "failed": True, "check": f"{type(failure).__name__}: {failure}",
                "check_s": time.monotonic() - started}
    said: dict[str, Any] = {"check_s": time.monotonic() - started}
    if found.leaked:
        said["leaked"] = ",".join(found.leaked)
    if found.added:
        said["added"] = " ".join(found.added)
    if found.unheard is not None:
        said["unheard"] = round(found.unheard, 2)
    return {"heard": found.heard or "(nothing)", **said} if len(said) > 1 else said


def _wrong(heard: dict[str, Any]) -> bool:
    """Whether a take is worth recording again: it spoke its direction, went on in words
    of its own, or did not say its text."""
    return any(fault in heard for fault in ("leaked", "added", "unheard"))


def _distance(heard: dict[str, Any]) -> tuple[bool, float]:
    """The order in which takes of one line are preferred: the lowest is the one kept, and of equals
    the first. A sentence that is not the text is worse than a word said too freely to be made out."""
    return "leaked" in heard or "added" in heard, heard.get("unheard", 0.0)


def _spoken_headers(provider: str, model: str, voice: str | None, direction: str, *, sent: bool) -> dict[str, str]:
    """Who said it, and whether the direction reached them.

    `voice` is the one *asked for*, which is empty when the owner chose none and the provider used
    its own default — and it is the asked-for one on both paths deliberately. A cache hit cannot know
    what answered, so reporting that on a fresh recording and this on a hit would make one header
    mean two things. Provenance of what actually spoke belongs on a clip row, which stores it, not on
    a cache entry, which has no table to store it in.

    `dropped` covers both ways a direction can fail to land: the owner chose the clear order for
    loops, or the answering voice cannot take one. The caller does not need to tell those apart —
    either way it varies the takes itself — and `none` says there was no direction to begin with.
    """
    return {
        "provider": provider,
        "model": model,
        "voice": voice or "",
        "direction": ("sent" if sent else "dropped") if direction else "none",
    }


# ── shared ──────────────────────────────────────────────────────────────────


def _target(owner: str, route_kind: str, target_id: str) -> tuple[Target, dict[str, list[dict]]]:
    kind = ROUTE_KINDS.get(route_kind)
    lexeme_id = graph.lexeme_of(owner, kind, target_id) if kind else None
    records = graph.article_records(owner, lexeme_id) if lexeme_id else {}
    target = target_in(records, kind, target_id) if kind and lexeme_id else None
    if target is None:
        # One message for "no such record", "somebody else's" and "deleted", as everywhere else.
        raise ApiError(404, "not_found", "There is nothing there to pronounce.")
    return target, records


class Undirected(Exception):
    """No voice that takes a direction could read this: none is in the order, or none answered."""


def order_of(settings: Settings, owner: str, order: str, caller: str | None = None) -> Any:
    """The owner's order for a speech chain, as far as the providers still offer it — the rule is
    `services.models.speech_chain`'s. Each read that steps over a pair says so in the call log, under
    `caller`; a reader with no caller, such as the settings pane's, says nothing."""
    chain_name = CHAINS[order]
    chosen, skipped = speech_chain(settings, owner, chain_name)
    for pair in skipped if caller else ():
        journal.outcome(caller, True, result="skipped", reason="retired", order=chain_name, pair=pair)
    return chosen


def readers(settings: Settings, owner: str, order: str, language: str,
            caller: str | None = None, preferences=None) -> tuple[str, Any]:
    """Who reads `order` in `language`: the order that actually reads, and the choices to walk.

    **The expressive order is read only by voices that take a direction.** It exists to carry one,
    and a pair that cannot — a voice that takes no direction — records the clip as though no direction
    had been asked for, silently: that is how a whole deployment's examples, loops and stories lost
    their emotion with nothing failing and nothing logged. So the owner's expressive order is walked
    with those pairs left out. The order itself is a preference and is kept as saved; only the
    walk skips them. **When no directed voice can be reached, the plain order reads instead**, and
    the caller records without a direction — the answer is still worth hearing.

    A pair no provider offers any more is left out of either order (`order_of`), with `caller`
    naming whose line says so. **The pair the owner chose to read this language first is moved to
    the front** (`pronunciation_settings.first_voices`); the rest of the order are its backups.
    """
    preferences = preferences or pronunciation_settings.settings(owner)
    catalogue = load_providers(settings)
    chosen = order_of(settings, owner, order, caller)

    def first(pairs, reading: str):
        if not preferences.first_for(reading, language):
            return pairs
        named = [candidate.named for candidate in speaking.speakers(pairs, catalogue, language)]
        return _ordered(named, preferences, reading, language)

    if order != "expressive":
        return order, first(chosen, order)
    directed_pairs = [
        candidate.named for candidate in speaking.speakers(chosen, catalogue, language)
        if candidate.row.takes_direction(candidate.model)
    ]
    if directed_pairs:
        return order, first(directed_pairs, order)
    return "plain", first(order_of(settings, owner, "plain", caller), "plain")


def _speak(settings: Settings, owner: str, text: str, language: str, order: str,
           style: str | None, caller: str, on_failure,
           preferences=None, pinned: tuple[str, str, str | None] | None = None,
           directed_only: bool = False, among: list[tuple[str, str]] | None = None) -> speaking.Spoken:
    """Say `text` in `order`, by the rule `readers` states. `Spoken.direction` says what was sent.

    `pinned` is `(provider, model, voice)`: ask exactly that pair and that voice, and never another.
    For a caller that has to hear one voice throughout a passage — a story keeps the voice that read
    its first part. The chain is then a chain of one, so there is nothing to hedge onto, and a caller
    that would rather change voice than stall asks again **without** the pin when it refuses; that
    judgement belongs to the caller and not here.

    `among` walks exactly these pairs, each in the voice it reads `order` in, and hands over to no other:
    a loop line's retake, which has a take to keep if they all refuse.

    Directed voices that are all out of reach — every one refused for a quota, a busy provider or an
    unusable answer — are the same case as none being configured: the plain order is walked once
    more, without the direction. A rejected credential is not, and is raised.

    `directed_only` stops at that hand-over and raises `Undirected` in its place, for a caller with
    something of its own to try before the plain order reads — a loop's take, which looks for the
    line already recorded plainly. It changes nothing when `order` is the plain one. **And it never
    hands over for a refusal that passes on its own** (`PASSING`: a quota, a busy provider, a dropped
    connection): that refusal is raised as it is, for the caller to ask again once it has passed. A
    loop's line is never in a second speaker because the directed voices were out of allowance for a
    minute — a third of the starters' loop lines were, the one time they were let.
    """
    preferences = preferences or pronunciation_settings.settings(owner)
    chain_name = CHAINS[order]
    try:
        if pinned is not None:
            provider_id, model, voice_name = pinned
            return speaking.speak(
                text, language,
                chosen=[(provider_id, model)], catalogue=load_providers(settings),
                style=style, voice=lambda provider, model_id, lang: voice_name,
                caller=caller, hedge_after=None,
            )
        if among is not None:
            return speaking.speak(
                text, language, chosen=among, catalogue=load_providers(settings),
                style=style, voice=preferences.reader(order), caller=caller, hedge_after=None,
            )
        reading, chosen = readers(settings, owner, order, language, caller, preferences)
        chain_name = CHAINS[reading]
        if reading != order:
            journal.outcome(caller, False, lang=language, result="undirected", reason="no_directed_voice")
            if directed_only:
                raise Undirected
            style = directed(settings, language, None)
        try:
            return speaking.speak(
                text, language, chosen=chosen, catalogue=load_providers(settings),
                style=style, voice=preferences.reader(reading), caller=caller, hedge_after=HEDGE[reading],
            )
        except ChainExhausted as exhausted:
            if reading == "plain":
                raise
            if directed_only:
                passing = refusal(exhausted, chain_name)
                if passing.code in PASSING:
                    # Not failed: the caller asks again, and gives up where the owner will see it.
                    journal.outcome(caller, False, lang=language, result="refused",
                                    reason=",".join(exhausted.reasons), code=passing.code)
                    raise passing from None
            journal.outcome(caller, True, lang=language, result="undirected",
                            reason=",".join(exhausted.reasons))
            if directed_only:
                raise Undirected from None
            chain_name = CHAINS["plain"]
            return speaking.speak(
                text, language, chosen=readers(settings, owner, "plain", language, caller, preferences)[1],
                catalogue=load_providers(settings), style=directed(settings, language, None),
                voice=preferences.reader("plain"), caller=caller, hedge_after=HEDGE["plain"],
            )
    except speaking.NoVoice:
        on_failure("no_model_for_language")
        raise ApiError(
            422, "no_voice_for_language",
            f"Nothing in your pronunciation order speaks {speaking.language_name(language)}. "
            "Add a model that does in Settings ▸ Providers.",
        ) from None
    except ChainExhausted as exhausted:
        error = refusal(exhausted, chain_name)
        on_failure(f"refused:{error.code}", **error.noted)
        raise error from None
    except ProviderError as failure:
        error = refusal(failure, chain_name)
        on_failure(f"refused:{error.code}", **error.noted)
        raise error from None


def _store(settings: Settings, owner: str, device: str, target: Target, existing: dict | None,
           clip_id: str, data: bytes, mime: str, *, provider_id: str, model_id: str,
           voice: str | None, emotion: str | None, on_logged) -> dict[str, Any]:
    """Write the file, then the row, then remove the file the row used to name."""
    reference = place_clip(settings, target, clip_id, data, mime)
    row = clip_row(device, target, existing, clip_id, reference, mime, provider_id=provider_id,
                   model_id=model_id, voice=voice, emotion=emotion)
    try:
        graph.merge_graph(owner, device, {"pronunciations": [row]}, enqueue=None)
    except Exception:
        if reference != (existing or {}).get("audioRef"):
            media_files.remove(settings.media_path, reference, "rollback")
        on_logged(row, "write_failed")
        raise
    previous = (existing or {}).get("audioRef")
    if previous and previous != reference:
        media_files.remove(settings.media_path, previous, "replaced")
    stored = graph.pronunciation(owner, clip_id) or row
    on_logged(stored, "stored")
    return stored


def place_clip(settings: Settings, target: Target, clip_id: str, data: bytes, mime: str) -> str:
    """Write a clip's file under its media name and answer that name: a recording's and an import's alike."""
    if len(data) > CLIP_LIMIT:
        raise ApiError(400, "invalid_input", "That recording is too large to keep.")
    digest = hashlib.sha256(data).hexdigest()[:8]
    # From the lexeme id and the derived id — never from anything the request said.
    reference = f"audio/{target.lexeme_id}/{clip_id}-{digest}.{speaking.extension_for(mime)}"
    destination = Path(settings.media_path) / reference
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    partial.write_bytes(data)
    os.replace(partial, destination)
    return reference


def clip_row(device: str, target: Target, existing: dict | None, clip_id: str, reference: str, mime: str,
             *, provider_id: str, model_id: str, voice: str | None, emotion: str | None) -> dict[str, Any]:
    """The pronunciation row naming a clip's file, as a recording and an import write it."""
    at = now_instant()
    return {
        "id": clip_id,
        "lexemeId": target.lexeme_id,
        "targetKind": target.kind,
        "targetId": target.id,
        "text": target.text,
        "lang": target.language,
        "emotion": emotion,
        "audioRef": reference,
        "audioMime": mime,
        "providerId": provider_id,
        "modelId": model_id,
        "voice": voice,
        # A tombstone is revived at its stored revision: the id is derived, so this is its row.
        "deleted": False,
        "createdAt": (existing or {}).get("createdAt", at),
        "editedAt": at,
        "editedBy": device,
        "revision": (existing or {}).get("revision", 0),
    }


def _logger(caller: str, target: Target):
    def log(started: float, *, source: str, result: str, clip: dict | None = None, failed: bool = False,
            **extra: Any) -> None:
        journal.outcome(
            caller, failed,
            target=f"{target.kind}:{target.id}", lang=target.language, chars=len(target.text),
            text=target.text, emotion=target.emotion if target.kind == "example" else None,
            source=source,
            pair=f"{clip['providerId']}:{clip['modelId']}" if clip else None,
            voice=(clip or {}).get("voice"), ref=(clip or {}).get("audioRef"),
            mime=(clip or {}).get("audioMime"), result=result,
            seconds=time.monotonic() - started, **extra,
        )

    return log


def _passed(answer) -> str | None:
    return ",".join(f"{provider}:{model}:{reason}" for provider, model, reason in answer.passed_over) or None
