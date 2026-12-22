"""Whether a take said its text: four rules, each settled by its own measurement.

**`leaked`, a loop line that spoke its direction** (`experiments/take-verification/`). A loop's voice is
told how to sound, and now and then it says part of that instead of, or after, its text: «to provide
**more**» for a host "offering more food". So the text is aligned to the closest run of the
transcript's words, and the take counts as wrong when a word *outside* that run is a word of the
direction it was sent. An exclamation around the word is the emotion the direction asked for, and it is
never in the direction, so the rule needs no list of them in any language.

**`unheard`, a loop line whose text is not heard at all** (`experiments/said-otherwise/`): «F you!» for
«angry», a sigh for «sad». Even the closest stretch of the transcript is most of the text away. A laugh
or a sigh *in place of* the word counts, since the word is what the line is there to teach; around the
word it does not.

**`changed`, a word or an example with one word said as a longer one** (the same experiment): «пол»
read as «половину». Only for recordings made unattended by `scripts/starter/record.py`.

**`added`, a story passage or a loop line that went on in words of its own**: a run of words outside the
text's stretch is wrong, whatever they are. A passage is narration, so it has no exclamation of its own
to allow for, and the faults it has are words of no list — a voice that finished an unfinished sentence
with words of its own, and a voice that read its direction aloud in the story's language, which Whisper
writes in that language («con un hint de defianza»), so `leaked` matches none of it
(`experiments/story-fragments/`). A loop line does have exclamations, and they stay under the limit:
of 7,884 lines it fires on 18 the other two rules pass, most of them the direction said in translation.

The sets and functions below are the experiments' own (`take-verification/check.py`, `sweep.leak`;
`story-fragments/`; `said-otherwise/rules.py`), so what ships is what was measured. Changing them is a
new measurement, not an edit.
"""

from __future__ import annotations

import re
import unicodedata

from opencc import OpenCC

# Words that say an instruction was read out, in English or the line's own language: the accent
# vocabulary the expressive-voice experiment collected, and the director note LexiBeat sends with
# every take ("Speak warmly, as if teaching someone, but clearly, at a natural pace, with a natural
# pitch range.").
GIVEAWAYS = frozenset({
    "acento", "accent", "argentina", "argentino", "argentine", "españa", "spain", "castilian",
    "castellano", "british", "american", "native", "speaker", "sounding", "direction", "акцент",
    "tone", "calm", "speak", "clearly", "pace", "pitch", "warmly", "teaching", "slowly", "naturally",
})
# Words of a direction that a line may well say on its own account.
STOP = frozenset({
    "this", "that", "with", "from", "aloud", "read", "would", "words", "sentence", "text", "keep",
    "explain", "drop", "translate", "story", "passage", "short", "like", "the", "and", "but", "someone",
    "range", "natural", "slightly", "lower", "higher", "faster",
})

_simplified = OpenCC("t2s").convert


def plain(text: str) -> list[str]:
    """Words, lowercased, accents and punctuation gone, ё read as е."""
    folded = unicodedata.normalize("NFKD", text.lower())
    folded = "".join(c for c in folded if not unicodedata.combining(c)).replace("ё", "е")
    return re.findall(r"[\w']+", folded)


# Scripts that put no space between words, by the first word of a letter's Unicode name. A text in
# one is compared by character, as Chinese is: split at spaces it would be one word.
_UNSPACED = frozenset({"CJK", "HIRAGANA", "KATAKANA", "THAI", "LAO", "KHMER", "MYANMAR", "TIBETAN"})


def scripts(text: str) -> set[str]:
    """The scripts `text`'s letters are written in, by the first word of each letter's Unicode name
    (`LATIN`, `DEVANAGARI`, `ARABIC`, `CJK`), so a transcript can be told apart from a text it
    cannot be compared with. Decided by the letters, as `by_character` is, never by a language list."""
    return {unicodedata.name(c, "").split(" ")[0] for c in text if c.isalpha()} - {""}


def by_character(text: str, language: str) -> bool:
    """Whether `text` is compared character by character: Chinese, and any text written mostly in a
    script with no spaces between its words. Decided by the script rather than by a list of
    languages, so a language nobody has listed is still compared the way it is written."""
    if language == "zh":
        return True
    letters = [c for c in text if c.isalpha()]
    unspaced = sum(1 for c in letters if unicodedata.name(c, "").split(" ")[0] in _UNSPACED)
    return bool(letters) and 2 * unspaced > len(letters)


