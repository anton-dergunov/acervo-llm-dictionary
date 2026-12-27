"""One converter per source *format family*, not per dictionary.

Ported from `experiments/external-dictionaries/sources.py`, which measured 98.7-100 % of entries
mapping with nothing invented across every format tried (§11.3). That code was written to be
measured rather than shipped, so it is reviewed here rather than copied: the tier is chosen by the
catalogue instead of a call-site flag, entries stream rather than accumulate, and the payload is the
render-only `Entry` of `model.py` rather than an `ArticleDraft`.

A source is field-structured or it is opaque. Field-structured formats get one of the small
converters below and the `fields` tier; everything else goes through PyGlossary to the `html` tier
with no per-source code at all, which is what keeps adding a dictionary to a catalogue row.

PyGlossary is deliberately *not* used for the field-structured formats, even though 5.4.2 has
readers for all of them. Every one of its plugins emits HTML — the wiktextract reader builds an lxml
tree writing `<div class="pos"><font color="green">`, the presentational markup §11.4 says has to be
restyled — and it yields one entry per JSONL line with no headword grouping, so `gratis` would
arrive as separate adjective and adverb entries. Routing kaikki through it would turn the one
load-bearing structured source into an opaque one.
"""

from __future__ import annotations

import gzip
import io
import json
import re
import tarfile
import unicodedata
import zipfile
from difflib import SequenceMatcher
from html import escape
from pathlib import Path
from typing import Callable, Iterator

from .catalogue import CatalogueEntry
from .container import BuildReport, SourceEntry
from .forms import etymologies_of, only_a_form, tables_for
from .model import GENDERS, GRAMMAR_TAGS, REGISTER_TAGS, Entry, Example, Sense, resolve_pos

Converter = Callable[[Path, CatalogueEntry, BuildReport], Iterator[Entry]]


# --------------------------------------------------------------------------------- opening sources

def open_text(path: Path):
    """Sources arrive plain or gzipped; nothing else needs special handling to read line by line."""
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return open(path, "rt", encoding="utf-8")


def open_source_text(path: Path, row: CatalogueEntry):
    """Text for a line-oriented converter, whether the source arrives plain, gzipped or zipped.

    Which of those a dictionary uses is an accident of who publishes it — CC-CEDICT ships a `.gz`
    and CC-Canto ships the same line grammar inside a `.zip` — so the converter should not have to
    care, and the catalogue's `member` option is all that distinguishes them.
    """
    member = row.option("member")
    if member and path.suffix in {".zip", ".tgz", ".tar", ".xz", ".gz"} and path.suffixes[-2:] != [".txt", ".gz"]:
        return io.TextIOWrapper(archive_member(path, member), encoding="utf-8")
    return open_text(path)


def archive_member(path: Path, suffix: str) -> io.BufferedReader:
    """The one file inside a tarball or zip whose name ends in `suffix`."""
    if path.suffix in {".zip"}:
        archive = zipfile.ZipFile(path)
        name = next(item for item in archive.namelist() if item.endswith(suffix))
        return archive.open(name)
    archive = tarfile.open(path, "r:*")
    member = next(item for item in archive.getmembers() if item.name.endswith(suffix))
    handle = archive.extractfile(member)
    if handle is None:
        raise ValueError(f"{path.name} has no readable member ending in {suffix!r}")
    return handle


# ------------------------------------------------------------------------------------ wiktextract

#: Keys wiktextract emits that a render-only entry has nowhere to put. Recorded in the artifact
#: metadata rather than dropped silently, per the Stage 1 requirement to say what was lost.
WIKTEXTRACT_DROP = {
    "etymology_templates", "etymology_number", "head_templates", "hyphenation",
    "hyphenations", "categories", "topics", "wikipedia", "redirects", "descendants",
    "derived", "related", "hypernyms", "hyponyms", "holonyms", "meronyms",
    "coordinate_terms", "proverbs", "abbreviations", "translations", "inflection_templates",
    "info_templates", "instances", "troponyms", "form_of", "alt_of", "senseid", "wikidata",
}
SENSE_DROP = {
    "links", "categories", "id", "topics", "wikipedia", "derived", "related", "hypernyms", "hyponyms",
    "coordinate_terms", "form_of", "alt_of", "senseid",
    "wikidata", "qualifier", "raw_glosses", "instances", "info_templates", "head_nr",
}


