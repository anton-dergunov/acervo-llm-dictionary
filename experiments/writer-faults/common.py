"""Shared by the writer-faults scripts: paths, LexiBeat from the vendored wheel, arms, prompts, rendering.

A prompt is built here exactly as production builds it (`services/stories.write_story`,
`stories/write.StoryWriter.write`, LexiBeat's `loop.write_script` and `services/loops.write`); an arm
only swaps prompt files and, with `sense`, says each loop word's definition beside its gloss.
"""

from __future__ import annotations

import json
import shutil
import sys
import types
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Any

EXP = Path(__file__).resolve().parent
ROOT = EXP.parents[1]
BUILD = EXP / "build"
RUNS = EXP / "runs"
ARMS = EXP / "arms"
WHEEL = next((ROOT / "vendor" / "lexibeat").glob("lexibeat-*.whl"))
STORY_PROMPT = ROOT / "prompts" / "acervo_story_write.md"
DB = ROOT / "data" / "starter" / "showcase-run" / "server" / "acervo.db"


def lexibeat_path() -> Path:
    """The vendored wheel, unpacked once under build/ (its prompts are read from files)."""
    target = BUILD / WHEEL.stem
    if not (target / "lexibeat" / "script.py").exists():
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(WHEEL) as wheel:
            wheel.extractall(target)
    return target


# Only LexiBeat's text modules are wanted; its package __init__ pulls in the audio stack, so the
# package is stood up bare and the pure modules are imported from it.
_package = types.ModuleType("lexibeat")
_package.__path__ = [str(lexibeat_path() / "lexibeat")]
sys.modules.setdefault("lexibeat", _package)

from lexibeat import formats as lb_formats  # noqa: E402
from lexibeat import programme as lb_programme  # noqa: E402
from lexibeat import script as lb_script  # noqa: E402
from lexibeat.language import Language  # noqa: E402
from lexibeat.vocab import Item  # noqa: E402

from acervo.services.reader import reader_section  # noqa: E402
from acervo.stories import write as story_write  # noqa: E402

BASE_LB_PROMPTS = lb_script.PROMPTS


def jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


# ── fault families ───────────────────────────────────────────────────────────

# A *language* fault is one a native would call wrong language: grammar, a wrong form, a word that
# cannot go with its subject, a calque, the wrong variety, the wrong sense, a bad translation. A *craft*
# fault leaves the language correct and makes a weaker text: the shape, the ending, the title, a frame
# or remark that misdescribes, a fact or contradiction. The first is the model's command of the language,
# the second is what a prompt can reach.
LANGUAGE = {"grammar", "word_form", "calque", "variety", "wrong_sense", "wrong_subject", "missing_argument",
            "translation", "new:typo", "new:wrong_word"}


def family(category: str) -> str:
    return "language" if category in LANGUAGE else "craft"


# ── arms ─────────────────────────────────────────────────────────────────────


@lru_cache(maxsize=None)
def arm(name: str) -> dict[str, Any]:
    """An arm: `baseline` is the repository's prompts; another is `arms/<name>/` holding
    `arm.json` ({"about", "sense"}), optionally `story_write.md` and `lexibeat/<part>.md`."""
    if name == "baseline":
        return {"name": name, "story": STORY_PROMPT.read_text(encoding="utf-8"), "lexibeat": BASE_LB_PROMPTS,
                "sense": False, "offered_only": False}
    folder = ARMS / name
    meta = json.loads((folder / "arm.json").read_text(encoding="utf-8"))
    story = folder / "story_write.md"
    parts = BUILD / "lexibeat-prompts" / name
    if parts.exists():
        shutil.rmtree(parts)
    shutil.copytree(BASE_LB_PROMPTS, parts)
    for one in (folder / "lexibeat").glob("*.md") if (folder / "lexibeat").exists() else ():
        shutil.copy(one, parts / one.name)
    return {"name": name, "story": (story if story.exists() else STORY_PROMPT).read_text(encoding="utf-8"),
            "lexibeat": parts, "sense": bool(meta.get("sense")), "offered_only": bool(meta.get("offered_only"))}


