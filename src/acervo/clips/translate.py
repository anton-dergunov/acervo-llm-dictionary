"""Translating one passage the owner chose, and what no translation of a passage may be.

The selector translates the passage it picks in the same call (`select.py`). A passage the owner
picks from a search of their own was never shown to it, so it costs one small call here: the whole
passage, into the vocabulary's first gloss language, with the part that carries the word.

`checked_translation` is the one judgement both calls make on their answer.
"""

from __future__ import annotations

import json
from typing import Any, Sequence

from acervo.article import ArticleView, SenseView
from acervo.models import ChainExhausted, TextResult, call, chain, journal
from acervo.models.errors import SHAPE_TRIES, ProviderUnavailable
from acervo.models.providers import Providers

from .corpus import Candidate


def _trails_off(text: str) -> bool:
    return text.rstrip(" \"'”’»」』)").endswith(("...", "…"))


def checked_translation(translation: Any, matched: Any, candidate: Candidate, *, source_lang: str,
                        target_lang: str, where: str) -> tuple[str | None, str | None]:
    """The translation and its matched form as they may be stored, or `ValueError`.

    **What a translation of a passage cannot be.** Each check is a failure seen from a real model
    rather than a hazard imagined: one run of a sentence into the next field —
    "…something to eat., segmentId: seg_4270b0…" —, one failure to stop, rambling past the end of
    the sentence into filler, and one passage handed back untranslated. Any of them stored reaches
    the article as prose with rubbish in it, and nothing would ever replace it.

    Raised rather than dropped: a model that runs fields together or cannot end a string does it to
    every entry it writes, which is a fact about the model and exactly what the pair behind it is
    for. The length bound is generous on purpose — a faithful translation runs to roughly the length
    of its source, so three times it is not a long translation, it is a model that did not stop.
    """
    text = str(translation or "").strip() or None
    if text and (candidate.segment_id in text or "segmentId" in text):
        raise ValueError(f"The model wrote the segment id into the translation {where}.")
    if text and len(text) > max(240, 3 * len(candidate.sentence)):
        raise ValueError(f"The model did not stop writing the translation {where}.")
    # **A copy of the passage is not a translation of it.** It passes every other check — it is
    # complete, it stops, it carries no segment id — and it reaches the article as a line identical
    # to the sentence above it, to the one reader who cannot tell.
    #
    # Exact rather than approximate, so it needs no threshold and no per-language table. Guarded on the two languages actually differing, and on a length that a proper
    # noun standing alone cannot reach.
    source = candidate.sentence.strip()
    if text and text == source and len(source) >= 25 and target_lang and target_lang != source_lang:
        raise ValueError(f"The model copied the passage instead of translating it {where}.")
    # **A translation that trails off where its passage does not was cut short.** Of 427 stored ones a
    # single one lacked a part of its passage, and it was the only one of this shape. Lengths would
    # say it less exactly, and differently for every script.
    if text and _trails_off(text) and not _trails_off(source):
        raise ValueError(f"The model cut the translation short {where}.")
    form = str(matched or "").strip() or None
    # The invariant is verbatim, untrimmed and un-normalised. A form that does not hold loses the
    # form rather than being stored as a lie — the rule the capture path already follows.
    if form and not (text and form in text):
        form = None
    return text, form


def build_request(article: ArticleView, sense: SenseView, candidate: Candidate,
                  target_lang: str) -> dict[str, Any]:
    """The passage, and enough about the word to translate it in the meaning it was chosen for."""
    return {
        "headword": article.headword,
        "language": article.language,
        "definition": sense.definition,
        "matchedForm": candidate.matched_surface or None,
        "translationLang": target_lang,
        "passage": candidate.sentence,
    }


def parse_reply(payload: Any, article: ArticleView, candidate: Candidate,
                target_lang: str) -> tuple[str, str | None]:
    if not isinstance(payload, dict):
        raise ValueError("The clip translator did not return an object.")
    translation, matched = checked_translation(
        payload.get("translation"), payload.get("matchedTranslationForm"), candidate,
        source_lang=article.language, target_lang=target_lang, where="for the chosen passage",
    )
    if not translation:
        raise ValueError("The clip translator returned no translation.")
    return translation, matched


class ClipTranslator:
    """One text call for one passage, through the owner's chain. Built like `ClipSelector`."""

    def __init__(self, catalogue: Providers, candidates: Sequence[chain.Candidate],
                 template: str) -> None:
        self.catalogue = catalogue
        self.candidates = tuple(candidates)
        self.template = template

    def translate(self, article: ArticleView, sense: SenseView, passage: Candidate,
                  target_lang: str) -> tuple[str, str | None, dict[str, Any]]:
        """One walk of the chain, and one more only for a malformed answer."""
        for attempt in range(1, SHAPE_TRIES + 1):
            try:
                return self._translate_once(article, sense, passage, target_lang)
            except ChainExhausted as exhausted:
                if attempt == SHAPE_TRIES or not exhausted.waited_on_nothing:
                    raise
        raise AssertionError("unreachable")

    def _translate_once(self, article: ArticleView, sense: SenseView, passage: Candidate,
                        target_lang: str) -> tuple[str, str | None, dict[str, Any]]:
        request = build_request(article, sense, passage, target_lang)
        prompt = f"{self.template}\n\n{json.dumps(request, ensure_ascii=False, indent=2)}\n"

        def ask(candidate: chain.Candidate) -> TextResult:
            answered = call.text(
                prompt, row=candidate.row, model=candidate.model, as_json=True,
                timeout=call.SHORT_TIMEOUT_SECONDS,
            )
            # Judged inside the chain's callback, so a model that cannot translate is passed over.
            try:
                parse_reply(answered.parsed, article, passage, target_lang)
            except ValueError as unusable:
                raise ProviderUnavailable(
                    "unusable", f"{unusable} — got {journal.excerpt(answered.text)}",
                    provider_id=candidate.row.id, model=candidate.model,
                ) from None
            return answered

        result: TextResult = chain.walk(
            "text",
            [candidate.named for candidate in self.candidates],
            self.catalogue,
            ask,
            chain.stamped,
            caller="clip-translate",
        )
        translation, matched = parse_reply(result.parsed, article, passage, target_lang)
        return translation, matched, {"provider": result.answer.provider_id, "model": result.answer.model}
