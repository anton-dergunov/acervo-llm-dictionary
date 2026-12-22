"""The two candidate rules, as pure functions of (transcript, text, language), thresholds as parameters.

Built on `acervo.hearing.rule` — `plain` folding, `chars` (Chinese in simplified characters),
`by_character` (a script written without spaces), `scripts`, `distance` — so whichever survives can
be copied into it unchanged.

**`unheard`** (a loop take that says something else than its text): the text and the transcript are
compared without spaces, so a word Whisper splits («hazel nut») or joins («elasco») costs nothing, and
the take is suspect when even the closest stretch of the transcript is most of the text away. It cannot
compare — and says None — when Whisper wrote digits the text does not have («13!» for «thirteen»), or
when a script of the text is missing from the transcript (Whisper writes kana for a Japanese text's
kanji): decided by the letters, never by a list of languages.

**`changed`** (a word or example take with one word said differently): the text's words are aligned to
the transcript's, each a whitespace piece folded whole, so «Работа-прайс» stays one piece. Two
neighbouring pieces may stand for one (Whisper runs a preposition into the next word, «на столе» →
«настали») and one for two. What lies before or after the aligned stretch is free — that is
`hearing.added`'s business. A pair counts against the take when the heard piece is `k` letters or more
longer than the text's («пол» → «половину») or unlike it (distance at least `theta` of the longer).
A heard piece inside the stretch with no text piece of its own counts when it is `k` letters or more.
A text written without spaces is aligned by character instead, and counts against the take a run of
`m` characters or more heard inside its stretch beyond the text.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from acervo.hearing.rule import by_character, chars, distance, plain, scripts  # noqa: E402

_DIGIT = re.compile(r"\d")


def substring_distance(text: str, heard: str) -> int:
    """The edit distance from `text` to the closest substring of `heard`."""
    previous = [0] * (len(heard) + 1)
    for i, x in enumerate(text, 1):
        current = [i]
        for j, y in enumerate(heard, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return min(previous)


def comparable(heard: str, text: str) -> bool:
    """Whether the transcript can be held against the text at all."""
    if _DIGIT.search(heard) and not _DIGIT.search(text):
        return False
    said, wanted = scripts(heard), scripts(text)
    return not (wanted - said) or not said


def unheard_score(heard: str, text: str, language: str) -> float | None:
    """How far the closest stretch of the transcript is from the text, as a share of the text's
    letters (0 when said, 1 when nothing of it is heard); None when the two cannot be compared."""
    wanted = chars(plain(text), language, True)
    if not wanted or not comparable(heard, text):
        return None
    said = chars(plain(heard), language, True)
    return substring_distance(wanted, said) / len(wanted)


def unheard(heard: str, text: str, language: str, tau: float) -> bool:
    score = unheard_score(heard, text, language)
    return score is not None and score >= tau


# ── changed ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Pair:
    """One step of the alignment: text pieces and the heard pieces that stand for them, joined."""
    text: str
    heard: str


def pieces(text: str, language: str) -> list[str]:
    folded = (chars(plain(piece), language, True) for piece in text.split())
    return [piece for piece in folded if piece]


MERGE = 0.01


def align_words(heard: str, text: str, language: str) -> list[Pair]:
    """The text's pieces aligned to the transcript's; the steps from the first text piece to the last.

    Every transcript piece costs its letters wherever it falls, the ends included: with free ends the
    alignment would rather drop a text piece than pair it with a longer one («пол» heard «половину»
    is cheaper unheard). A piece before the first or after the last text piece is still left out of
    what is returned, since words around the text are `hearing.added`'s. A merge costs a little more
    than a plain pair, so a tie keeps pieces apart."""
    t, h = pieces(text, language), pieces(heard, language)
    n, m = len(t), len(h)
    inf = float("inf")
    # cost[i][j]: text[:i] aligned, transcript[:j] used.
    cost = [[inf] * (m + 1) for _ in range(n + 1)]
    back: list[list[tuple[int, int] | None]] = [[None] * (m + 1) for _ in range(n + 1)]
    cost[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            here = cost[i][j]
            if here == inf:
                continue
            steps = []
            if i < n:
                steps.append((1, 0, len(t[i])))                               # text piece unheard
            if j < m:
                steps.append((0, 1, len(h[j])))                               # heard piece alone
            if i < n and j < m:
                steps.append((1, 1, distance(t[i], h[j])))
            if i + 1 < n and j < m:
                steps.append((2, 1, distance(t[i] + t[i + 1], h[j]) + MERGE))
            if i < n and j + 1 < m:
                steps.append((1, 2, distance(t[i], h[j] + h[j + 1]) + MERGE))
            for di, dj, extra in steps:
                if here + extra < cost[i + di][j + dj]:
                    cost[i + di][j + dj] = here + extra
                    back[i + di][j + dj] = (di, dj)
    i, j, pairs = n, m, []
    while i > 0 or j > 0:
        di, dj = back[i][j]  # type: ignore[misc]
        pairs.append(Pair("".join(t[i - di:i]), "".join(h[j - dj:j])))
        i, j = i - di, j - dj
    pairs.reverse()
    while pairs and not pairs[0].text:
        pairs.pop(0)
    while pairs and not pairs[-1].text:
        pairs.pop()
    return pairs


def align_characters(heard: str, text: str, language: str) -> list[str]:
    """For a text written without spaces: the runs of transcript characters inside the closest stretch
    that stand for no character of the text."""
    t = chars(plain(text), language, True)
    s = chars(plain(heard), language, True)
    n, m = len(t), len(s)
    cost = [[0] * (m + 1)] + [[i] + [0] * m for i in range(1, n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost[i][j] = min(cost[i - 1][j] + 1, cost[i][j - 1] + 1, cost[i - 1][j - 1] + (t[i - 1] != s[j - 1]))
    j = min(range(m + 1), key=lambda end: (cost[n][end], -end))
    i, ops = n, []
    while i > 0:
        if j > 0 and cost[i][j] == cost[i - 1][j - 1] + (t[i - 1] != s[j - 1]):
            ops.append(("=" if t[i - 1] == s[j - 1] else "~", s[j - 1]))
            i, j = i - 1, j - 1
        elif cost[i][j] == cost[i - 1][j] + 1:
            ops.append(("-", ""))
            i -= 1
        else:
            ops.append(("+", s[j - 1]))
            j -= 1
    ops.reverse()
    runs, current = [], ""
    for op, ch in ops:
        if op == "+":
            current += ch
        else:
            if current:
                runs.append(current)
            current = ""
    if current:
        runs.append(current)
    return runs


def word_faults(pairs: list[Pair], k: int, theta: float) -> list[str]:
    """`text→heard` for each step that counts against the take."""
    found = []
    for pair in pairs:
        if not pair.text:
            if len(pair.heard) >= k:
                found.append(f"+{pair.heard}")
            continue
        if not pair.heard or pair.heard == pair.text:
            continue
        longer = len(pair.heard) - len(pair.text) >= k
        unlike = distance(pair.text, pair.heard) / max(len(pair.text), len(pair.heard)) >= theta
        if longer or unlike:
            found.append(f"{pair.text}→{pair.heard}")
    return found


def changed(heard: str, text: str, language: str, k: int, theta: float, m: int) -> list[str]:
    """What the take said differently, `text→heard` (or `+heard`); empty when right."""
    if not comparable(heard, text):
        return []
    if by_character(text, language):
        return [f"+{run}" for run in align_characters(heard, text, language) if len(run) >= m]
    return word_faults(align_words(heard, text, language), k, theta)


def letters(text: str) -> int:
    return sum(1 for c in unicodedata.normalize("NFC", text) if c.isalpha())