def _kaikki_groups(path: Path, lang_code: str | None) -> Iterator[list[dict]]:
    """Group raw wiktextract lines by headword, streaming.

    One JSONL line is one (word, etymology, part of speech), so `gratis` arrives as separate adjective
    and adverb lines and a lookup wants both. The dumps are not sorted, but every occurrence of a word
    *is* contiguous within its language, so grouping adjacent runs is exact and keeps memory flat.

    One file holds every language of an edition, 26.6 GB of JSON for the English one, so a line that does not
    name the wanted language anywhere is passed over without being parsed.
    """
    named = f'"{lang_code}"'.encode() if lang_code else b""
    group: list[dict] = []
    current: str | None = None
    with gzip.open(path, "rb") if path.suffix == ".gz" else open(path, "rb") as handle:
        for line in handle:
            if named not in line or not line.strip():
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if lang_code and record.get("lang_code") != lang_code:
                continue
            word = record.get("word")
            if not word:
                continue
            if word != current:
                if group:
                    yield group
                group, current = [], word
            group.append(record)
    if group:
        yield group


def _by_pos(group: list[dict]) -> list[list[dict]]:
    """A headword's records under the part of speech the source files them, in order of appearance.

    The source's own value is the key, not Acervo's enum, so a proper noun stays apart from the noun.
    Etymologies of one part of speech are not told apart: `livre` the book and `livre` the pound are
    one noun with two genders.
    """
    filed: dict[str, list[dict]] = {}
    for record in group:
        filed.setdefault(record.get("pos") or "", []).append(record)
    return list(filed.values())


#: The transcriptions of a language no longer said so, by tag. Wiktionary gives a Persian word's Classical
#: pronunciation first.
_HISTORICAL = {"fa": "Classical-Persian"}
#: The variety a learner of the language is taught, when Wiktionary gives several.
_TAUGHT = {"fa": "Iran", "he": "Modern-Israeli"}


def _of_the_word(record: dict) -> list[dict]:
    """The sounds of the word as it is said now, the variety taught first.

    Persian keeps its other living varieties after the Iranian one. Hebrew's others are the reading
    traditions of the Bible, so only the modern ones are kept; a Hebrew sound also says which word of the
    spelling it is of (`יֶלֶד, yéled`), and another word's is left out.
    """
    language = record.get("lang_code")
    sounds = [sound for sound in record.get("sounds") or []
              if _HISTORICAL.get(language) not in (sound.get("tags") or [])]
    taught = _TAUGHT.get(language)
    if not taught:
        return sounds
    first = [sound for sound in sounds if taught in (sound.get("tags") or [])]
    if language != "he":
        return first + [sound for sound in sounds if sound not in first]
    said = _romanised(record)
    own = [sound for sound in first if said and re.search(rf", {re.escape(said[0])}$", sound.get("note") or "")]
    return own or [sound for sound in first if ", " not in (sound.get("note") or "")]


def _transcriptions(record: dict) -> list[str]:
    """A record's own transcriptions: no placeholder, and no plural's beside the headword's.

    Russian Wiktionary gives a noun's singular and plural side by side, each tagged, and German
    Wiktionary an untagged singular beside a plural tagged `plural`; either way the plural's is not
    the headword's. A plural-only noun has nothing else, so its transcriptions stay, and the letterless
    `[-]` it may carry for the missing singular is not a transcription at all. One transcription tagged
    both numbers (`prix fixe`) is the headword's.
    """
    found: list[tuple[str, bool]] = []
    for sound in _of_the_word(record):
        raw = (sound.get("ipa") or "").strip()
        if any(char.isalpha() for char in raw):
            tags = sound.get("tags") or []
            found.append((raw, "plural" in tags and "singular" not in tags))
    own = [raw for raw, plural in found if not plural]
    return own or [raw for raw, _ in found]


def _ipa_of(records: list[dict]) -> str | None:
    """The transcription to show: the first record's that has one, phonemic before phonetic."""
    for record in records:
        found = _transcriptions(record)
        if found:
            return next((ipa for ipa in found if ipa.startswith("/")), found[0])
    return None