# ── prompts ──────────────────────────────────────────────────────────────────


def with_reader(text: str, vocabulary: dict[str, Any], *, note: bool) -> str:
    """`services/reader.with_reader` for an account with no standing rules (the showcase's)."""
    section = reader_section(vocabulary, note=note)
    return f"{text}\n\n{section}" if section else text


def story_prompt(entry: dict[str, Any], arm_name: str) -> str:
    s = entry["story"]
    request = story_write.build_request(
        language=entry["language"]["code"], language_name=entry["language"]["name"], words=s["words"],
        story_type_brief=s["brief"], story_type_label=s["label"], parts=s["parts"], guidance=s["guidance"])
    template = with_reader(arm(arm_name)["story"], entry["vocabulary"], note=True)
    return f"{template}\n\n{story_write.HEADING}\n\n{json.dumps(request, ensure_ascii=False, indent=2)}\n"


def loop_format(entry: dict[str, Any]):
    return lb_formats.resolve(lb_formats.load(entry["loop"]["format"]), entry["loop"]["switches"])


def loop_items(entry: dict[str, Any], sense: bool) -> list[Item]:
    items = []
    for one in entry["loop"]["items"]:
        target = one["target"]
        if sense and one.get("definition"):
            target = f"{target} ({one['definition']})"
        items.append(Item(one["source"], target, one.get("emotion") or ""))
    return items


def loop_need(entry: dict[str, Any]):
    fmt = loop_format(entry)
    target = Language(**entry["loop"]["target_language"])
    table = lb_programme.phrases(target.code) or {}   # lexibeat.loop.missing_phrases
    missing = [key for key in lb_programme.phrase_keys(fmt) if not table.get(key)]
    return lb_script.needs(fmt, missing_phrases=missing)


def loop_prompt(entry: dict[str, Any], arm_name: str) -> str:
    chosen = arm(arm_name)
    lb_script.PROMPTS = chosen["lexibeat"]
    lb_script._part.cache_clear()
    try:
        text = lb_script.prompt(
            loop_need(entry), loop_items(entry, chosen["sense"]),
            source_language=Language(**entry["loop"]["source_language"]),
            target_language=Language(**entry["loop"]["target_language"]))
    finally:
        lb_script.PROMPTS = BASE_LB_PROMPTS
        lb_script._part.cache_clear()
    if chosen["offered_only"]:
        text = offered_only(text, loop_need(entry), entry)
    return with_reader(text, entry["vocabulary"], note=False)


