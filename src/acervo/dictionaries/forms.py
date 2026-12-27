"""The few word forms worth showing, chosen for each language.

Wiktionary's English edition gives every form of a word with tags saying which it is, 302 of them for
one Spanish verb. The layouts below name the tables a learner reads, and a form goes into a cell only
when its tags are exactly the cell's. **Nothing is worked out from the tags alone**, because they are
sometimes wrong at the source: Turkish *gelirim*, "I come", is tagged third person, so Turkish verbs
have no table here. A layout is added after its cells are compared with what Wiktionary says of the
same forms in their own entries (docs/features/dictionaries.md, "Word forms").

Only the English edition is read. The others tag differently (French leaves out the person), and one
good table of a word is enough.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Iterable

from .model import FormTable

#: A form carrying one of these is not one of the main ones, or is not a form at all.
_LEFT_OUT = {
    "table-tags", "inflection-template", "class", "romanization", "canonical", "alternative", "misspelling",
    "dated", "obsolete", "archaic", "rare", "uncommon", "nonstandard", "proscribed", "dialectal", "irregular",
    "multiword-construction", "combined-form", "error-unrecognized-form", "error-unknown-tag", "Traditional",
}
#: Said beside the form instead of deciding its cell: `traveled (US)`.
_REGIONS = {"US", "UK", "Brazil", "Portugal", "Latin-America", "Spain", "Austria", "Switzerland"}
#: How many spellings of one cell are shown.
_MOST_IN_A_CELL = 2
#: How many different paradigms of one part of speech: German *Bank* has two plurals.
_MOST_PARADIGMS = 2


@dataclass(frozen=True)
class Slot:
    """A row or a column. `tags` lists alternatives separated by `|`."""

    label: str
    tags: str
    #: For a row: the label of the row whose cell to repeat where this one has none.
    otherwise: str | None = None
    #: Which of two forms with the same tags, where the source leaves out what tells them apart. Used
    #: only when there are exactly two.
    nth: int | None = None


@dataclass(frozen=True)
class Layout:
    title: str
    rows: tuple[Slot, ...]
    columns: tuple[Slot, ...] = (Slot("", ""),)
    #: Tags that say nothing the table does not.
    ignored: frozenset[str] = frozenset()
    #: Read from the headword line rather than from the inflection table.
    headline: bool = False


def _persons(*labels: str) -> tuple[Slot, ...]:
    tags = ("first-person singular", "second-person singular", "third-person singular",
            "first-person plural", "second-person plural", "third-person plural")
    return tuple(Slot(label, tag) for label, tag in zip(labels, tags))


def _cases(*names: str) -> tuple[Slot, ...]:
    return tuple(Slot(name, name) for name in names)


_NUMBER = (Slot("singular", "singular"), Slot("plural", "plural"))

_ES = _persons("yo", "tú", "él, ella, usted", "nosotros", "vosotros", "ellos, ustedes")
#: *Vos* has forms of its own in the present and the imperative, and *tú*'s everywhere else.
_ES = _ES[:2] + (Slot("vos", "second-person singular vos-form", otherwise="tú"),) + _ES[2:]
_PT = _persons("eu", "tu", "ele, ela, você", "nós", "vós", "eles, elas, vocês")
_FR = _persons("je", "tu", "il, elle", "nous", "vous", "ils, elles")
_IT = _persons("io", "tu", "lui, lei", "noi", "voi", "loro")
_DE = _persons("ich", "du", "er, sie, es", "wir", "ihr", "sie, Sie")
_RU = _persons("я", "ты", "он, она", "мы", "вы", "они")
_EL = _persons("εγώ", "εσύ", "αυτός, αυτή", "εμείς", "εσείς", "αυτοί, αυτές")

_ROMANCE = frozenset({"indicative", "informal", "impersonal"})

LAYOUTS: dict[tuple[str, str], tuple[Layout, ...]] = {
    ("es", "verb"): (
        Layout("Key forms", (Slot("gerund", "gerund"), Slot("past participle", "masculine participle past singular")),
               ignored=_ROMANCE),
        Layout("Indicative", _ES, (Slot("present", "present"), Slot("preterite", "preterite"),
                                   Slot("imperfect", "imperfect"), Slot("future", "future"),
                                   Slot("conditional", "conditional")), ignored=_ROMANCE),
        Layout("Subjunctive and imperative", _ES, (Slot("present subjunctive", "present subjunctive"),
                                                   Slot("past subjunctive", "imperfect subjunctive"),
                                                   Slot("imperative", "imperative")), ignored=_ROMANCE),
    ),
    ("pt", "verb"): (
        Layout("Key forms", (Slot("gerund", "gerund"), Slot("past participle", "masculine participle past singular")),
               ignored=_ROMANCE),
        Layout("Indicative", _PT, (Slot("present", "present"), Slot("preterite", "preterite"),
                                   Slot("imperfect", "imperfect"), Slot("future", "future"),
                                   Slot("conditional", "conditional")), ignored=_ROMANCE),
        Layout("Subjunctive and imperative", _PT, (Slot("present subjunctive", "present subjunctive"),
                                                   Slot("past subjunctive", "imperfect subjunctive"),
                                                   Slot("future subjunctive", "future subjunctive"),
                                                   Slot("imperative", "imperative")), ignored=_ROMANCE),
    ),
    ("fr", "verb"): (
        Layout("Key forms", (Slot("present participle", "gerund participle present"),
                             Slot("past participle", "participle past"))),
        Layout("Indicative", _FR, (Slot("present", "present"), Slot("imperfect", "imperfect"),
                                   Slot("future", "future"), Slot("conditional", "conditional"),
                                   Slot("past historic", "historic past")), ignored=_ROMANCE),
        Layout("Subjunctive and imperative", _FR, (Slot("present subjunctive", "present subjunctive"),
                                                   Slot("imperative", "imperative")), ignored=_ROMANCE),
    ),
    ("it", "verb"): (
        Layout("Key forms", (Slot("auxiliary", "auxiliary"), Slot("gerund", "gerund"),
                             Slot("past participle", "participle past"))),
        Layout("Indicative", _IT, (Slot("present", "present"), Slot("imperfect", "imperfect"),
                                   Slot("future", "future"), Slot("conditional", "conditional"),
                                   Slot("past historic", "historic past")), ignored=_ROMANCE),
        Layout("Subjunctive and imperative", _IT, (Slot("present subjunctive", "present subjunctive"),
                                                   Slot("past subjunctive", "imperfect subjunctive"),
                                                   Slot("imperative", "imperative|formal imperative second-person-semantically")),
               ignored=_ROMANCE),
    ),
    ("de", "noun"): (
        Layout("Cases", _cases("nominative", "accusative", "dative", "genitive"), _NUMBER,
               ignored=frozenset({"definite"})),
    ),
    ("de", "verb"): (
        Layout("Key forms", (Slot("auxiliary", "auxiliary"), Slot("past participle", "participle past"),
                             Slot("imperative (du)", "imperative second-person singular"),
                             Slot("imperative (ihr)", "imperative second-person plural"))),
        Layout("Tenses", _DE, (Slot("present", "indicative present"), Slot("preterite", "indicative preterite"),
                               Slot("Konjunktiv II", "subjunctive subjunctive-ii"))),
    ),
    ("ru", "noun"): (
        Layout("Cases", _cases("nominative", "genitive", "dative", "accusative", "instrumental", "prepositional"),
               _NUMBER),
    ),
    ("ru", "verb"): (
        Layout("Aspect", (Slot("perfective", "perfective"), Slot("imperfective", "imperfective")), headline=True),
        Layout("Present and future", _RU, (Slot("present", "present"), Slot("future", "future"))),
        Layout("Past and imperative", (Slot("past, masculine", "masculine past singular"),
                                       Slot("past, feminine", "feminine past singular"),
                                       Slot("past, neuter", "neuter past singular"),
                                       Slot("past, plural", "masculine past plural"),
                                       Slot("imperative (ты)", "imperative second-person singular"),
                                       Slot("imperative (вы)", "imperative second-person plural"))),
    ),
    ("ru", "adj"): (
        Layout("Comparison", (Slot("comparative", "comparative"),), headline=True),
        # The cases are left out: their endings are the same for every adjective, and they were 1 MB.
        Layout("Genders", (Slot("full form", "nominative"), Slot("short form", "short-form")),
               (Slot("masculine", "masculine|masculine neuter"), Slot("neuter", "neuter|masculine neuter"),
                Slot("feminine", "feminine"), Slot("plural", "plural"))),
    ),
    ("pl", "noun"): (
        Layout("Cases", _cases("nominative", "genitive", "dative", "accusative", "instrumental", "locative",
                               "vocative"), _NUMBER),
    ),
    ("pl", "verb"): (
        Layout("Aspect", (Slot("perfective", "perfective"), Slot("imperfective", "imperfective")), headline=True),
        # Wiktionary's table leaves the first and second person untagged, one after the other.
        Layout("Present and future", (Slot("ja", "singular", nth=0), Slot("ty", "singular", nth=1),
                                      Slot("on, ona", "singular third-person"),
                                      Slot("my", "plural", nth=0), Slot("wy", "plural", nth=1),
                                      Slot("oni, one", "plural third-person")),
               (Slot("present", "present"), Slot("future", "future"))),
        Layout("Past", (Slot("on", "masculine past singular third-person"),
                        Slot("ona", "feminine past singular third-person"),
                        Slot("ono", "neuter past singular third-person"),
                        Slot("oni", "past plural third-person virile"),
                        Slot("one", "nonvirile past plural third-person"))),
    ),
    ("el", "noun"): (
        Layout("Cases", _cases("nominative", "genitive", "accusative", "vocative"), _NUMBER),
    ),
    ("el", "verb"): (
        Layout("Key forms", (Slot("future", "first-person future perfective singular"),
                             Slot("imperative (εσύ)", "imperative perfective second-person singular"),
                             Slot("imperative (εσείς)", "imperative perfective second-person plural")),
               ignored=frozenset({"active", "indicative"})),
        Layout("Tenses", _EL, (Slot("present", "imperfective present"), Slot("simple past", "past perfective"),
                               Slot("imperfect", "imperfect imperfective")),
               ignored=frozenset({"active", "indicative"})),
    ),
    ("tr", "noun"): (
        Layout("Cases", (Slot("nominative", "nominative"), Slot("accusative", "accusative definite"),
                         *_cases("dative", "locative", "ablative", "genitive")), _NUMBER),
    ),
    ("hi", "noun"): (
        Layout("Cases", _cases("direct", "oblique", "vocative"), _NUMBER),
    ),
    ("nl", "verb"): (
        Layout("Key forms", (Slot("past participle", "participle past"),)),
        Layout("Tenses", (Slot("ik", "first-person singular"), Slot("jij", "second-person singular"),
                          Slot("hij, zij", "third-person singular"), Slot("wij, jullie, zij", "plural")),
               (Slot("present", "present"), Slot("past", "past"))),
    ),
    ("nl", "adj"): (
        Layout("Key forms", (Slot("with -e", "definite positive"),)),
        Layout("Comparison", (Slot("comparative", "comparative"), Slot("superlative", "superlative")), headline=True),
    ),
}

_KOREAN = (
    Layout("Speech levels", (Slot("polite (해요)", "informal polite"), Slot("formal (합니다)", "formal polite"),
                             Slot("casual (해)", "informal"), Slot("plain (한다)", "formal")),
           (Slot("present", "indicative non-past"), Slot("past", "indicative past"))),
    Layout("Connecting", (Slot("and", "conjunctive formal"), Slot("if", "conditional formal"),
                          Slot("before a noun, present", "determiner formal present|determiner informal present"),
                          Slot("before a noun, past", "determiner formal past|determiner informal past"),
                          Slot("before a noun, future", "determiner formal future|determiner informal future"))),
)
LAYOUTS[("ko", "verb")] = LAYOUTS[("ko", "adj")] = _KOREAN

#: Any other word of any language: what its headword line says of it, when it says it plainly.
_HEADLINE = (
    Layout("Key forms", (
        Slot("feminine", "feminine|feminine singular"), Slot("plural", "plural|indefinite plural|feminine masculine plural"),
        Slot("masculine plural", "masculine plural"), Slot("feminine plural", "feminine plural"),
        Slot("genitive", "genitive"),
        Slot("diminutive", "diminutive|diminutive neuter"),
        Slot("third person", "present singular third-person"), Slot("present stem", "present stem"),
        Slot("present", "non-past"), Slot("past", "past"),
        Slot("past participle", "participle past"), Slot("-ing form", "participle present"),
        Slot("verbal noun", "noun-from-verb"),
        Slot("comparative", "comparative"), Slot("superlative", "superlative"),
    ), headline=True),
)
#: The parts of speech that have forms.
_INFLECTED = {"noun": "noun", "name": "noun", "verb": "verb", "adj": "adj"}


def _alternatives(row: Slot, column: Slot) -> list[frozenset[str]]:
    return [frozenset(one.split()) | frozenset(other.split())
            for one in row.tags.split("|") for other in column.tags.split("|")]


def _untaught(form: str) -> str:
    """An Italian verb form as it is written: Wiktionary's table marks the stress of every form (`pàrlo`),
    and Italian writes it only on a last vowel (`parlerò`), of a short word only in `è` and `dà`."""
    words = []
    for word in form.split(" "):
        plain = "".join(char for char in unicodedata.normalize("NFD", word) if char not in "\u0300\u0301")
        vowels = sum(char in "aeiou" for char in plain)
        keeps = plain != word and word[-1:] in "àèéìòù" and (vowels > 1 or word in ("è", "dà"))
        words.append(plain[:-1] + word[-1] if keeps else plain)
    return " ".join(words)


def _script_differs(form: str, headword: str) -> bool:
    """A romanisation filed among the forms of a word that is not written in Latin letters."""
    def latin(text: str) -> bool:
        return any("LATIN" in unicodedata.name(char, "") for char in text if char.isalpha())
    return latin(form) and not latin(headword)


def _blocks(record: dict, language: str, pos: str) -> tuple[list[list[tuple[frozenset[str], str]]], list[tuple[frozenset[str], str]]]:
    """The forms of each inflection table, in the source's order, and those of the headword line."""
    tables: list[list[tuple[frozenset[str], str]]] = [[]]
    headline: list[tuple[frozenset[str], str]] = []
    for raw in record.get("forms") or []:
        tags = set(raw.get("tags") or [])
        if "table-tags" in tags:
            tables.append([])
        form = (raw.get("form") or "").strip()
        if language == "ru" and pos == "verb" and form.startswith("бу́д") and " " in form:
            continue  # The future of an imperfective verb is always *буду* and the infinitive.
        if not tags or tags & _LEFT_OUT or raw.get("raw_tags") or not any(map(str.isalpha, form)) or form.startswith("-"):
            continue
        if _script_differs(form, record["word"]):
            continue
        if language == "it" and pos == "verb":
            form = _untaught(form)
        if language == "de" and pos == "noun" and tags == {"dative", "singular"} and form == record["word"] + "e":
            continue  # *dem Witze*, which survives only in set phrases, and is not tagged as old.
        if regions := sorted(tags & _REGIONS):
            tags -= _REGIONS
            form = f"{form} ({', '.join(regions)})"
        (tables[-1] if raw.get("source") else headline).append((frozenset(tags), form))
    return tables, headline


