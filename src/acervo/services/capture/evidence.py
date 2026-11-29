"""The transcriptions the installed dictionaries list for a word, as the block compose's request shows the model.

Compose writes `ipa` from memory; a community dictionary is an independent source, but not a better one
everywhere, so the prompt calls the entries evidence and not the answer, and the model chooses
(`prompts/acervo_compose.md`, the `ipa` rule). The shape and the wording here are the ones measured in
`experiments/dictionary-evidence/` (arm 3): one line per entry, part of speech, the first definition cut to
`GLOSS_CHARS`, every transcription. Change neither without measuring again.

Pure: `compose_parts` reads the dictionaries once and hands the result in.
"""

from __future__ import annotations

from typing import Iterable

from acervo.pinyin import is_mandarin
from acervo.services.capture.dictionary_check import attested
from acervo.services.dictionaries.lookup import Found

GLOSS_CHARS = 60

HEADING = "Transcriptions a dictionary lists for this spelling, one line per entry:"


def _chinese(language: str) -> bool:
    return is_mandarin(language) or language.lower().startswith(("zh", "yue"))


def entries(found: Iterable[Found]) -> list[dict]:
    """One per distinct (word, part of speech, transcriptions): what a line of the block shows."""
    out: list[dict] = []
    for item in found:
        for article in item.articles:
            listed = attested([article])[1]
            if not listed:
                continue
            definition = next((s.get("definition") for s in article.get("senses") or [] if s.get("definition")), "")
            definition = " ".join(str(definition or "").split())
            entry = {
                "word": article.get("headword") or item.key,
                "pos": article.get("posLabel") or article.get("pos") or "",
                "gloss": definition if len(definition) <= GLOSS_CHARS else definition[:GLOSS_CHARS - 1].rstrip() + "…",
                "ipas": listed,
            }
            if not any(e["word"] == entry["word"] and e["pos"] == entry["pos"] and e["ipas"] == listed for e in out):
                out.append(entry)
    return out


def block(found: Iterable[Found], language: str) -> str:
    """The block for the request, or `""` when there is nothing to show.

    Nothing for Chinese. Mandarin's `ipa` is `null`, derived from the reading; a Chinese entry mixes Mandarin,
    Cantonese, Hokkien and Wu transcriptions with no variety tag; the measurement left Chinese out.
    """
    if _chinese(language):
        return ""
    shown = entries(found)
    if not shown:
        return ""
    lines = [HEADING]
    for entry in shown:
        label = ": ".join(x for x in (entry["pos"], entry["gloss"]) if x)
        lines.append(f"- {entry['word']}" + (f" ({label})" if label else "") + ": " + ", ".join(entry["ipas"]))
    return "\n".join(lines)