def offered_only(text: str, need, entry: dict[str, Any]) -> str:
    """What a LexiBeat change would do in `script.prompt`: describe only the remark and callback
    kinds the format offers, and say how many beats a story takes ({{beats}})."""
    kinds = set(need.remark_kinds) | set(need.callback_kinds)
    kept = [line for line in text.split("\n")
            if not (line.startswith("- `") and line[3:].split("`")[0] in
                    {"contrast", "register", "false_friend", "mnemonic", "culture", "joke"} - kinds)]
    text = "\n".join(kept)
    if need.chunk:
        text = text.replace("{{beats}}", str(-(-len(entry["loop"]["items"]) // need.chunk)))
    return text


def prompt_for(entry: dict[str, Any], arm_name: str) -> str:
    return story_prompt(entry, arm_name) if entry["writer"] == "story" else loop_prompt(entry, arm_name)


# ── reading and showing an output ───────────────────────────────────────────


def check_story(entry: dict[str, Any], parsed: Any) -> dict[str, Any]:
    """The production contract (`write.parse_reply`): usable, and which words it used."""
    words = entry["story"]["words"]
    wanted = [w["id"] for w in words]
    try:
        written = story_write.parse_reply(parsed, words, entry["story"]["parts"])
    except story_write.StoryRefused as refused:
        return {"usable": False, "error": f"refused: {refused.reason}"}
    except ValueError as error:
        return {"usable": False, "error": str(error)}
    unused = written.unused(wanted)
    return {"usable": True, "unused": len(unused), "parts": len(written.parts),
            "longest_part": max(len(p.text) for p in written.parts)}


def check_loop(entry: dict[str, Any], text: str) -> dict[str, Any]:
    """LexiBeat's own reader (`script.parse`) decides whether the reply is usable."""
    try:
        script = lb_script.parse(text, loop_need(entry), len(entry["loop"]["items"]))
    except lb_script.ScriptError as error:
        return {"usable": False, "error": str(error)}
    lines = [line for beat in script.beats for line in beat]
    return {"usable": True, "beats": len(script.beats),
            "long_lines": sum(len(line.text.split()) > 10 for line in lines)}


def render_story(entry: dict[str, Any], output: dict[str, Any]) -> str:
    lines = [f"Title: {output.get('title', '')}", ""]
    for number, part in enumerate(output.get("parts") or [], 1):
        lines += [f"Part {number} — heading: {part.get('heading', '')}", part.get("text", ""), ""]
    return "\n".join(lines).strip()


def _line(prefix: str, line: dict[str, Any] | None) -> list[str]:
    if not line:
        return []
    out = [f"{prefix}: {line.get('text', '')}"]
    if line.get("translation"):
        out.append(f"    translation: {line['translation']}")
    if line.get("quoted"):
        out.append(f"    quoted: {json.dumps(line['quoted'], ensure_ascii=False)}")
    return out


def render_loop(entry: dict[str, Any], script: dict[str, Any]) -> str:
    """The script as a listener meets it, in teaching order, every line with who says it."""
    items = entry["loop"]["items"]
    learner = entry["loop"]["target_language"]["name"]
    language = entry["loop"]["source_language"]["name"]
    out: list[str] = []
    out += _line(f"INTRO (guide, {learner})", script.get("intro"))
    for group in script.get("groups") or []:
        names = ", ".join(items[i]["source"] for i in group.get("items", []) if isinstance(i, int) and i < len(items))
        out.append(f"GROUP TITLE (guide, {learner}): {group.get('title', '')}   [words: {names}]")
    if script.get("title"):
        out.append(f"STORY TITLE ({learner}): {script['title']}")
    by_item = {w.get("item"): w for w in script.get("words") or [] if isinstance(w, dict)}
    order = script.get("order") or [w.get("item") for w in script.get("words") or [] if isinstance(w, dict)]
    for index in order or range(len(items)):
        if not isinstance(index, int) or index >= len(items):
            continue
        word = by_item.get(index, {})
        out.append(f"WORD {index}: {items[index]['source']} — {items[index]['target']}")
        out += [f"  {s}" for s in _line(f"example (native, {language})", word.get("example"))]
        remark = word.get("remark")
        if remark:
            out += [f"  {s}" for s in _line(f"remark [{remark.get('kind')}] (guide, {learner})", remark)]
        callback = word.get("callback")
        if callback:
            out.append(f"  callback [{callback.get('kind')}] refers to word {callback.get('refers_to')}:")
            for line in callback.get("lines") or []:
                out += [f"    {s}" for s in _line(f"{line.get('speaker', 'native')}", line)]
    beats = script.get("beats") or []
    if beats:
        chunk = loop_need(entry).chunk or max(1, len(items) // max(1, len(beats)))
        out.append("STORY BEATS (each told after its group of words is taught):")
        for number, beat in enumerate(beats):
            taught = (order or list(range(len(items))))[number * chunk:(number + 1) * chunk]
            names = ", ".join(items[i]["source"] for i in taught if isinstance(i, int) and i < len(items))
            out.append(f"  Beat {number + 1} [after: {names}]")
            for line in beat.get("lines") or []:
                out += [f"    {s}" for s in _line(f"native, {language}", line)]
    out += _line(f"OUTRO (guide, {learner})", script.get("outro"))
    return "\n".join(out)


def render(entry: dict[str, Any], output: dict[str, Any]) -> str:
    return render_story(entry, output) if entry["writer"] == "story" else render_loop(entry, output)