def _cell(blocks: Iterable[list[tuple[frozenset[str], str]]], row: Slot, column: Slot, ignored: frozenset[str]) -> str:
    """What fills a cell. The first table that has it answers alone: a Spanish verb's second one is of its
    reflexive, a Russian noun's of the old spelling."""
    wanted = _alternatives(row, column)
    for block in blocks:
        found: list[str] = []
        for tags in wanted:
            for given, form in block:
                if (given - ignored if not tags & ignored else given) == tags and form not in found:
                    found.append(form)
        if found and row.nth is not None:
            return found[row.nth] if len(found) == 2 else ""
        if found:
            return " / ".join(found[:_MOST_IN_A_CELL])
    return ""


def _table(layout: Layout, tables, headline) -> FormTable | None:
    blocks = [headline] if layout.headline else tables
    cells = [[_cell(blocks, row, column, layout.ignored) for column in layout.columns] for row in layout.rows]
    by_label = {row.label: index for index, row in enumerate(layout.rows)}
    for index, row in enumerate(layout.rows):
        if row.otherwise and any(cells[index]):
            other = cells[by_label[row.otherwise]]
            cells[index] = [cell or other[at] for at, cell in enumerate(cells[index])]

    columns = [at for at in range(len(layout.columns)) if any(line[at] for line in cells)]
    rows = [index for index, line in enumerate(cells) if any(line)]
    if not rows:
        return None
    grid = len(layout.columns) > 1
    filled = sum(bool(cells[index][at]) for index in rows for at in columns)
    # Half a table is a word the source describes in another way, and what is there may not mean what it seems to.
    if grid and (len(rows) * 2 < len(layout.rows) or filled * 3 < len(rows) * len(columns) * 2):
        return None
    return FormTable(title=layout.title, columns=[layout.columns[at].label for at in columns] if grid else [],
                     rows=[[layout.rows[index].label, *(cells[index][at] for at in columns)] for index in rows])


