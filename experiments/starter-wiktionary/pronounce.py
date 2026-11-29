"""What eSpeak NG says for every starter headword: the second source for words Wiktionary cannot check.

    .venv/bin/python experiments/starter-wiktionary/pronounce.py

eSpeak NG is GPL and runs here as a laptop tool only. A headword is read without its article, as the
drafts transcribe it; a Japanese one by its kana, since eSpeak cannot read kanji. Writes
`results/espeak.jsonl`: raw output, and the output with eSpeak's own notation evened out by
`espeak_notation.json`, which holds notation facts only (a digit for a tone, `t-` for a tense stop) and
nothing about any word.
"""

from __future__ import annotations

import json
import re
import subprocess

from common import RESULTS, VOCABULARIES, drafts

CONFIG = json.loads((RESULTS.parent / "espeak_notation.json").read_text(encoding="utf-8"))
ARTICLES = {
    "de": "der|die|das", "nl": "de|het", "es": "el|la|los|las", "pt": "o|a|os|as", "el": "ο|η|το|οι|τα",
    "fr": "le|la|les|l['’]", "it": "il|lo|la|i|gli|le|l['’]",
}


def spoken(vocabulary: str, draft: dict) -> str:
    """The text a reader says for this word: its kana, or its headword without the article."""
    if vocabulary == "ja-JP":
        return draft["reading"] or draft["headword"]
    text = draft["headword"]
    if vocabulary == "ar":
        # eSpeak drops the vowel written after a shadda unless the shadda comes first.
        return re.sub("([ً-ْ])ّ", "ّ\\1", text)
    articles = ARTICLES.get(vocabulary.split("-")[0])
    if draft["pos"] == "noun" and articles:
        bare = re.sub(rf"^(?:(?:{articles})(?:\s+|(?<=['’])))", "", text, flags=re.I)
        return bare or text
    return text


def notation(vocabulary: str, raw: str) -> str:
    """eSpeak's output with its own spelling of the sounds evened out."""
    out = raw
    for find, put in [*CONFIG["vocabularies"][vocabulary]["rules"], *CONFIG["every"]]:
        out = re.sub(find, put, out)
    return re.sub(r"\s+", " ", out).strip()


def speak(vocabulary: str, texts: list[str]) -> list[str]:
    """One line of phonemes per text; eSpeak may break one text over lines, so each is its own run when the
    batch does not come back line for line."""
    voice = CONFIG["vocabularies"][vocabulary]["voice"]
    command = ["espeak-ng", "-q", "--ipa", "-v", voice]
    run = lambda text: subprocess.run(command, input=text + "\n", capture_output=True, text=True, check=True).stdout
    lines = run("\n".join(texts)).strip("\n").split("\n")
    if len(lines) != len(texts):
        lines = [" ".join(run(text).split("\n")).strip() for text in texts]
    assert len(lines) == len(texts)
    return [line.strip() for line in lines]


def main() -> None:
    with open(RESULTS / "espeak.jsonl", "w", encoding="utf-8") as out:
        for vocabulary in CONFIG["vocabularies"]:
            words = drafts(vocabulary)
            texts = [spoken(vocabulary, w["draft"]) for w in words]
            for word, text, raw in zip(words, texts, speak(vocabulary, texts)):
                out.write(json.dumps({"vocabulary": vocabulary, "key": word["key"], "headword": word["draft"]["headword"],
                                      "spoken": text, "raw": raw, "ipa": notation(vocabulary, raw)}, ensure_ascii=False) + "\n")
            print(vocabulary, len(words))


if __name__ == "__main__":
    main()
