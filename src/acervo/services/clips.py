"""Acervo's binding to the clip pipeline: the graph and the corpus in, clip examples out.

The other half of the split `acervo.clips` makes, and the same split `services/images.py` makes
against `acervo.images`. `acervo.clips` knows what a good clip is; this module knows whose word it
is, where the corpus answers, which chain judges and what Acervo's API calls a failure — and it
speaks the same `llm_*` codes, through the same `services.models.refusal`, because a clip that could
not be chosen and an entry that could not be written should fail alike.

Every operation is read (transaction) → search (**no** transaction) → model call (**no**
transaction) → write (transaction). A repository function is a transaction and owns its own session;
a model call of up to two minutes inside one would block every other request for as long as it ran.

Nothing here is a second write path. Rows go through `repository.graph.merge_graph`, the same route
a phone's writes take, with the same validation and the same revision allocation.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import replace
from typing import Any

from acervo import activity, trace
from acervo.article import ArticleView, article_for, live, set_aside
from acervo.clips.corpus import Candidate, Corpus, CorpusError
from acervo.clips.ids import clip_example_id
from acervo.clips.select import ClipSelector, Selection
from acervo.clips.translate import ClipTranslator
from acervo.domain.ids import now_instant
from acervo.errors import ApiError
from acervo.models import ChainExhausted, ProviderError, chain, locales
from acervo.repository import clip_settings, graph
from acervo.services.models import chain_for, refusal
from acervo.services.prompts import prompt_text
from acervo.services.rules import with_rules
from acervo.settings import Settings
from acervo.services.providers import load as load_providers

# What a chosen clip is written as: an ordinary example whose origin says it was spoken.
CLIP_ORIGIN = "subtitle"

# One attempt, as in `services/images.py`: retrying is the job runner's decision.

# `searchEnabled` is checked by the thing that searches *on its own* — the `enrich` job — and
# deliberately not by the route below. A route searches what it
# is asked, because every caller of it other than those two is a person pressing a button.

CORPUS_REFUSALS: dict[str, tuple[int, str, str]] = {
    "unreachable": (502, "corpus_unreachable", "The spoken-usage corpus could not be reached, so nothing was added."),
    "unavailable": (503, "corpus_unavailable", "The spoken-usage corpus is temporarily unavailable, so nothing was added."),
    "missing": (404, "clip_gone", "That passage is no longer in the spoken-usage corpus, so nothing was added."),
    "refused": (502, "corpus_failed", "The spoken-usage corpus refused the request, so nothing was added."),
}


def _corpus(settings: Settings) -> Corpus:
    if not settings.speech_url:
        raise ApiError(
            503, "corpus_unconfigured",
            "This Acervo server has no spoken-usage corpus configured, so it cannot find clips.",
        )
    return Corpus(settings.speech_url, request_id=trace.current())


def _corpus_refusal(error: CorpusError) -> ApiError:
    status, code, message = CORPUS_REFUSALS[error.reason]
    return ApiError(status, code, message)


def _candidates(settings: Settings, owner: str) -> tuple[chain.Candidate, ...]:
    """The owner's text chain, resolved against this server's credentials.

    Resolved per call rather than cached, for `chain_for`'s reason: it is one indexed read against a
    local SQLite file set against a model call of up to two minutes, and caching it would mean a
    change in Settings ▸ Providers took effect at some unpredictable later time.
    """
    try:
        resolved = chain.resolve("text", chain_for(settings, owner, "text"), load_providers(settings))
    except ProviderError as error:
        raise refusal(error) from None
    if not resolved:
        raise refusal(chain.unconfigured("text", chain_for(settings, owner, "text"), load_providers(settings)))
    return resolved


# ── settings ────────────────────────────────────────────────────────────────


#: How long Settings waits for the corpus to describe itself. A search may take the client's whole
#: bound; a status read that takes more than a few seconds is a corpus that is not answering, and
#: the owner is looking at the page while it waits.
STATUS_TIMEOUT_SECONDS = 4.0


def settings_view(owner: str) -> dict[str, Any]:
    """What the owner chose: one indexed read, so Settings ▸ Clips shows its switches at once."""
    return dict(clip_settings.settings(owner))


def corpus_view(settings: Settings) -> dict[str, Any]:
    """Whether this deployment could find a clip at all, and what the corpus holds.

    A call to another service, so it is a route of its own rather than part of the settings: the
    switches never wait for it, and changing one does not ask it again. A corpus that is down is a
    fact to show, not an error to raise — Settings must open and say so — and it is written down,
    because the owner was shown it and `admin log` is where they would look for why.
    """
    if not settings.speech_url:
        return {"configured": False, "reachable": False}
    try:
        return {"configured": True, "reachable": True, **Corpus(
            settings.speech_url, timeout=STATUS_TIMEOUT_SECONDS, request_id=trace.current()
        ).status()}
    except CorpusError as error:
        activity.note("corpus unanswered", failed=True, reason=error.reason, message=str(error))
        return {"configured": True, "reachable": False, "error": error.reason}


def apply_settings(owner: str, body: dict[str, Any]) -> dict[str, Any]:
    changes: dict[str, Any] = {}
    for field, column in (("searchEnabled", "search_enabled"),
                          ("selfContainedOnly", "self_contained_only")):
        if field in body:
            value = body[field]
            if not isinstance(value, bool):
                raise ApiError(400, "invalid_input", f"{field} must be true or false.")
            changes[column] = value
    clip_settings.save(owner, **changes)
    return settings_view(owner)


# ── the one call ────────────────────────────────────────────────────────────


def _article(owner: str, lexeme_id: str) -> tuple[ArticleView, dict[str, list[dict]]]:
    """The word, and the records it was built from, tombstones included."""
    records = graph.article_records(owner, lexeme_id)
    article = article_for(records, lexeme_id)
    if article is None:
        if set_aside(records, lexeme_id):
            raise ApiError(409, "set_aside", "That word is set aside; bring it back first.")
        # One message for "no such word" and "somebody else's word": telling them apart would answer
        # whether an id exists in another account.
        raise ApiError(404, "not_found", "That word is not in your vocabulary.")
    return article, records


def _variety(article: ArticleView) -> str | None:
    """Whose speakers to hear first: the word's own vocabulary's variety, when it is a country.

    A wider one, such as 419 for Latin America, is no channel's home, so it asks for nobody.
    """
    region = str((article.vocabulary or {}).get("region") or "")
    return locales.with_region(article.language, region) if region.isalpha() else None


def _indexed_as(language: str, indexed: Collection[str]) -> str | None:
    """The corpus's own tag for a language: a `zh-Hans` vocabulary is searched in its `zh`."""
    if language in indexed:
        return language
    return next((tag for tag in indexed if locales.same_language(tag, language)), None)