def _ipas_of(records: list[dict]) -> list[str]:
    """Every distinct transcription the records give, phonemic (`/…/`) before phonetic (`[…]`)."""
    found: list[str] = []
    for record in records:
        for raw in _transcriptions(record):
            if raw not in found:
                found.append(raw)
    return sorted(found, key=lambda item: not item.startswith("/"))


#: The gender letters of a Wiktionary headword line (`asco m (plural ascos)`, `соба́ка • (sobáka) f anim`).
_HEAD_GENDER = {"m": "masculine", "f": "feminine", "n": "neuter", "c": "common"}
_PARENTHESISED = re.compile(r"\([^()]*\)")
_NOUN_POS = {"noun", "name"}


def _genders_of(records: list[dict]) -> list[str]:
    """A headword's genders, from its noun records.

    wiktextract normalises gender into `tags`, on the record or on each sense, for most editions and
    languages; where it does not (Russian in the English edition tags 5 % of nouns), the headword
    line still shows it, so a record with no gender tag is read from its `head_templates` expansion:
    parenthesised parts removed, the headword's own words skipped, and the letters left mapped.
    """
    genders: list[str] = []
    for record in records:
        if record.get("pos") not in _NOUN_POS:
            continue
        tags = list(record.get("tags") or [])
        for sense in record.get("senses") or []:
            tags.extend(sense.get("tags") or [])
        found = [tag for tag in tags if tag in GENDERS]
        if not found:
            skip = len(str(record.get("word") or "").split())
            for template in record.get("head_templates") or []:
                line = str(template.get("expansion") or "")
                while _PARENTHESISED.search(line):
                    line = _PARENTHESISED.sub(" ", line)
                tokens = re.split(r"[\s,/]+", line.strip())[skip:]
                found.extend(_HEAD_GENDER[token] for token in tokens if token in _HEAD_GENDER)
        for gender in found:
            if gender not in genders:
                genders.append(gender)
    return genders


def _romanised(record: dict) -> list[str]:
    """The romanisations of the headword itself. A single letter is a fragment of a broken template."""
    return [form["form"] for form in record.get("forms") or []
            if "romanization" in (form.get("tags") or []) and len(form.get("form") or "") > 1][:1]


