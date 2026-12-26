"""How common a word is in everyday use, as a Zipf figure: 7 for "the", 1 for a word met once in a
hundred million.

The figures are wordfreq's (code Apache-2.0, word lists CC BY-SA 4.0), which blends subtitles,
Wikipedia, books, news and the web for about forty languages. A make dialog orders words by this when
the owner asks for the rare ones, so it is one number per headword and nothing else.

**A headword is looked up as it is written.** wordfreq tokenises a phrase and combines its parts, and
an article is too common to move the figure: "el muro" and "muro" both answer 4.45. So there is no
article stripping here to keep in step with anything.

**A language with no list is not covered, and says so.** Chinese is cut into words by `jieba`, Japanese
and Korean by MeCab with a dictionary each; all are in `requirements/service.txt`.

**Not on the list is not always the rarest.** A long list goes down to Zipf 1, so a word it lacks is
rarer than anything on it, and answers 0. A short list stops at Zipf 3, and lacks everyday words too:
Greek has no νόστιμος (*tasty*), Hindi no चाहना (*to want*). There the answer is None, not known,
because 0 would put them before every word that really is rare.

**A Korean verb is looked up by its stem as well.** The list holds stems, since MeCab cuts the ending
다 off; but it leaves some of the shortest and commonest verbs whole, and 가다 (*go*) answers 0 and
크다 (*big*) 3.3. So one word ending in 다 takes the higher of its own figure and its stem's. MeCab
calls those verbs nouns, so a real noun in 다 cannot be told apart and may read as commoner than it is
(수다, *chatter*): a few rare nouns missed, rather than the commonest verbs offered as rare.

Stands alone — imports nothing of Acervo's — like the other pipeline packages; `services/rarity.py`
is what knows whose words these are.
"""

from __future__ import annotations

import unicodedata
from functools import cache

# wordfreq is imported by the functions that ask it something: it takes a fifth of a second to load, which
# every start of the server would pay for a question few of them get.

# A word to ask whether the language has a list at all. Only a missing list is an answer: a tokeniser
# that is not installed is a broken image, and raises rather than passing for a language with no list.
_PROBE = "a"


@cache
def covers(language: str) -> bool:
    """Whether this language's words can be given a frequency."""
    from wordfreq import zipf_frequency

    try:
        zipf_frequency(_PROBE, _base(language))
    except LookupError:
        return False
    return True


def zipf(text: str, language: str) -> float | None:
    """How common `text` is, from 0 (rarer than a long list goes) to about 8, or None for a word a
    short list does not hold. Call `covers` first: an uncovered language raises."""
    from wordfreq import zipf_frequency

    base = _base(language)
    figure = float(zipf_frequency(text, base))
    if base == "ko":
        figure = max(figure, _korean_stem(text))
    return None if figure == 0 and not _long_list(base) else figure


def _korean_stem(text: str) -> float:
    """The figure of a dictionary form's stem, or 0: 가 for 가다."""
    from wordfreq import freq_to_zipf, get_frequency_dict

    word = unicodedata.normalize("NFC", text).strip()
    if not word.endswith("다") or " " in word:
        return 0.0
    frequency = get_frequency_dict("ko").get(word[:-1])
    return round(freq_to_zipf(frequency), 2) if frequency else 0.0


@cache
def _long_list(base: str) -> bool:
    from wordfreq import available_languages

    return base in available_languages("large")


def _base(language: str) -> str:
    """wordfreq's lists are per language, not per region: `es-AR` reads Spanish's."""
    return language.split("-")[0].lower()
