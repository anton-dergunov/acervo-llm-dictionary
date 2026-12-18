"""Plans as the device builds them for `POST /imports`: one parsed draft per word, ids minted on the device.

Shared by the tests of the import itself and of what it brings (pictures, recordings, enrichment).
"""

from __future__ import annotations

import io

from graph_records import vocabulary_id
from PIL import Image

from acervo.domain.ids import new_record_id


def sense_draft(order: int, definition: str, *, images=(), examples=(), language: str = "es") -> dict:
    return {"id": new_record_id(), "order": order, "definition": definition, "definitionLang": language,
            "glosses": [{"lang": "en", "terms": ["word"]}], "domain": None, "emoji": None,
            "examples": list(examples), "images": list(images)}


def example_draft(text: str, **fields) -> dict:
    return {"id": new_record_id(), "text": text, "textLang": "es", "translation": "", "translationLang": "en",
            "origin": "generated", **fields}


def brief(prompt: str = "A hand scratching a back.") -> dict:
    """A picture record as a bundle's word file carries one: its brief, and the model that drew it."""
    return {"id": None, "exampleId": None, "prompt": prompt, "styleId": "oil-painting", "seed": 0,
            "modelId": "gemini-api:gemini-3.5-flash-lite", "promptVersion": "img-v1",
            "imageRef": None, "imageModelId": None}


def word(headword: str = "picar", senses: list[dict] | None = None, *, language: str = "es",
         topics=(), **fields) -> dict:
    """One word of a plan: its draft, every id the device minted for it, and where it goes."""
    senses = senses if senses is not None else [sense_draft(0, "Causar picor.", language=language)]
    draft = {"id": new_record_id(), "language": language, "headword": headword, "lemma": headword, "pos": "verb",
             "status": "active", "notes": [], "topics": list(topics), "attestations": [], "images": [],
             "senses": senses, **fields}
    minted = [draft["id"]] + [one["id"] for one in senses] + [
        example["id"] for one in senses for example in one["examples"]]
    return {"draft": draft, "minted": minted, "vocabularyId": vocabulary_id(language), "pictures": []}


def webp(size=(64, 48)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 120, 40)).save(buffer, format="WEBP", quality=80)
    return buffer.getvalue()


def media_files(server) -> list[str]:
    """Every file under the media directory, leaving out an upload still waiting."""
    return sorted(str(path.relative_to(server.media)) for path in server.media.rglob("*")
                  if path.is_file() and ".imports" not in path.parts)


def waiting(server) -> list[str]:
    """Uploads still waiting beside the media."""
    root = server.media / ".imports"
    return sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.is_file())