def _iranian(record: dict) -> list[str]:
    """Persian as it is romanised in Iran. Where both are given, the Classical ones come first and the
    Iranian after, one for one (`kitāb`, `ketâb`)."""
    forms = [form["form"] for form in record.get("forms") or []
             if form.get("tags") == ["romanization"] and form.get("form")]
    return forms[len(forms) // 2:][:1]


def _paiboon(record: dict) -> list[str]:
    """Thai in Paiboon, which marks tones. A form ending in a hyphen is only the start of a compound."""
    return [sound["roman"] for sound in record.get("sounds") or []
            if "Paiboon" in (sound.get("raw_tags") or []) and sound.get("roman") and not sound["roman"].endswith("-")]


def _hangeul(record: dict) -> list[str]:
    """A Korean word as it is said, in Hangul, without the vowel length most speakers no longer have."""
    return [sound["hangeul"].replace("(ː)", "").replace("ː", "")
            for sound in record.get("sounds") or [] if sound.get("hangeul")]


#: How many of an unvowelled spelling's words are read out beside it.
_MOST_READINGS = 3


def _is_a_word(record: dict) -> bool:
    """Whether a record has a meaning of its own: not a verb form's, which only names another verb, and not
    one with a conjugation and no gloss, whose romanisations are all of its forms."""
    senses = [sense for sense in record.get("senses") or [] if sense.get("glosses")]
    if record.get("pos") == "verb":
        senses = [sense for sense in senses if "form-of" not in (sense.get("tags") or [])]
    return bool(senses)


def _reading_of(records: list[dict], language: str) -> str | None:
    """What the spelling leaves out, for the languages whose reading is designed (articles.md, "Readings").

    A Korean word has one only when it is not said as it is spelled, and of several pronunciations the one
    closest to the spelling. An Arabic, Persian or Hebrew spelling is filed without vowels and may be several
    words, so all are given: كتاب is `kitāb, kuttāb`.
    """
    base = language.split("-", 1)[0].lower()
    if base == "ko":
        word = records[0]["word"]
        said = [value for record in records for value in _hangeul(record)]
        if not said or word in said:
            return None
        letters = unicodedata.normalize("NFD", word)
        return max(said, key=lambda value: SequenceMatcher(None, letters, unicodedata.normalize("NFD", value)).ratio())
    if unvowelled := {"ar": _romanised, "fa": _iranian, "he": _romanised}.get(base):
        own = [record for record in records if _is_a_word(record)] or records
        listed = list(dict.fromkeys(value for record in own for value in unvowelled(record)))
        return ", ".join(listed[:_MOST_READINGS]) or None
    read = {"th": _paiboon, "hi": _romanised}.get(base)
    return next((value for record in records for value in read(record)), None) if read else None


#: How many synonyms of one meaning are kept: a thesaurus page of a slang word lists dozens.
_MOST_RELATIVES = 8
#: Tags of a synonym that say nothing of it a reader needs, and those of one not worth learning.
_SILENT_TAGS = {"synonym", "synonym-of", "Traditional-Chinese", "Simplified-Chinese", "masculine", "feminine",
                "neuter", "alternative", "also", "usually", "sometimes", "often", "plural", "singular"}
_UNWANTED_TAGS = {"obsolete", "archaic", "dated", "rare", "historical", "nonstandard", "synonym-of"}
#: How a thesaurus page writes the gender after the word (`micro m`).
_TRAILING_GENDER = re.compile(r"\s+(?:m|f|n|c|m or f|m pl|f pl)$")


def _relatives(raw: list[dict], headword: str) -> list[str]:
    """Synonyms or antonyms as a reader sees them, with what the source says of each: `für lau (colloquial)`.

    The ones an editor put beside the meaning come before those of a whole thesaurus page.
    """
    found: dict[str, str] = {}
    for item in sorted(raw, key=lambda item: "source" in item):
        word = _TRAILING_GENDER.sub("", " ".join((item.get("word") or "").split()))
        tags = item.get("tags") or []
        # A long one, or one with a bracket in it, is a note the source's template did not parse.
        if not word or word == headword or len(word) > 40 or set("()[]:") & set(word) or _UNWANTED_TAGS & set(tags):
            continue
        said = [tag.replace("-", " ") for tag in tags if tag not in _SILENT_TAGS][:2]
        label = item.get("sense") or ""
        if not said and 0 < len(label) <= 24 and "sense_index" not in item:
            said = [label]
        found.setdefault(word, f"{word} ({', '.join(said)})" if said else word)
    return list(found.values())[:_MOST_RELATIVES]


def _labelled(label: str | None, senses: list[dict]) -> list[int]:
    """The sense a label is of: the one whose gloss has it word for word (`skin` for "a skin, a hide").

    None when several have it, since the label then does not say which.
    """
    wanted = " ".join((label or "").lower().split()).removeprefix("to ")
    if not wanted:
        return []
    whole = re.compile(rf"(?<!\w){re.escape(wanted)}(?!\w)")
    at = [position for position, sense in enumerate(senses)
          if any(whole.search(gloss.lower()) for gloss in sense.get("glosses") or [])]
    return at if len(at) == 1 else []


def _file_relatives(record: dict, senses: list[dict], key: str) -> tuple[list[list[dict]], list[dict]]:
    """A record's synonyms (or antonyms) under each of its senses, and those of no sense in particular.

    The English edition gives most of them on the sense, and the rest on the record with a short label. The others
    list them on the record, with the number of the sense (German and Spanish print it on the sense too, Russian
    counts from one) or its text.
    """
    filed = [list(sense.get(key) or []) for sense in senses]
    loose: list[dict] = []
    for item in record.get(key) or []:
        index, text = str(item.get("sense_index") or ""), item.get("sense")
        at = [position for position, sense in enumerate(senses)
              if (index and index == str(sense.get("sense_index") or position + 1))
              or (text and text in (sense.get("glosses") or []))] or _labelled(text, senses)
        if at:
            # The label has said which meaning, and would only repeat its text.
            filed[at[0]].append({name: value for name, value in item.items() if name != "sense"})
        elif len(senses) == 1:
            filed[0].append(item)
        else:
            loose.append(item)
    return filed, loose


def convert_wiktextract(path: Path, row: CatalogueEntry, report: BuildReport) -> Iterator[Entry]:
    """The only load-bearing converter: ~20 Wiktionary editions and hundreds of languages.

    One entry per part of speech, which the packer files together under the headword. An entry says
    only what its own part of speech does: `record` is stressed differently as a noun and as a verb,
    and only the noun has a gender, so nothing is borrowed from the records beside it.

    `definitionLang` is the honest part. The English edition's glosses are English even when the
    headwords are Spanish, so they are written as English definitions rather than pretending to be
    Spanish ones. The catalogue's `targetLang` is what says which.
    """
    lang_code = row.option("langCode")
    for group in _kaikki_groups(path, lang_code):
        for record in group:
            report.dropped_fields |= set(record) & WIKTEXTRACT_DROP
        rendered = False
        for records in _by_pos(group):
            entry = _wiktextract_entry(records, row, report)
            if entry is not None:
                rendered = True
                yield entry
        if not rendered:
            report.skipped += 1


def _wiktextract_entry(records: list[dict], row: CatalogueEntry, report: BuildReport) -> Entry | None:
    """One part of speech of one headword, or nothing when none of its senses has a gloss."""
    word = records[0]["word"]
    pos, pos_label = resolve_pos(records[0].get("pos"))
    if pos_label and not pos:
        report.unmapped_pos.add(pos_label)

    senses: list[Sense] = []
    register: str | None = None
    loose: dict[str, list[dict]] = {"synonyms": [], "antonyms": []}
    for record in records:
        raw_senses = record.get("senses") or []
        synonyms, unfiled = _file_relatives(record, raw_senses, "synonyms")
        loose["synonyms"].extend(unfiled)
        antonyms, unfiled = _file_relatives(record, raw_senses, "antonyms")
        loose["antonyms"].extend(unfiled)
        for at, raw in enumerate(raw_senses):
            report.dropped_fields |= set(raw) & SENSE_DROP
            glosses = raw.get("glosses") or []
            if not glosses:
                continue
            tags = [tag.lower() for tag in (raw.get("tags") or [])]
            register = register or next((REGISTER_TAGS[tag] for tag in tags if tag in REGISTER_TAGS), None)
            sense = Sense(
                definition=glosses[0],
                domain=next((tag for tag in tags if tag in GRAMMAR_TAGS), None),
                synonyms=_relatives(synonyms[at], word), antonyms=_relatives(antonyms[at], word),
            )
            for sample in (raw.get("examples") or [])[:3]:
                text = sample.get("text")
                if not text:
                    continue
                english = sample.get("english")
                sense.examples.append(Example(
                    text=text, textLang=row.sourceLang,
                    translation=english, translationLang="en" if english else None,
                ))
            senses.append(sense)
    if not senses:
        return None

    ipa = _ipa_of(records)
    ipas = _ipas_of(records)
    if ipa:
        ipas = [ipa, *(item for item in ipas if item != ipa)]
    forms = tables_for(records, row.sourceLang) if row.targetLang == "en" else []
    if pos and not only_a_form(records):
        counted = report.forms.setdefault(pos, [0, 0])
        counted[0] += bool(forms)
        counted[1] += 1
    return Entry(
        headword=word, lemma=word, language=row.sourceLang,
        definitionLang=row.targetLang, senses=senses, reading=_reading_of(records, row.sourceLang),
        ipa=ipa, ipas=ipas if len(ipas) > 1 else [],
        pos=pos, posLabel=pos_label, register=register, genders=_genders_of(records),
        synonyms=_relatives(loose["synonyms"], word), antonyms=_relatives(loose["antonyms"], word),
        etymology=etymologies_of(records), forms=forms,
    )


# --------------------------------------------------------------------------------------- CC-CEDICT

#: CC-CEDICT is `traditional simplified [pinyin] /gloss/gloss/`. CC-Canto adds `{jyutping}` in
#: front of the glosses, which is the reading that actually matters for Cantonese — so it is
#: optional here and preferred when present, rather than being a second converter. Its companion file,
#: the Cantonese readings of CC-CEDICT's own words, ends at `{jyutping}`: a word, its reading and no
#: gloss. Only a line with a Jyutping reading may do that.
CEDICT_LINE = re.compile(
    r"^(\S+)\s+(\S+)\s+\[([^\]]*)\]\s+(?:\{([^}]*)\}\s*(?=/|$))?(?:/(.*)/)?\s*$")


def _written_in_traditional(language: str) -> bool:
    """By the script CLDR says the language is likeliest written in: `yue` is `Hant`, `zh` is `Hans`."""
    import langcodes

    return langcodes.Language.get(language).maximize().script == "Hant"


def convert_cc_cedict(path: Path, row: CatalogueEntry, report: BuildReport) -> Iterator[Entry]:
    """Traditional, simplified, `[pinyin]`, `/gloss/gloss/` — one line, fixed grammar.

    The entry is filed under the characters its language is written in, simplified for `zh-Hans` and
    traditional for Cantonese, and the other form becomes an alias rather than a second entry, so looking
    up either spelling reaches the same article. CC-CEDICT carries no part of speech at all, so the entry carries none
    either: the spike's first run invented `noun` here and §11.3 removed it.
    """
    by_traditional = _written_in_traditional(row.sourceLang)
    # A line with no gloss says only how the word is said, and the file has one per *Mandarin* reading:
    # 行 is there for háng and for xíng, `hang4` both times.
    said: set[tuple[str, str]] = set()
    with open_source_text(path, row) as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            match = CEDICT_LINE.match(line.strip())
            if not match:
                continue
            traditional, simplified, pinyin, jyutping, body = match.groups()
            glosses = [part for part in (body or "").split("/") if part]
            if not glosses and not jyutping:
                report.skipped += 1
                continue
            headword, other = (traditional, simplified) if by_traditional else (simplified, traditional)
            if not glosses:
                if (headword, jyutping) in said:
                    continue
                said.add((headword, jyutping))
            yield Entry(
                headword=headword, lemma=headword, language=row.sourceLang,
                reading=jyutping or pinyin, definitionLang=row.targetLang,
                senses=[Sense(definition=text) for text in glosses],
                aliases=[other] if other != headword else [],
            )


# ------------------------------------------------------------------------ jmdict-simplified JSON

JMDICT_POS = {
    "n": "noun", "v1": "verb", "v5u": "verb", "v5k": "verb", "v5s": "verb", "v5t": "verb",
    "v5n": "verb", "v5b": "verb", "v5m": "verb", "v5r": "verb", "v5g": "verb", "vs": "verb",
    "vk": "verb", "vi": "verb", "vt": "verb", "adj-i": "adj", "adj-na": "adj", "adj-no": "adj",
    "adv": "adv", "exp": "expression", "int": "expression", "pn": "pron", "adj-pn": "det",
    "num": "num", "conj": "conj", "prt": "particle",
}
JMDICT_DROP = {"priority", "common", "appliesToKanji", "related", "antonym", "field",
               "dialect", "languageSource"}


def convert_jmdict(path: Path, row: CatalogueEntry, report: BuildReport) -> Iterator[Entry]:
    """jmdict-simplified: sense-tagged, part-of-speech-tagged JSON.

    Read whole rather than streamed — it is ~100k entries and tens of MB, not a gigabyte — and the
    kana reading becomes `reading` only when the headword is kanji, because a kana headword is
    already its own reading.
    """
    member = row.option("member", ".json")
    with archive_member(path, member) if path.suffix in {".tgz", ".gz", ".tar", ".xz", ".zip"} else open(path, "rb") as handle:
        document = json.load(handle)
    for word in document.get("words", []):
        kanji = [item["text"] for item in word.get("kanji", []) if item.get("text")]
        kana = [item["text"] for item in word.get("kana", []) if item.get("text")]
        headword = kanji[0] if kanji else (kana[0] if kana else "")
        if not headword:
            report.skipped += 1
            continue
        report.dropped_fields |= JMDICT_DROP & _jmdict_keys(word)

        senses: list[Sense] = []
        labels: list[str] = []
        for sense in word.get("sense", []):
            glosses = [item["text"] for item in sense.get("gloss", []) if item.get("text")]
            if not glosses:
                continue
            labels.extend(sense.get("partOfSpeech", []))
            senses.append(Sense(definition="; ".join(glosses)))
        if not senses:
            report.skipped += 1
            continue

        pos = next((JMDICT_POS[label] for label in labels if label in JMDICT_POS), None)
        if labels and not pos:
            report.unmapped_pos |= set(labels)
        yield Entry(
            headword=headword, lemma=headword, language=row.sourceLang,
            definitionLang=row.targetLang, senses=senses,
            reading=kana[0] if kana and kanji else None,
            pos=pos, posLabel=labels[0] if labels else None,
            aliases=[form for form in kana + kanji if form != headword],
        )


def _jmdict_keys(word: dict) -> set[str]:
    keys = set(word)
    for sense in word.get("sense", []):
        keys |= set(sense)
    return keys


# --------------------------------------------------------------------------------- FreeDict TEI P5

TEI_NS = "{http://www.tei-c.org/ns/1.0}"
TEI_POS = {"n": "noun", "pn": "noun", "v": "verb", "adj": "adj", "adv": "adv",
           "int": "expression", "interjection": "expression",
           "phraseologicalUnit": "phrase", "proverb": "phrase", "idiom": "idiom",
           "pron": "pron", "det": "det", "art": "det", "num": "num", "prep": "prep", "conj": "conj"}


def convert_freedict_tei(path: Path, row: CatalogueEntry, report: BuildReport) -> Iterator[Entry]:
    """Semantic XML, streamed with `iterparse` so a large dictionary stays flat in memory."""
    import xml.etree.ElementTree as ET

    handle = archive_member(path, row.option("member", ".tei")) if path.suffix != ".tei" else open(path, "rb")
    with handle:
        for _, element in ET.iterparse(handle, events=("end",)):
            if element.tag != f"{TEI_NS}entry":
                continue
            orth = element.find(f"{TEI_NS}form/{TEI_NS}orth")
            headword = (orth.text or "").strip() if orth is not None else ""
            pos_element = element.find(f"{TEI_NS}gramGrp/{TEI_NS}pos")
            source_label = (pos_element.text or "").strip() if pos_element is not None else ""
            quotes = [(quote.text or "").strip() for quote in element.iter(f"{TEI_NS}quote")
                      if (quote.text or "").strip()]
            element.clear()
            if not headword or not quotes:
                report.skipped += 1
                continue
            pos, pos_label = resolve_pos(source_label)
            if pos_label and not pos:
                report.unmapped_pos.add(pos_label)
            yield Entry(
                headword=headword, lemma=headword, language=row.sourceLang,
                definitionLang=row.targetLang, pos=pos, posLabel=pos_label,
                senses=[Sense(definition=text) for text in quotes],
            )


# ------------------------------------------------------------------------------------------ moedict

def convert_moedict(path: Path, row: CatalogueEntry, report: BuildReport) -> Iterator[Entry]:
    """MOE 重編國語辭典 — the monolingual Chinese answer, in traditional characters.

    Its shape is `heteronyms[] -> definitions[]`, where a heteronym is one reading of the character
    string. Readings are joined rather than split into separate entries: the reader looks a word up
    by its characters, and which pronunciation is meant is something the article shows.
    """
    document = json.loads(path.read_text(encoding="utf-8")) if path.suffix == ".json" else json.load(archive_member(path, ".json"))
    for record in document:
        headword = (record.get("title") or "").strip()
        if not headword:
            report.skipped += 1
            continue
        senses: list[Sense] = []
        readings: list[str] = []
        labels: list[str] = []
        for heteronym in record.get("heteronyms") or []:
            reading = heteronym.get("bopomofo2") or heteronym.get("pinyin") or heteronym.get("bopomofo")
            if reading:
                readings.append(reading)
            for definition in heteronym.get("definitions") or []:
                text = (definition.get("def") or "").strip()
                if not text:
                    continue
                if definition.get("type"):
                    labels.append(definition["type"])
                sense = Sense(definition=text, domain=definition.get("type"))
                for quote in (definition.get("example") or [])[:3]:
                    sense.examples.append(Example(text=quote, textLang=row.sourceLang))
                senses.append(sense)
        if not senses:
            report.skipped += 1
            continue
        pos, pos_label = resolve_pos(labels[0] if labels else None)
        if pos_label and not pos:
            report.unmapped_pos.add(pos_label)
        yield Entry(
            headword=headword, lemma=headword, language=row.sourceLang,
            definitionLang=row.targetLang, senses=senses,
            reading=readings[0] if readings else None, pos=pos, posLabel=pos_label,
        )


# ------------------------------------------------------------------- everything opaque, via PyGlossary

#: Inline colours that would fight Acervo's theme in both light and dark (§11.4). The structure is
#: kept and restyled from class names where a source has them; only the presentation is stripped.
FONT_TAG = re.compile(r"</?font[^>]*>", re.IGNORECASE)
STYLE_ATTRIBUTE = re.compile(r'\s(?:style|color|bgcolor|face|size)="[^"]*"', re.IGNORECASE)


def restyle(markup: str) -> str:
    """Strip presentation, keep structure. Not sanitising — that is the renderer's job in Stage 3."""
    return STYLE_ATTRIBUTE.sub("", FONT_TAG.sub("", markup)).strip()


def convert_pyglossary(path: Path, row: CatalogueEntry, report: BuildReport) -> Iterator[Entry]:
    """The long tail: StarDict, slob, MDict, DSL, Zim, XDXF, Yomitan zips, and the rest.

    This is the generalisation worth having — a new dictionary in any of these formats is a
    catalogue row and no new code. The payload arrives as markup, so there is nothing to map and the
    tier is `html`; §11.4 measured this path as real but confirmed that extracting fields back out
    of presentational markup is unbounded maintenance for a source that renders fine as it is.
    """
    from pyglossary.glossary_v2 import Glossary

    Glossary.init()
    glossary = Glossary()
    source = _pyglossary_source(path, row)
    plugin = row.option("pyglossaryFormat")
    opened = (glossary.directRead(str(source), formatName=plugin) if plugin
              else glossary.directRead(str(source)))
    if not opened:
        raise RuntimeError(
            f"PyGlossary could not read {source.name}. It disables plugins silently when lxml is "
            f"missing — check that requirements/dictionaries.txt is installed."
        )
    for item in glossary:
        words = item.l_word
        if not words or not item.defi:
            report.skipped += 1
            continue
        yield Entry(
            headword=words[0], lemma=words[0], language=row.sourceLang,
            definitionLang=row.targetLang, aliases=list(words[1:]),
            senses=[Sense(definition=restyle(item.defi))],
        )


def _pyglossary_source(path: Path, row: CatalogueEntry) -> Path:
    """PyGlossary reads a file, so an archived source is unpacked beside its download first."""
    member = row.option("member")
    if not member:
        return path
    unpacked = path.parent / f"{path.name}.unpacked"
    if not unpacked.exists():
        unpacked.mkdir(parents=True)
        if path.suffix == ".zip":
            zipfile.ZipFile(path).extractall(unpacked)
        else:
            tarfile.open(path, "r:*").extractall(unpacked, filter="data")
    return next(unpacked.rglob(member))


CONVERTERS: dict[str, Converter] = {
    "wiktextract": convert_wiktextract,
    "cc-cedict": convert_cc_cedict,
    "jmdict": convert_jmdict,
    "freedict-tei": convert_freedict_tei,
    "moedict": convert_moedict,
    "pyglossary": convert_pyglossary,
}


def source_entries(path: Path, row: CatalogueEntry, report: BuildReport) -> Iterator[SourceEntry]:
    """Run the converter the catalogue names, and pack what it yields.

    The tier decides what a payload *is*: structured JSON for a field-structured source, a display
    fragment for an opaque one. §11.0a measured the two within 7 % once block-compressed, so the
    choice is about rendering rather than bytes.
    """
    converter = CONVERTERS.get(row.format or "")
    if converter is None:
        raise KeyError(f"{row.id}: no converter for format {row.format!r}")
    for entry in converter(path, row, report):
        payload = entry.payload() if row.tier == "fields" else _html_payload(entry)
        yield SourceEntry(key=entry.headword, payload=payload, aliases=tuple(entry.aliases))


def _html_payload(entry: Entry) -> bytes:
    """A display fragment for the `html` tier, restyled into Acervo's own markup."""
    parts = [f"<h1>{escape(entry.headword)}</h1>"]
    if entry.reading:
        parts.append(f'<p class="reading">{escape(entry.reading)}</p>')
    if entry.ipa:
        parts.append(f'<p class="ipa">{escape(entry.ipa)}</p>')
    if entry.posLabel:
        parts.append(f'<p class="pos">{escape(entry.posLabel)}</p>')
    body = "".join(f"<li>{sense.definition}</li>" for sense in entry.senses)
    parts.append(f"<ol>{body}</ol>")
    return "".join(parts).encode("utf-8")