def only_a_form(records: list[dict]) -> bool:
    """Whether the entry says only that this is a form of another word (*piqué*, "inflection of picar")."""
    senses = [sense for record in records for sense in record.get("senses") or [] if sense.get("glosses")]
    return bool(senses) and all("form-of" in (sense.get("tags") or []) for sense in senses)


def tables_for(records: list[dict], language: str) -> list[FormTable]:
    """The tables of one part of speech of a headword, or none."""
    base = language.split("-", 1)[0].lower()
    pos = _INFLECTED.get(records[0].get("pos") or "")
    if not pos:
        return []
    found: list[FormTable] = []
    paradigms = 0
    for record in records:
        if only_a_form([record]) or paradigms >= _MOST_PARADIGMS:
            continue
        tables, headline = _blocks(record, base, pos)
        # A name has only what its headword line says: the cases of every Polish surname were 0.6 MB.
        layouts = () if record.get("pos") == "name" else LAYOUTS.get((base, pos), ())
        own = [table for layout in layouts if (table := _table(layout, tables, headline))]
        own = own or [table for layout in _HEADLINE if (table := _table(layout, tables, headline))]
        fresh = [table for table in own if table not in found]
        found.extend(fresh)
        paradigms += bool(fresh)
    return found


def _told(text: str, language: str, word: str) -> str:
    """An etymology without the tree of ancestors before it, one to a line, that says the same as the prose.

    The tree ends at the word itself, `German Haus`, with the prose on the next line or on the same one.
    """
    text = text.replace("\u2060", "").strip()
    if not text.startswith("Etymology tree\n"):
        return text
    lines = text.split("\n")
    ends = [at for at, line in enumerate(lines)
            if line.startswith(f"{language} ") and (len(line) < 60 or line.startswith(f"{language} {word} "))]
    if not ends:
        return ""
    whole = f"{language} {word} "
    rest = lines[ends[-1]][len(whole):] if lines[ends[-1]].startswith(whole) else ""
    return "\n".join([rest, *lines[ends[-1] + 1:]]).strip()


def etymologies_of(records: list[dict]) -> list[str]:
    """Where the word comes from, once for each of its origins."""
    found: list[str] = []
    for record in records:
        if only_a_form([record]):
            continue
        for raw in [record.get("etymology_text"), *(record.get("etymology_texts") or [])]:
            text = _told(raw or "", record.get("lang") or "", record["word"])
            if text and text not in found:
                found.append(text)
    return found