def chars(words: list[str], language: str, by_char: bool = False) -> str:
    """What is compared: words joined, or characters — for Chinese in simplified form, since Whisper
    writes 圖書館 for a text that says 图书馆."""
    if language == "zh":
        return _simplified("".join(words))
    return "".join(words) if by_char else " ".join(words)


def distance(a: str, b: str) -> int:
    """Levenshtein, characters."""
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def around(heard: str, text: str, language: str) -> list[str]:
    """The words of the transcript outside the closest run of it to the text, folded.

    Only runs of about the text's own length can be the text: a run twice as long costs at least the
    text's length in insertions, which the empty run already beats. Without the bound twenty «ha»s
    would be hundreds of alignments.
    """
    by_char = by_character(text, language)
    pieces = list(heard.strip()) if by_char else heard.split()
    folded = [chars(plain(piece), language, by_char) for piece in pieces]
    wanted = chars(plain(text), language, by_char)
    joiner = "" if by_char else " "
    best = (distance(wanted, ""), 0, 0)
    size = len(wanted) if by_char else max(1, len(wanted.split()))
    longest = 2 * size + 2
    for start in range(len(pieces)):
        for end in range(start + 1, min(len(pieces), start + longest) + 1):
            span = joiner.join(piece for piece in folded[start:end] if piece)
            best = min(best, (distance(wanted, span), start, end), key=lambda b: (b[0], -(b[2] - b[1])))
    _, start, end = best
    return [piece for piece in folded[:start] + folded[end:] if piece]


def leaked(heard: str, text: str, direction: str, language: str) -> list[str]:
    """The words of `direction` heard around `text`, sorted; empty when the take is right.

    `language` is a primary subtag (`es`, not `es-AR`): it decides only whether Chinese is compared
    in simplified characters.
    """
    asked = {word for word in plain(direction) if len(word) >= 3 and word not in STOP} | GIVEAWAYS
    said = set(plain(text))
    return sorted({word for word in around(heard, text, language) if word in asked and word not in said})


# How much a story passage may be heard to say outside its own stretch. Of the 388 stored passages
# one is heard with a word outside it and the rest with none; of 519 new takes, three wrong ones added
# exactly three words («…, seguirán con todo.») and one right one was heard so badly — a shouted line in
# an Argentine accent — that it reached three too, which costs one more take. The voice that finished
# a sentence on its own added fifteen. By character, six — about three words of Chinese — which no
# measurement has set yet: no story has been recorded in a language written without spaces.
MORE_WORDS = 3
MORE_CHARACTERS = 6


def added(heard: str, text: str, language: str) -> list[str]:
    """What a take said beyond its text, folded; empty when that is too little to be wrong."""
    outside = around(heard, text, language)
    limit = MORE_CHARACTERS if by_character(text, language) else MORE_WORDS
    return outside if len(outside) >= limit else []


# ── a loop line whose text is not heard ─────────────────────────────────────

# How far the closest stretch of the transcript may be from the text, as a share of the text's letters.
# Of the loop lines judged by ear, 0.6 catches 41 wrong ones and 0.8 catches 19; 0.6 also fires on about
# one right line in a hundred, which costs that line one more take.
UNHEARD = 0.6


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
    """Whether the transcript can be held against the text letter by letter: not when one writes in
    digits what the other spells («13!» for «thirteen»), nor when it lacks a script of the text (kana for
    a Japanese text's kanji). A silent take is comparable: nothing was heard."""
    if bool(re.search(r"\d", heard)) != bool(re.search(r"\d", text)) and heard.strip():
        return False
    said, wanted = scripts(heard), scripts(text)
    return not said or not wanted - said


def _pieces(text: str, language: str) -> list[str]:
    folded = (chars(plain(piece), language, True) for piece in text.split())
    return [piece for piece in folded if piece]


def _run_distance(text: str, pieces: list[str], words: int) -> int:
    """The edit distance from `text`, `words` long, to the closest run of whole heard words, joined."""
    return min((distance(text, "".join(pieces[i:j]))
                for i in range(len(pieces)) for j in range(i + 1, min(len(pieces), i + 2 * words + 2) + 1)),
               default=len(text))


