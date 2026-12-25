"""Record Vision's answer once for each photo and set of hints, through the shipped OCR route.

    .venv/bin/python experiments/photo-capture-cjk/record.py [--provider vertex]

Two sets of hints: the page's own language, and those of an owner with five vocabularies. One unit of the free thousand
for each photo and set; an answer already recorded is not asked for again. Kept whole except for per-character
confidences, and with the character outlines, which is how a tap is placed on a character.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from acervo.models import call, google_vision
from acervo.models.local import load_local
from acervo.services.photo import prepare
from common import photos, spanish

HINTS = {"own": None, "mixed": ["es", "en", "zh", "ja", "ko"]}


def trimmed(answer: dict) -> dict:
    pages = []
    for page in (answer.get("fullTextAnnotation") or {}).get("pages") or []:
        blocks = []
        for block in page.get("blocks") or []:
            blocks.append({"paragraphs": [{"words": [{
                "boundingBox": {"vertices": word.get("boundingBox", {}).get("vertices", [])},
                "confidence": round(word.get("confidence", 0.0), 3),
                **({"property": {"detectedLanguages": word["property"]["detectedLanguages"]}}
                   if (word.get("property") or {}).get("detectedLanguages") else {}),
                "symbols": [{"text": symbol.get("text", ""),
                             "boundingBox": {"vertices": symbol.get("boundingBox", {}).get("vertices", [])},
                             **({"property": {"detectedBreak": symbol["property"]["detectedBreak"]}}
                                if (symbol.get("property") or {}).get("detectedBreak") else {})}
                            for symbol in word.get("symbols") or []],
            } for word in paragraph.get("words") or []]} for paragraph in block.get("paragraphs") or []]})
        pages.append({"property": {"detectedLanguages": (page.get("property") or {}).get("detectedLanguages", [])},
                      "width": page.get("width"), "height": page.get("height"), "blocks": blocks})
    return {"fullTextAnnotation": {"pages": pages}}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default="vertex")
    row = load_local().find(parser.parse_args().provider)
    shipped = google_vision.parse

    def one(asked) -> str:
        photo, hints = asked
        data, *_ = prepare(photo.path.read_bytes())
        result = call.ocr(data, row=row, language_hints=HINTS[hints] or [photo.language], timeout=40)
        raw = _raw.pop(id(result.words[0])) if result.words else {}
        target = photo.recording(hints)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(trimmed(raw), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        return f"{target.name}: {len(result.words)} words, {"/".join(result.languages)}, {result.answer.seconds:.2f}s"

    _raw: dict[int, dict] = {}

    def keeping(answer):  # the shipped reader, with Vision's own answer kept beside what it made of it
        read = shipped(answer)
        if read[0]:
            _raw[id(read[0][0])] = answer
        return read

    google_vision.parse = keeping
    wanted = [(photo, hints) for photo in photos() for hints in HINTS] + [(photo, "own") for photo in spanish()]
    wanted = [(photo, hints) for photo, hints in wanted if not photo.recording(hints).exists()]
    print(len(wanted), "to ask", flush=True)
    with ThreadPoolExecutor(6) as pool:
        for line in pool.map(one, wanted):
            print(line, flush=True)


if __name__ == "__main__":
    main()
