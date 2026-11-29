"""What is left when a language's regular notation differences are taken out.

A transcriber's convention (tr `a` for Wiktionary's `ɑ`) changes the same phone in many words; an error
changes it in one. So phones are aligned over every word of a vocabulary against Wiktionary's, and a
draft phone that goes to one other phone in most of its alignments is written as that phone before the
comparison. Nothing names a language: the table is learnt, reported in the README and the owner's to
question (a consistent error of the composer's would be learnt away too).
"""

from __future__ import annotations

import collections

from acervo.services.capture.dictionary_check import _VOWELS, phones

MIN_COUNT, MIN_SHARE = 6, 0.6
MERGE_COUNT, MERGE_SHARE = 10, 0.25


def align(said: list[str], reference: list[str]) -> list[tuple[str | None, str | None]]:
    n, m = len(said), len(reference)
    cost = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 or j == 0:
                cost[i][j] = i + j
                continue
            cost[i][j] = min(cost[i - 1][j] + 1, cost[i][j - 1] + 1,
                             cost[i - 1][j - 1] + (said[i - 1] != reference[j - 1]))
    pairs, i, j = [], n, m
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (said[i - 1] != reference[j - 1]):
            pairs.append((said[i - 1], reference[j - 1])); i, j = i - 1, j - 1
        elif i and cost[i][j] == cost[i - 1][j] + 1:
            pairs.append((said[i - 1], None)); i -= 1
        else:
            pairs.append((None, reference[j - 1])); j -= 1
    return pairs[::-1]


def learn(pairs: list[tuple[list[str], list[str]]]) -> dict[str, str]:
    """phone -> the phone standing for its class, for phones a vocabulary writes two ways: a draft phone
    Wiktionary writes otherwise in most of its alignments, or often enough in both that it is a notation
    mixed freely (tr `a` beside `ɑ`, el `ɾ` beside `r`). A class applies to both sides of a comparison."""
    seen: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for said, reference in pairs:
        if abs(len(said) - len(reference)) > 2:
            continue
        for a, b in align(said, reference):
            if a is not None and b is not None:
                seen[a][b] += 1
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.get(x, x) != x:
            x = parent[x]
        return x

    for phone, counted in sorted(seen.items()):
        total = sum(counted.values())
        for other, count in counted.items():
            if other == phone:
                continue
            share = count / total
            if (count >= MIN_COUNT and share >= MIN_SHARE) or (count >= MERGE_COUNT and share >= MERGE_SHARE):
                parent[find(phone)] = find(other)
    return {phone: find(phone) for phone in set(seen) | set(parent) if find(phone) != phone}


def stressed_vowel(transcription: str) -> tuple[int, int] | None:
    """`(index of the stressed vowel among the vowels, vowels)`, when primary stress is marked."""
    position, seen, mark = 0, 0, None
    stressed_at = None
    # phones() flags the phone after a stress mark; the stressed vowel is the first vowel from there.
    pending = False
    sequence = phones(transcription.replace("ˌ", ""))
    for phone, stressed in sequence:
        if stressed:
            pending = True
        if phone[0] in _VOWELS:
            if pending and stressed_at is None:
                stressed_at, pending = seen, False
            seen += 1
    return (stressed_at, seen) if stressed_at is not None else None
