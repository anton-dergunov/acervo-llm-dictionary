"""What compose writes as `ipa` for common Persian and Hebrew words, with their dictionary and without it.

    .venv/bin/python experiments/computed-readings/compose_sample.py    # 200 calls on the free key, resumable

The readings of the two languages come from the word's `ipa`, and neither has a starter to measure on, so
this asks the production model exactly what compose asks (`compose_parts`) about 50 everyday words of each.
`dictionary` shows it Wiktionary's transcriptions, as a server with the dictionary installed does; `none`
does not. Raw replies go to `compose_sample.jsonl`, which `measure.ts` reads. The free tier allows 15 calls a
minute, so a full run takes about 15 minutes.
"""

from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from acervo.models import call
from acervo.models.errors import ProviderUnavailable
from acervo.models.local import load_local
from acervo.services.capture.compose import compose_parts

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "compose_sample.jsonl"
PROVIDER, MODEL = "gemini-api", "gemini-3.1-flash-lite"
SECONDS_BETWEEN = 4.3
ARMS = {"dictionary": ROOT / "data" / "dictionaries" / "out", "none": HERE / "no-dictionaries"}
REGION = {"fa": "IR", "he": "IL"}
WORDS = {
    "fa": {
        "noun": "کتاب خانه آب نان مادر پدر دوست شهر خیابان ماشین درخت گل گربه سگ مدرسه معلم دست چشم سر قلب روز شب هفته "
                "پول بازار قلم غذا چای میوه باغ وقت صبح دختر پسر",
        "verb": "رفتن آمدن خوردن نوشتن خواندن گفتن دیدن خریدن",
        "adj": "بزرگ کوچک خوب سرد گرم خوشحال قشنگ جدید",
    },
    "he": {
        "noun": "ספר בית מים לחם אמא אבא חבר עיר רחוב מכונית עץ פרח חתול כלב מורה יד עין ראש לב יום לילה שבוע כסף שוק "
                "עיפרון אוכל תה פרי זמן בוקר ילדה ילד שלום משפחה",
        "verb": "הלך בא אכל כתב קרא אמר ראה קנה",
        "adj": "גדול קטן טוב קר חם שמח יפה חדש",
    },
}


def main() -> None:
    provider, lock = load_local().find(PROVIDER), threading.Lock()
    done = {(row["language"], row["arm"], row["word"]) for row in map(json.loads, OUT.read_text().splitlines())} \
        if OUT.exists() else set()
    # Both arms of a word together, so a run that stops early has compared something.
    jobs = [(language, arm, word, pos) for language, listed in WORDS.items() for pos, words in listed.items()
            for word in words.split() for arm in ARMS]
    jobs = [job for job in jobs if job[:2] + (job[2],) not in done]
    print(len(jobs), "calls to make", flush=True)
    started = time.monotonic()

    def one(numbered: tuple[int, tuple[str, str, str, str]]) -> None:
        place, (language, arm, word, pos) = numbered
        vocabulary = {"language": language, "definitionLang": "en", "glossLangs": ["en"], "notesLang": "en",
                      "level": "A2", "region": REGION[language]}
        resolution = {"language": language, "headword": word, "lemma": word, "pos": pos, "sentences": []}
        system, user, _ = compose_parts(ROOT / "prompts", ARMS[arm], resolution, {"topics": [], "note": ""}, vocabulary, [])
        time.sleep(max(0.0, started + place * SECONDS_BETWEEN - time.monotonic()))
        for attempt in range(6):
            try:
                answer = call.text(user, row=provider, model=MODEL, system=system, as_json=True).parsed or {}
                break
            except ProviderUnavailable as error:
                print(f"{word} {arm}: {error.reason}", flush=True)
                time.sleep(15 * (attempt + 1))
        else:
            return
        row = {"language": language, "arm": arm, "word": word, "pos": pos, "model": MODEL,
               **{field: answer.get(field) for field in ("headword", "lemma", "reading", "ipa")}}
        with lock, OUT.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, enumerate(jobs)))
    print("done", flush=True)


if __name__ == "__main__":
    main()