def unheard(heard: str, text: str, language: str) -> float | None:
    """How far the take is from its text, as a share of the text's letters, when that is far enough to
    say the text was not spoken; None when it was, or when the two cannot be compared.

    Compared without spaces, so a word Whisper splits or joins costs nothing. A transcript with
    `MORE_WORDS` words more than the text is another matter: some stretch of a sentence's letters is
    always near a short word («explain **any w**ords» is two letters from "angry"), so there the text must
    be near a run of whole words, still joined. In a script written without spaces a word is one or two characters, and a homophone («接到» for «街道») is as far away as
    another word, so there the take must also be silent or say `MORE_CHARACTERS` beyond the text."""
    wanted, said = chars(plain(text), language, True), chars(plain(heard), language, True)
    if not wanted or not comparable(heard, text):
        return None
    if said and by_character(text, language) and len(said) - len(wanted) < MORE_CHARACTERS:
        return None
    if not by_character(text, language) and len(plain(heard)) - len(plain(text)) >= MORE_WORDS:
        nearest = _run_distance(wanted, _pieces(heard, language), len(plain(text)))
    else:
        nearest = substring_distance(wanted, said)
    score = nearest / len(wanted)
    return score if score >= UNHEARD else None


# ── a word said as a longer one ─────────────────────────────────────────────

# Letters (characters, in a script written without spaces) a heard word may have beyond the word it
# stands for. Four catches the three takes known wrong and fires on none of the other 1,364 Russian ones.
LONGER = 4
# What joining two pieces costs over a plain pair, so a tie keeps them apart.
_MERGE = 0.01


def _aligned(heard: str, text: str, language: str) -> list[tuple[str, str]]:
    """The text's words paired with the heard ones that stand for them, from the first to the last.

    Two words may stand for one and one for two, since Whisper runs a preposition into the next word
    («на столе» → «настали»). Every heard word costs its letters wherever it falls: with free ends the
    alignment would drop a word rather than pair it with a longer one. What comes before the first word
    or after the last is left out: that is `added`'s."""
    t, h = _pieces(text, language), _pieces(heard, language)
    n, m = len(t), len(h)
    cost = [[float("inf")] * (m + 1) for _ in range(n + 1)]
    back = [[(0, 0)] * (m + 1) for _ in range(n + 1)]
    cost[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            for di, dj in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2)):
                if i + di > n or j + dj > m:
                    continue
                step = distance("".join(t[i:i + di]), "".join(h[j:j + dj])) + (_MERGE if di + dj == 3 else 0)
                if cost[i][j] + step < cost[i + di][j + dj]:
                    cost[i + di][j + dj] = cost[i][j] + step
                    back[i + di][j + dj] = (di, dj)
    i, j, pairs = n, m, []
    while i or j:
        di, dj = back[i][j]
        pairs.append(("".join(t[i - di:i]), "".join(h[j - dj:j])))
        i, j = i - di, j - dj
    pairs.reverse()
    while pairs and not pairs[0][0]:
        pairs.pop(0)
    while pairs and not pairs[-1][0]:
        pairs.pop()
    return pairs


def _inserted(heard: str, text: str, language: str) -> list[str]:
    """For a text written without spaces: the runs of characters inside the closest stretch of the
    transcript that stand for none of the text's."""
    t, s = chars(plain(text), language, True), chars(plain(heard), language, True)
    n, m = len(t), len(s)
    cost = [[0] * (m + 1)] + [[i] + [0] * m for i in range(1, n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost[i][j] = min(cost[i - 1][j] + 1, cost[i][j - 1] + 1, cost[i - 1][j - 1] + (t[i - 1] != s[j - 1]))
    i, j, runs, run = n, min(range(m + 1), key=lambda end: (cost[n][end], -end)), [], ""
    while i > 0:
        if j > 0 and cost[i][j] == cost[i - 1][j - 1] + (t[i - 1] != s[j - 1]):
            i, j, ended = i - 1, j - 1, True
        elif cost[i][j] == cost[i - 1][j] + 1:
            i, ended = i - 1, True
        else:
            j, run, ended = j - 1, s[j - 1] + run, False
        if ended and run:
            runs.append(run)
            run = ""
    return runs[::-1]


def changed(heard: str, text: str, language: str) -> list[str]:
    """Each word said as a longer one, `text→heard`, or `+heard` for one said between two of the text's;
    empty when the take is right or cannot be compared."""
    if not comparable(heard, text):
        return []
    if by_character(text, language):
        return [f"+{run}" for run in _inserted(heard, text, language) if len(run) >= LONGER]
    return [f"{word}→{said}" if word else f"+{said}"
            for word, said in _aligned(heard, text, language) if len(said) - len(word) >= LONGER]