def _clips_of(records: dict[str, list[dict]], sense_id: str) -> list[dict]:
    return [row for row in live(records.get("examples", []))
            if row["senseId"] == sense_id and row["origin"] == CLIP_ORIGIN]


def unclipped(records: dict[str, list[dict]], senses: Iterable[str]) -> list[str]:
    """Which of these senses never held a clip. One the owner took off counts as held: a removed clip
    stays removed, and only they put another in its place."""
    held = {row["senseId"] for row in records.get("examples", []) if row["origin"] == CLIP_ORIGIN}
    return [sense for sense in senses if sense not in held]


def find_clips(settings: Settings, owner: str, device: str, lexeme_id: str,
               senses: Collection[str], *, replacing: Collection[str] = ()) -> dict[str, Any]:
    """One corpus search and one model call for a word, and the clips they find for these senses.

    The model is shown every sense of the word, because a passage is only this sense's if it is not
    better another's. What it chooses for a sense that was not asked about is dropped.

    `replacing` names clips that may be given up for a new one (`lost_clips`). Such a clip goes in the
    same transaction its successor arrives in, and stays when nothing suitable is found.

    The order is deliberately the opposite of capture's (§2.5): the article is written first from
    the definition and the owner's own attestations, and only then does anything go looking for real
    speech that matches the senses it already has. Feeding caption fragments to the first call would
    condition the whole entry on the messiest input in the system, and the failure mode is invisible
    — a slightly worse definition, in every word, forever.
    """
    chosen = clip_settings.settings(owner)
    resolved = _candidates(settings, owner)
    article, records = _article(owner, lexeme_id)
    if not article.senses:
        raise ApiError(400, "no_senses", "A word with no senses has nothing to illustrate.")

    corpus = _corpus(settings)
    try:
        indexed = corpus.status()["indexedLanguages"]
    except CorpusError as error:
        raise _corpus_refusal(error) from None

    language = _indexed_as(article.language, indexed)
    if language is None:
        # Not a failure: the corpus holds nothing in this language, and was not asked.
        return _answer(article, [], 0, None, searched=False, skipped="language_not_indexed")

    try:
        # The lemma, because that is the form a corpus is keyed on, exactly as a dictionary is.
        candidates = corpus.search(language, article.lemma, variety=_variety(article))
    except CorpusError as error:
        if error.reason != "rejected":
            raise _corpus_refusal(error) from None
        # A 400 is the corpus answering: this query is one it will never accept — over five tokens,
        # or a language it does not know. So it is an answer of nothing rather than a failure.
        return _answer(article, [], 0, None, searched=True, skipped="query_rejected")

    if not candidates:
        return _answer(article, [], 0, None, searched=True)

    # The name inlined rather than held in a constant: `test_server_bundle_contents.py` scrapes
    # this exact call shape to prove the prompt ships in the release image, and a constant escapes it.
    template = prompt_text(
        settings.prompts_path, "acervo_clip_select",
        {"selfContainedOnly": chosen.self_contained_only},
    )
    selector = ClipSelector(load_providers(settings), resolved, with_rules(template, owner))
    gloss_lang = (article.gloss_langs or ["en"])[0]
    try:
        selections, dropped, usage = selector.select(article, candidates, gloss_lang)
    except ChainExhausted as exhausted:
        raise refusal(exhausted) from None
    except ProviderError as error:
        raise refusal(error) from None
    except ValueError as unusable:
        raise ApiError(
            502, "llm_unusable", "The language model did not return a usable clip selection."
        ) from unusable

    # Read again: a model call is long enough for the owner to have taken a clip of their own, or
    # taken one off, or removed the meaning.
    article, records = _article(owner, lexeme_id)
    present = {sense.id for sense in article.senses}
    asked = [sense for sense in senses if sense in present]
    given_up = {sense: held for sense in asked if (held := _clips_of(records, sense))
                and all(row["id"] in replacing for row in held)}
    open_to = {*unclipped(records, asked), *given_up}
    selections = [one for one in selections if one.sense_id in open_to]
    gone = [row for one in selections for row in given_up.get(one.sense_id, [])]
    return _write(owner, device, article, records, selections, dropped, usage, gloss_lang, gone)


