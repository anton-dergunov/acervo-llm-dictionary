"""Listening to a recording before it is kept: what was heard, and whether it said its text.

Audio, a language, the text asked for and the direction it was asked in; a transcript back, with what
each rule of `hearing/rule.py` found in it: the words of the direction around the text and whether the
text is missing altogether (`leaked`, `unheard`: a loop line), a run of any words around it (`added`: a
story passage or a loop line), and a word said as a longer one (`changed`: a starter's recordings). It knows nothing of whose recording it is, where it is kept or what is done
about it — the binding layer decides that: `services/pronunciations.py` for a loop take and
`services/story_audio.py` for a story passage (`docs/features/pronunciation.md`).
"""

from __future__ import annotations

from dataclasses import dataclass

from acervo.hearing.ear import Transcriber, shared, use
from acervo.hearing.rule import added, changed, leaked, scripts, unheard

__all__ = ["Heard", "OtherScript", "Transcriber", "check", "shared", "use"]


class OtherScript(Exception):
    """The transcript is written in a script the text is not, so the two cannot be compared: Whisper,
    told Hindi, writes what it hears in Urdu's script as often as not. Comparing them would find every
    word outside the text. It is a check that could not run, and the caller lets the take through."""


@dataclass(frozen=True)
class Heard:
    heard: str
    leaked: tuple[str, ...]
    added: tuple[str, ...] = ()
    unheard: float | None = None     # how far from its text, when far enough to say it was not spoken
    changed: tuple[str, ...] = ()


def check(transcriber: Transcriber, audio: bytes, language: str, text: str, direction: str) -> Heard:
    """Transcribe `audio` and apply the rules. `language` may be a full tag; Whisper is told its
    primary subtag. Raises whatever the transcriber raises, and `OtherScript` for a transcript that
    cannot be compared with the text: a check that cannot run is the caller's to report."""
    primary = language.split("-")[0].lower()
    heard = transcriber.hear(audio, primary)
    said, wanted = scripts(heard), scripts(text)
    if said and wanted and not said & wanted:
        raise OtherScript(f"heard in {', '.join(sorted(said))}, the text is in {', '.join(sorted(wanted))}")
    return Heard(heard=heard, leaked=tuple(leaked(heard, text, direction, primary)),
                 added=tuple(added(heard, text, primary)), unheard=unheard(heard, text, primary),
                 changed=tuple(changed(heard, text, primary)))
