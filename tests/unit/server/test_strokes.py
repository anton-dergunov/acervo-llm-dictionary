"""The stroke data the Write sheet draws and checks characters with (`docs/features/writing.md`)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from acervo.services.strokes import file_name

ROOT = Path(__file__).resolve().parents[3]
PIN = ROOT / "deploy" / "acervo" / "strokes" / "pin.json"
DATASET = "hanzi-writer-data@2.0.1"
JAPANESE = "kanjivg@r20260714"
REN = {"strokes": ["M 1 1 L 2 2 Z", "M 3 3 L 4 4 Z"], "medians": [[[1, 1], [2, 2]], [[3, 3], [4, 4]]]}


@pytest.fixture
def held(server, tmp_path, monkeypatch):
    directory = tmp_path / "strokes" / "zh"
    directory.mkdir(parents=True)
    (directory / "dataset.json").write_text(json.dumps({"dataset": DATASET}))
    (directory / file_name("人")).write_text(json.dumps(REN), encoding="utf-8")
    (directory / file_name("女")).write_text(json.dumps({**REN, "radStrokes": [0, 1], "extra": True}), encoding="utf-8")
    japanese = tmp_path / "strokes" / "ja"
    japanese.mkdir()
    (japanese / "dataset.json").write_text(json.dumps({"dataset": JAPANESE}))
    (japanese / file_name("人")).write_text(json.dumps({"medians": REN["medians"], "ends": "ss"}), encoding="utf-8")
    (japanese / file_name("あ")).write_text(json.dumps({"medians": REN["medians"], "ends": ".s"}), encoding="utf-8")
    monkeypatch.setattr(server.settings, "strokes_path", tmp_path / "strokes")
    return server


def activity_lines(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name == "acervo.activity"]


def test_it_answers_each_character_it_holds_with_its_strokes_and_medians(held):
    answer = held.get("/strokes", params={"language": "zh", "characters": "人女"})
    assert answer.status_code == 200
    body = answer.json()["data"]
    assert body["dataset"] == DATASET
    assert body["characters"]["人"] == REN
    assert body["missing"] == []


def test_it_passes_the_radical_on_and_nothing_the_interface_does_not_draw_with(held):
    entry = held.get("/strokes", params={"language": "zh", "characters": "女"}).json()["data"]["characters"]["女"]
    assert entry["radStrokes"] == [0, 1]
    assert "extra" not in entry


def test_a_character_it_does_not_hold_is_named_and_written_down(held, caplog):
    with caplog.at_level("WARNING", logger="acervo.activity"):
        body = held.get("/strokes", params={"language": "zh", "characters": "人𠮷人"}).json()["data"]
    assert list(body["characters"]) == ["人"]
    assert body["missing"] == ["𠮷"]
    assert any("strokes missing" in line and "language=zh" in line and "characters=𠮷" in line for line in activity_lines(caplog))


def test_a_server_built_without_the_dataset_says_so_and_writes_it_down(server, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(server.settings, "strokes_path", tmp_path / "nowhere")
    with caplog.at_level("WARNING", logger="acervo.activity"):
        answer = server.get("/strokes", params={"language": "zh", "characters": "人"})
    assert answer.status_code == 503
    assert answer.json()["error"]["code"] == "strokes_unavailable"
    assert "no stroke data" in answer.json()["error"]["message"]
    assert any("code=strokes_unavailable" in line for line in activity_lines(caplog))


@pytest.mark.parametrize("asked, code", [("", "characters_required"), ("人a", "not_a_character"),
                                         ("../x", "not_a_character")])
def test_it_refuses_what_is_not_a_list_of_chinese_characters(held, asked, code):
    answer = held.get("/strokes", params={"language": "zh", "characters": asked})
    assert answer.status_code == 400
    assert answer.json()["error"]["code"] == code


def test_a_character_is_answered_the_way_the_language_asked_for_writes_it(held):
    answer = held.get("/strokes", params={"language": "ja", "characters": "人あ"}).json()["data"]
    assert answer["dataset"] == JAPANESE
    assert answer["characters"]["人"] == {"medians": REN["medians"], "ends": "ss"}
    assert answer["missing"] == []


@pytest.mark.parametrize("language", ["", "ko", "../zh"])
def test_a_language_without_stroke_data_is_refused(held, language):
    answer = held.get("/strokes", params={"language": language, "characters": "人"})
    assert answer.status_code == 400
    assert answer.json()["error"]["code"] == "no_strokes_for_language"


def test_a_batch_is_bounded(held):
    many = "".join(chr(0x4E00 + index) for index in range(201))
    answer = held.get("/strokes", params={"language": "zh", "characters": many})
    assert answer.status_code == 400
    assert answer.json()["error"]["code"] == "too_many_characters"


def test_it_needs_a_session(held):
    assert held.client.get("/api/acervo/v1/strokes", params={"language": "zh", "characters": "人"}).status_code == 401


# ── the fetcher the image and a laptop share ────────────────────────────────


def fetcher():
    spec = importlib.util.spec_from_file_location("strokes_fetch", PIN.parent / "fetch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_fetcher_writes_only_single_characters_and_the_licence(tmp_path):
    import tarfile

    module = fetcher()

    def member(name: str) -> tarfile.TarInfo:
        info = tarfile.TarInfo(name)
        info.type = tarfile.REGTYPE
        return info

    assert module.wanted(member("package/人.json"), "ARPHICPL.TXT") == "4eba.json"
    assert module.wanted(member("package/ARPHICPL.TXT"), "ARPHICPL.TXT") == "ARPHICPL.TXT"
    for name in ("package/package.json", "package/APL/gb/ARPHICPL.TXT", "package/../人.json", "other/人.json",
                 "package/a.json", "package/人人.json"):
        assert module.wanted(member(name), "ARPHICPL.TXT") is None, name


def test_a_characters_file_is_named_alike_by_what_writes_it_and_what_reads_it():
    for character in "人が𠮷":
        assert fetcher().file_name(character) == file_name(character)
        assert file_name(character).isascii()


def test_the_fetcher_checks_each_folder_against_the_pin(tmp_path):
    module = fetcher()
    for pin in json.loads(PIN.read_text())["datasets"].values():
        folder = tmp_path / pin["package"]
        assert "no stroke data" in module.check(folder, pin)
        folder.mkdir()
        (folder / "dataset.json").write_text(json.dumps({"dataset": "another@1.0.0"}))
        assert "the pin names" in module.check(folder, pin)
        (folder / "dataset.json").write_text(json.dumps({"dataset": module.dataset_name(pin)}))
        assert module.check(folder, pin) is None


def test_a_curve_becomes_points_in_the_interfaces_box():
    module = fetcher()
    # KanjiVG's box is 109 wide with y down; the interface's is 1024 wide with y up from 900.
    line = module.centre_line("M10,20c10,0,20,0,30,0")
    assert line[0] == [94, 712] and line[-1] == [376, 712]
    assert all(b[0] > a[0] for a, b in zip(line, line[1:]))
    # Absolute and relative, spelled out and mirrored, are one curve.
    spelled = module.centre_line("M10,20C10,30,20,40,30,40C40,40,50,30,50,20")
    assert module.centre_line("M10,20c0,10,10,20,20,20s20-10,20-20") == spelled
    with pytest.raises(ValueError, match="unexpected"):
        module.centre_line("M10,20L30,40")


KANJI = """<kanjivg xmlns:kvg="http://kanjivg.tagaini.net">
<kanji id="kvg:kanji_04eba"><g kvg:element="人" kvg:radical="general">
<path id="a-s1" kvg:type="㇒" d="M50,10c0,30,-20,60,-40,80"/><path id="a-s2" kvg:type="㇏" d="M50,30c5,20,20,50,45,60"/></g></kanji>
<kanji id="kvg:kanji_04e86"><g><path id="b-s1" kvg:type="㇇" d="M20,20c10,0,40,0,50,0"/>
<g kvg:radical="tradit"><path id="b-s2" kvg:type="㇚" d="M50,30c0,20,0,40,-10,60"/></g></g></kanji>
<kanji id="kvg:kanji_0304c"><g><path id="c-s1" d="M1,1c1,1,2,2,3,3"/><path id="c-s2" d="M1,1c1,1,2,2,3,3"/>
<path id="c-s3" d="M1,1c1,1,2,2,3,3"/><path id="c-s4" d="M1,1c1,1,2,2,3,3"/><path id="c-s5" d="M1,1c1,1,2,2,3,3"/></g></kanji>
<kanji id="kvg:kanji_00041"><g><path id="d-s1" d="M1,1c1,1,2,2,3,3"/></g></kanji>
<kanji id="kvg:kanji_0f9a8"><g><path id="e-s1" d="M1,1c1,1,2,2,3,3"/></g></kanji>
</kanjivg>"""


def test_kanjivg_is_written_as_centre_lines_with_how_each_stroke_ends(tmp_path):
    import gzip

    module = fetcher()
    pin = json.loads(PIN.read_text())["datasets"]["ja"]
    assert module.write_kanjivg(gzip.compress(KANJI.encode()), tmp_path, pin) == 3
    # Neither a Latin letter nor a compatibility duplicate of 令.
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(["4eba.json", "4e86.json", "304c.json", "LICENSE.txt"])
    read = lambda one: json.loads((tmp_path / file_name(one)).read_text(encoding="utf-8"))  # noqa: E731
    assert (read("人")["ends"], read("人")["radStrokes"]) == ("ss", [0, 1])
    assert (read("了")["ends"], read("了")["radStrokes"]) == ("sh", [1])
    # Kana follow the table, a voiced one the plain one's with its marks stopped.
    assert read("が")["ends"] == "hs..."
    assert "Ulrich Apel" in (tmp_path / "LICENSE.txt").read_text(encoding="utf-8")


def test_the_fetcher_runs_where_the_image_puts_it(tmp_path):
    """The image copies it to `/app/strokes-pin/fetch.py`, two directories from the root, with no
    checkout around it. A first version found the checkout's `vendor/` while it was imported, and the
    build failed there and nowhere else."""
    source = (PIN.parent / "fetch.py").read_text(encoding="utf-8")
    module: dict = {"__file__": "/app/strokes-pin/fetch.py", "__name__": "strokes_fetch_in_image"}
    exec(compile(source, "/app/strokes-pin/fetch.py", "exec"), module)
    assert module["main"]([str(tmp_path / "strokes"), "--pin", str(PIN), "--check"]) == 1


def test_the_interface_expects_the_datasets_the_pin_names():
    """The device keys what it keeps by dataset, so a pin moved without the interface would leave
    every device asking for records it can never find under the name it uses."""
    from acervo.services import strokes

    datasets = json.loads(PIN.read_text())["datasets"]
    assert tuple(datasets) == strokes.LANGUAGES
    store = (ROOT / "web" / "src" / "writing" / "strokeStore.ts").read_text(encoding="utf-8")
    for language, pin in datasets.items():
        assert f'{language}: "{pin["package"]}@{pin["version"]}"' in store