# ── clips the corpus cannot play any more ───────────────────────────────────


def lost_clips(settings: Settings, owner: str) -> list[dict[str, Any]]:
    """The owner's clips that open without a player: the corpus knows neither the id nor the place.

    Any other trouble with the corpus ends this with its refusal. A corpus that is not answering has
    not lost anything, and what is listed here may be replaced.
    """
    corpus = _corpus(settings)
    lost = []
    for row in graph.clips(owner):
        try:
            try:
                corpus.clip(row["clipRef"])
            except CorpusError as error:
                if error.reason != "missing":
                    raise
                corpus.clip_at(row["videoRef"], row["videoStart"] or 0,
                               row["videoEnd"] or (row["videoStart"] or 0) + 1, row["text"])
        except CorpusError as error:
            if error.reason != "missing":
                raise _corpus_refusal(error) from None
            lost.append(row)
    return lost


# ── the clip the owner chose ────────────────────────────────────────────────


def take_clip(settings: Settings, owner: str, device: str, sense_id: str, segment_id: str,
              matched_form: str = "", replaces: str = "") -> dict[str, Any]:
    """Put a passage the owner found under a meaning, in place of the clip it had, if it had one.

    The passage is read from the corpus by its id, so what is stored is the corpus's sentence and
    never the browser's copy of it. `matched_form` is the one thing the corpus cannot say of a
    passage fetched by id, so it comes from the owner's search, and is kept only where it occurs in
    the sentence.

    `replaces` names the clip the owner was looking at. A meaning holds one clip, so when that one
    has already gone — replaced a moment ago from another press — whichever clip is there now goes.

    Old and new change places in one transaction, after the translation: whatever fails, the clip
    that was there is still there.
    """
    if not segment_id:
        raise ApiError(400, "invalid_input", "Name the passage to use.")
    sense = graph.sense_record(owner, sense_id)
    if sense is None:
        raise ApiError(404, "not_found", "That sense is not in your vocabulary.")
    article, records = _article(owner, sense["lexemeId"])
    view = next(one for one in article.senses if one.id == sense_id)
    try:
        passage = _corpus(settings).clip(segment_id)
    except CorpusError as error:
        raise _corpus_refusal(error) from None
    passage = replace(
        passage, matched_surface=matched_form if matched_form in passage.sentence else ""
    )

    example_id = clip_example_id(sense_id, segment_id)
    held = {row["id"]: row for row in records.get("examples", [])}
    gloss_lang = (article.gloss_langs or ["en"])[0]
    before = held.get(example_id)
    if before and before["text"] == passage.sentence and before["translation"] \
            and before["translationLang"] == gloss_lang:
        # Put back, or taken twice: it was translated the first time.
        selection = Selection(sense_id, passage, before["translation"], before["matchedTranslationForm"])
        usage: dict[str, Any] | None = {"model": before["modelId"]}
    else:
        translator = ClipTranslator(
            load_providers(settings), _candidates(settings, owner),
            with_rules(prompt_text(settings.prompts_path, "acervo_clip_translate"), owner),
        )
        try:
            translation, matched, usage = translator.translate(article, view, passage, gloss_lang)
        except (ChainExhausted, ProviderError) as error:
            raise refusal(error) from None
        selection = Selection(sense_id, passage, translation, matched)
        # Read again, for the revisions: the call is long enough for the word to have changed.
        article, records = _article(owner, article.id)
        held = {row["id"]: row for row in records.get("examples", [])}

    at = now_instant()
    present = _clips_of(records, sense_id)
    named = [row for row in present if row["id"] == replaces]
    gone = [row for row in named or present if row["id"] != example_id]
    gone_ids = {row["id"] for row in gone}
    row = _clip_row(selection, held, article, at, device, usage, gloss_lang)
    graph.merge_graph(owner, device, _in_place_of(gone, [row], records, at, device), enqueue=None)
    return {"exampleId": example_id, "replaced": sorted(gone_ids)}


# ── writing ─────────────────────────────────────────────────────────────────


def _in_place_of(gone: list[dict], new: list[dict], records: dict[str, list[dict]], at: str,
                 device: str) -> dict[str, list[dict]]:
    """The new clips and the end of the ones they replace, as one change."""
    stamp = {"deleted": True, "editedAt": at, "editedBy": device}
    gone_ids = {row["id"] for row in gone}
    return {
        "examples": [*new, *({**one, **stamp} for one in gone)],
        # A recording of a sentence that is no longer there goes with it.
        "pronunciations": [
            {**one, **stamp} for one in live(records.get("pronunciations", []))
            if one["targetKind"] == "example" and one["targetId"] in gone_ids
        ],
    }


def _write(owner: str, device: str, article: ArticleView, records: dict[str, list[dict]],
           selections: list[Selection], dropped: int, usage: dict[str, Any] | None,
           gloss_lang: str, gone: list[dict]) -> dict[str, Any]:
    """The chosen examples and the end of those they replace, in one transaction."""
    at = now_instant()
    # From the raw records rather than from the view, and the difference is a real bug rather than a
    # nicety: `build_articles` filters tombstones, which is right for the pipeline and wrong here. A
    # tombstoned row still holds its id and its revision, and a clip's id is *derived* — so writing
    # revision zero over it is refused as stale and that pair could never be written again.
    held = {row["id"]: row for row in records.get("examples", [])}
    examples = [
        _clip_row(selection, held, article, at, device, usage, gloss_lang)
        for selection in selections
    ]
    if examples:
        kept = {row["id"] for row in examples}
        gone = [row for row in gone if row["id"] not in kept]
        graph.merge_graph(owner, device, _in_place_of(gone, examples, records, at, device), enqueue=None)
    return _answer(article, examples, dropped, usage, searched=True)


def _clip_row(selection: Selection, held: dict[str, dict], article: ArticleView, at: str,
              device: str, usage: dict[str, Any] | None, gloss_lang: str) -> dict[str, Any]:
    candidate: Candidate = selection.candidate
    example_id = clip_example_id(selection.sense_id, candidate.segment_id)
    existing = held.get(example_id)
    # The sentence is the corpus's, verbatim. The matched form is re-checked rather than trusted
    # across a service boundary, and a form that is not in the text loses the form rather than being
    # stored as a lie.
    matched = candidate.matched_surface
    if matched and matched not in candidate.sentence:
        matched = ""
    return {
        "id": example_id,
        "senseId": selection.sense_id,
        "text": candidate.sentence,
        "textLang": article.language,
        "translation": selection.translation,
        "translationLang": gloss_lang if selection.translation else None,
        "origin": CLIP_ORIGIN,
        "sourceAttestationId": None,
        "modelId": (usage or {}).get("model"),
        "videoRef": candidate.video_url,
        "videoTitle": candidate.video_title,
        "videoChannel": candidate.channel,
        "videoStart": candidate.start_second,
        "videoEnd": candidate.end_second,
        "clipRef": candidate.segment_id,
        "imageRef": None,
        # A recorded speaker already sounds however they sounded; there is nothing to direct.
        "emotion": None,
        "note": None,
        "matchedForm": matched or None,
        "matchedTranslationForm": selection.matched_translation_form,
        # A tombstoned row is revived rather than left dead: the id is derived from the pair, so
        # there is no other row this clip could ever occupy.
        "deleted": False,
        "createdAt": (existing or {}).get("createdAt", at),
        "editedAt": at,
        "editedBy": device,
        "revision": (existing or {}).get("revision", 0),
    }


def _answer(article: ArticleView, examples: list[dict], dropped: int, usage: dict[str, Any] | None,
            *, searched: bool, skipped: str | None = None) -> dict[str, Any]:
    return {
        "lexemeId": article.id,
        "searched": searched,
        "skipped": skipped,
        "examples": examples,
        # Surfaced rather than swallowed: an id the request never offered is a prompt bug, and one
        # dropped silently is a prompt bug nobody finds.
        "dropped": dropped,
        "usage": usage,
    }
