"""`scripts/starter/make_showcase.py`: what is asked for, what counts as made, and whose credentials.

None of it needs a server, a provider or the network: the launcher's decisions are functions.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("make_showcase", REPO_ROOT / "scripts" / "starter" / "make_showcase.py")
make = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = make
_spec.loader.exec_module(make)

ACCOUNT, PROJECT = "learner@account.example.com", "acervo-example"
VOCABULARY = "vocabulary00001"


def lexeme(identifier: str, lemma: str, pos: str = "noun", gloss: str | None = "gloss", **more: Any) -> dict[str, Any]:
    return {"id": identifier, "vocabularyId": VOCABULARY, "lemma": lemma, "pos": pos, "primaryGloss": gloss,
            "deleted": False, **more}


# ── what is asked for ──


def test_the_showcase_asks_for_three_stories_and_three_loops_of_four_parts_in_every_starter() -> None:
    parts, selections = make.load_showcase()
    assert parts == 4
    assert len(selections) == 20
    assert all(len(one.stories) == 3 and len(one.loops) == 3 for one in selections.values())
    assert {loop.format for one in selections.values() for loop in one.loops} == {"classic", "radio-lesson", "story"}


def test_a_word_is_named_by_its_lemma_and_by_its_part_of_speech_where_two_share_one() -> None:
    _, selections = make.load_showcase()
    words = [word for loop in selections["hi-IN"].loops for word in loop.words]
    assert make.Word("खाना", "verb") in words
    assert make.Word("ब्रेड") in words


def test_words_are_found_in_the_order_asked_and_only_in_their_vocabulary() -> None:
    lexemes = [lexeme("aaaaaaaaaaaaaaa", "perro"), lexeme("bbbbbbbbbbbbbbb", "boda"),
               {**lexeme("ccccccccccccccc", "perro"), "vocabularyId": "other0000000000"}]
    assert make.word_ids([make.Word("boda"), make.Word("perro")], lexemes, VOCABULARY) == ["bbbbbbbbbbbbbbb", "aaaaaaaaaaaaaaa"]


def test_a_missing_word_a_shared_lemma_and_a_deleted_word_are_each_refused_by_name() -> None:
    lexemes = [lexeme("aaaaaaaaaaaaaaa", "yemek", "noun"), lexeme("bbbbbbbbbbbbbbb", "yemek", "verb"),
               lexeme("ccccccccccccccc", "su", deleted=True)]
    with pytest.raises(make.ShowcaseError, match=r"2 words are yemek; name the part of speech"):
        make.word_ids([make.Word("yemek")], lexemes, VOCABULARY)
    assert make.word_ids([make.Word("yemek", "verb")], lexemes, VOCABULARY) == ["bbbbbbbbbbbbbbb"]
    with pytest.raises(make.ShowcaseError, match=r"there is no word su; .*there is no word ekmek|there is no word su"):
        make.word_ids([make.Word("su"), make.Word("ekmek")], lexemes, VOCABULARY)


def test_a_loop_refuses_a_word_it_cannot_say_and_a_story_does_not() -> None:
    lexemes = [lexeme("aaaaaaaaaaaaaaa", "pan", gloss="  ")]
    with pytest.raises(make.ShowcaseError, match="no primaryGloss"):
        make.word_ids([make.Word("pan")], lexemes, VOCABULARY, glossed=True)
    assert make.word_ids([make.Word("pan")], lexemes, VOCABULARY) == ["aaaaaaaaaaaaaaa"]


def test_composed_and_decomposed_letters_are_the_same_word() -> None:
    lexemes = [lexeme("aaaaaaaaaaaaaaa", "camión")]                       # composed
    assert make.word_ids([make.Word("camión")], lexemes, VOCABULARY) == ["aaaaaaaaaaaaaaa"]   # decomposed


def test_a_story_is_asked_for_as_the_dialog_asks_and_its_note_only_when_there_is_one() -> None:
    plain = make.StoryAsk("A dog", "funny", "pixar-3d", None, ())
    noted = make.StoryAsk("Muertos", "cultures", "folk-naive", "An ofrenda.", ())
    body = make.story_request(plain, 4, VOCABULARY, ["aaaaaaaaaaaaaaa"])
    assert body == {"deviceId": make.DEVICE, "vocabularyId": VOCABULARY, "lexemeIds": ["aaaaaaaaaaaaaaa"],
                    "typeId": "funny", "styleId": "pixar-3d", "parts": 4}
    assert make.story_request(noted, 4, VOCABULARY, [])["guidance"] == "An ofrenda."


SCHEMA = {"writerAvailable": True, "mixesLanguages": True, "formats": [
    {"id": "classic", "switches": {}, "requires": [], "fallback": None},
    {"id": "radio-lesson", "requires": ["writer", "multilingual_voice"], "fallback": "classic",
     "switches": {"repetitions": {"default": "3", "choices": ["2", "3", "4"]}, "quiz": {"default": True}}},
]}


def test_a_loop_is_asked_for_with_its_formats_own_defaults_and_no_music_chosen() -> None:
    body = make.loop_request(make.LoopAsk("Around town", "radio-lesson", ()), VOCABULARY, ["aaaaaaaaaaaaaaa"], SCHEMA)
    assert body["switches"] == {"repetitions": "3", "quiz": True}
    assert body["format"] == "radio-lesson"
    assert "family" not in body and "seed" not in body


def test_a_format_that_would_fall_back_is_refused_rather_than_made_as_another() -> None:
    assert make.format_problem("classic", SCHEMA) is None
    assert make.format_problem("radio-lesson", SCHEMA) is None
    assert "needs writer" in make.format_problem("radio-lesson", {**SCHEMA, "writerAvailable": False})
    assert "no format echo" in make.format_problem("echo", SCHEMA)


# ── what counts as made ──


def test_a_story_is_whole_when_every_part_is_written_drawn_and_read() -> None:
    whole = [{"imageRef": f"p{n}.webp", "audioSegments": [{"audioRef": "a"}]} for n in range(4)]
    assert make.story_problem(whole, 4, True) is None
    assert make.story_problem(whole[:3], 4, True) == "3 of 4 parts written"
    undrawn = [{**whole[0], "imageRef": None}, *whole[1:]]
    assert make.story_problem(undrawn, 4, True) == "no picture for part 1"
    unread = [*whole[:3], {**whole[3], "audioSegments": []}]
    assert make.story_problem(unread, 4, True) == "no narration for part 4"
    assert make.story_problem(unread, 4, False) is None


def test_a_story_part_read_by_a_voice_that_takes_no_direction_is_named() -> None:
    directed = {("vertex", "gemini-3.1-flash-tts-preview"), ("vertex", "gemini-2.5-flash-tts")}
    read = {"audioSegments": [{"audioRef": "a"}], "audioProviderId": "vertex"}
    parts = [{**read, "audioModelId": "Wavenet"}, {**read, "audioModelId": "gemini-2.5-flash-tts"},
             {**read, "audioModelId": "gemini-3.1-flash-tts-preview"}, {"audioSegments": []}]
    assert make.plain_parts(parts, directed) == [1], "an unread part is not a plain one"


def test_a_remake_is_named_by_starter_and_idea_and_refused_when_either_is_unknown() -> None:
    _, selections = make.load_showcase()
    story, loop = selections["ru"].stories[0].idea, selections["ru"].loops[0].idea
    assert make.remakes([f"ru:{story}", f"ru: {loop}"], selections) == {"ru": [("stories", story), ("loops", loop)]}
    with pytest.raises(make.ShowcaseError, match="no starter 'xx'"):
        make.remakes(["xx:anything"], selections)
    with pytest.raises(make.ShowcaseError, match="has no story or loop 'Nothing'"):
        make.remakes(["ru:Nothing"], selections)


def test_a_loop_is_whole_when_it_has_a_track_and_is_the_format_that_was_asked_for() -> None:
    assert make.loop_problem({"audioRef": "t.mp3", "format": "classic", "fallbackFrom": None}, "classic") is None
    assert make.loop_problem({"audioRef": None, "format": "classic"}, "classic") == "no track"
    fallen = {"audioRef": "t.mp3", "format": "classic", "fallbackFrom": "radio-lesson"}
    assert make.loop_problem(fallen, "radio-lesson") == "made as classic instead of radio-lesson"


# ── whose credentials ──


ENTRY = {"id": "vertex", "family": "google-cloud", "settings": {"project": PROJECT}, "credentials": "~/x.json"}
FILE = {"type": "authorized_user", "quota_project_id": PROJECT, "account": ACCOUNT, "refresh_token": "secret"}


def test_credentials_of_the_named_account_and_project_pass() -> None:
    assert make.credential_problems(ENTRY, FILE, ACCOUNT, PROJECT) == []


def test_credentials_of_another_account_project_or_kind_are_each_named() -> None:
    assert make.credential_problems(ENTRY, {**FILE, "account": "other@account.example.com"}, ACCOUNT, PROJECT) == [
        f"the credentials are other@account.example.com's, not {ACCOUNT}'s"]
    assert "quota project" in make.credential_problems(ENTRY, {**FILE, "quota_project_id": "elsewhere"}, ACCOUNT, PROJECT)[0]
    assert "bills project elsewhere" in make.credential_problems(
        {**ENTRY, "settings": {"project": "elsewhere"}}, FILE, ACCOUNT, PROJECT)[0]
    assert "a person's sign-in was expected" in make.credential_problems(
        ENTRY, {**FILE, "type": "service_account"}, ACCOUNT, PROJECT)[0]


def test_credentials_are_refused_unless_the_file_or_google_says_whose_they_are() -> None:
    assert make.identity_problems(ACCOUNT, ACCOUNT, ACCOUNT) == []
    assert make.identity_problems(None, ACCOUNT, ACCOUNT) == []          # a file that names no one, Google does
    assert make.identity_problems(ACCOUNT, None, ACCOUNT) == []          # Google reveals no email, the file does
    assert "cannot be checked" in make.identity_problems(None, None, ACCOUNT)[0]
    assert "Google says these credentials are other@account.example.com's" in make.identity_problems(
        ACCOUNT, "other@account.example.com", ACCOUNT)[0]


def test_a_refresh_token_google_attributes_to_another_account_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    class Held:
        token = "access"

        @classmethod
        def from_authorized_user_info(cls, _info: dict) -> "Held":
            return cls()

        def refresh(self, _request: object) -> None:
            return None

    monkeypatch.setattr("google.oauth2.credentials.Credentials", Held)

    class Answer:
        status_code = 200

        def json(self) -> dict:
            return {"email": "other@account.example.com"}

    assert make.token_account(FILE, http=lambda *_a, **_k: Answer()) == "other@account.example.com"
    Answer.json = lambda self: {"scope": "cloud-platform"}                               # type: ignore[method-assign]
    assert make.token_account(FILE, http=lambda *_a, **_k: Answer()) is None


WRITER = "gemini-api"


def view(*, providers: list[str] | None = None, account: str | None = ACCOUNT, project: str = PROJECT,
         ok: bool = True, chains: dict[str, list[str]] | None = None) -> dict[str, Any]:
    return {
        "providers": [{"id": one, "settings": {"project": project}, "credential": {"account": account},
                       "check": {"ok": ok, "said": "Works"}} for one in (providers or ["vertex", WRITER])],
        "chains": {kind: {"pairs": [{"provider": one, "model": "m"} for one in pairs]}
                   for kind, pairs in (chains or {"text": [WRITER], "quick": [WRITER], "image": ["vertex"],
                                                  "audioExpressive": ["vertex"]}).items()},
    }


def test_a_server_holding_the_two_providers_each_for_its_own_orders_is_accepted() -> None:
    assert make.provider_problems(view(), ACCOUNT, PROJECT) == []


def test_an_extra_provider_another_account_a_failed_check_or_a_wandering_order_is_refused() -> None:
    assert "not only vertex and gemini-api" in make.provider_problems(
        view(providers=["vertex", WRITER, "groq"]), ACCOUNT, PROJECT)[0]
    assert "not only vertex and gemini-api" in make.provider_problems(view(providers=["vertex"]), ACCOUNT, PROJECT)[0]
    assert "credentials are other@account.example.com's" in make.provider_problems(
        view(account="other@account.example.com"), ACCOUNT, PROJECT)[0]
    assert make.provider_problems(view(account=None), ACCOUNT, PROJECT) == []   # a file that names no one
    assert "bills elsewhere" in make.provider_problems(view(project="elsewhere"), ACCOUNT, PROJECT)[0]
    assert "did not pass" in make.provider_problems(view(ok=False), ACCOUNT, PROJECT)[0]
    # the writing may not leave for Vertex nor the pictures and voices for the key-billed provider
    assert "text order reaches vertex" in make.provider_problems(
        view(chains={"text": [WRITER, "vertex"]}), ACCOUNT, PROJECT)[0]
    assert "image order reaches gemini-api" in make.provider_problems(
        view(chains={"image": ["vertex", WRITER]}), ACCOUNT, PROJECT)[0]


def test_every_order_is_pinned_to_its_own_provider_and_expressive_voices_take_a_direction() -> None:
    chains = make.chains_for(
        {"image": [{"id": "i1"}], "audio": [{"id": "Wavenet"}, {"id": "tts-a", "direction": True}], "text": [{"id": "x"}]},
        {"text": [{"id": "t1"}, {"id": "t2"}], "audio": [{"id": "never"}]})
    assert chains["text"] == chains["quick"] == [{"provider": "gemini-api", "model": "t1"},
                                                  {"provider": "gemini-api", "model": "t2"}]
    assert chains["image"] == [{"provider": "vertex", "model": "i1"}]
    assert [pair["model"] for pair in chains["audioPlain"]] == ["Wavenet", "tts-a"]
    assert [pair["model"] for pair in chains["audioExpressive"]] == ["tts-a"]
    assert {pair["provider"] for kind in ("audioPlain", "audioExpressive") for pair in chains[kind]} == {"vertex"}


def log_line(pair: str, caller: str = "story") -> str:
    return f"2026-12-05 10:00:00 INFO {caller} {pair} ok in 1.20s in=10 out=5"


def test_the_call_log_is_audited_for_any_pair_that_is_not_the_one_provider() -> None:
    rows, elsewhere = make.call_audit([log_line("gemini-api:gemini-3.5-flash-lite"), log_line("vertex:Wavenet", "take")])
    assert len(rows) == 2 and elsewhere == []
    _, elsewhere = make.call_audit([log_line("vertex:Wavenet"), log_line("groq:openai/gpt-oss-120b")])
    assert elsewhere == ["groq:openai/gpt-oss-120b"]


# ── the scratch directory ──


def test_a_scratch_directory_begun_for_one_account_refuses_another(tmp_path: Path) -> None:
    expectation = {"account": ACCOUNT, "project": PROJECT, "credentials": "abc"}
    expectation = {**expectation, "writing key": "k1"}
    make.Scratch(tmp_path).open(expectation)
    again = make.Scratch(tmp_path)
    again.open(expectation)                                         # the same: carries on
    assert again.state["email"].endswith("@scratch.example.com")
    with pytest.raises(make.ShowcaseError, match="account"):
        make.Scratch(tmp_path).open({**expectation, "account": "other@account.example.com"})
    with pytest.raises(make.ShowcaseError, match="credentials"):
        make.Scratch(tmp_path).open({**expectation, "credentials": "changed"})
    with pytest.raises(make.ShowcaseError, match="writing key"):
        make.Scratch(tmp_path).open({**expectation, "writing key": "another"})
    assert (tmp_path / "state.json").stat().st_mode & 0o077 == 0     # it holds a password: owner only


def test_the_writing_key_is_remembered_as_a_digest_and_never_as_itself() -> None:
    digest = make.key_digest({"id": "gemini-api", "key": "AIza-secret"})
    assert "AIza" not in digest and len(digest) == 64
    with pytest.raises(make.ShowcaseError, match="has no key"):
        make.key_digest({"id": "gemini-api"})


def test_what_is_made_is_remembered_across_runs(tmp_path: Path) -> None:
    scratch = make.Scratch(tmp_path)
    scratch.open({"account": ACCOUNT, "project": PROJECT, "credentials": "abc"})
    scratch.made = {"es-MX": {"vocabularyId": VOCABULARY, "stories": {"A dog": {"id": "s", "jobId": "j"}}, "loops": {}}}
    scratch.save_made()
    later = make.Scratch(tmp_path)
    later.open({"account": ACCOUNT, "project": PROJECT, "credentials": "abc"})
    assert later.made == scratch.made


class Deleting:
    """A client that answers every job as done and remembers what it was asked to delete."""

    def __init__(self) -> None:
        self.deleted: list[str] = []

    def job(self, identifier: str) -> dict[str, Any]:
        return {"id": identifier, "state": "done"}

    def call(self, method: str, path: str, **options: Any) -> Any:
        assert method == "DELETE" and options["headers"] == {"X-Acervo-Device": make.DEVICE}
        self.deleted.append(path.rsplit("/", 1)[-1])
        return {}


def test_a_remake_deletes_once_and_a_repeated_command_resumes_instead_of_deleting_again(tmp_path: Path) -> None:
    scratch = make.Scratch(tmp_path)
    scratch.open({"account": ACCOUNT})
    scratch.made = {"ru": {"vocabularyId": VOCABULARY, "stories": {"Dog": {"id": "story1", "jobId": "j1"}}, "loops": {}}}
    run = make.Run.__new__(make.Run)
    run.scratch, run.client = scratch, Deleting()

    run.remake("ru", [("stories", "Dog")], again=False)
    assert run.client.deleted == ["story1"] and "Dog" not in scratch.made["ru"]["stories"]
    scratch.made["ru"]["stories"]["Dog"] = {"id": "story2", "jobId": "j2"}  # asked for afresh

    run.remake("ru", [("stories", "Dog")], again=False)
    assert run.client.deleted == ["story1"], "the same command run again keeps the new one"
    run.remake("ru", [("stories", "Dog")], again=True)
    assert run.client.deleted == ["story1", "story2"]
    assert json.loads((tmp_path / "showcase-made.json").read_text())["ru"]["remade"] == {"stories:Dog": "story2"}


def test_the_children_see_no_credential_of_this_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/somewhere.json")
    monkeypatch.setenv("GEMINI_API_KEY", "key")
    monkeypatch.setenv("PATH", "/usr/bin")
    environment = make.scrubbed({"ACERVO_DB_PATH": "/scratch/db"})
    assert environment["ACERVO_DB_PATH"] == "/scratch/db" and environment["PATH"] == "/usr/bin"
    assert not [name for name in environment if "GOOGLE" in name or "KEY" in name]


def test_the_launcher_names_no_account_project_or_path_of_the_owners() -> None:
    text = (REPO_ROOT / "scripts" / "starter" / "make_showcase.py").read_text(encoding="utf-8")
    assert "@gmail" not in text and "/Users/" not in text and "acervo-5" not in text
    json.loads(json.dumps(make.chains_for({}, {})))                  # importable without side effects


# ── corrections ──────────────────────────────────────────────────────────


def test_a_correction_is_made_once_then_reads_as_already_made():
    revisions = [make.Revision("Ребёнок счастливый.", "Счастливый ребёнок смеётся.", "short form"),
                 make.Revision("нигде нет", "всё равно", "a typo")]
    applied: set[int] = set()
    text = make.revised_text("Ребёнок счастливый. Мама рядом.", revisions, applied)
    assert text == "Счастливый ребёнок смеётся. Мама рядом."
    assert [verdict for verdict, _ in make.outcomes(revisions, applied, [text])] == ["applied", "nowhere"]

    again: set[int] = set()
    assert make.revised_text(text, revisions, again) == text
    assert [verdict for verdict, _ in make.outcomes(revisions, again, [text])] == ["already", "nowhere"]


def test_a_script_is_corrected_in_its_words_and_never_in_how_a_line_is_said():
    script = {"intro": {"text": "Он взволнованный.", "direction": "Он взволнованный."},
              "beats": [{"lines": [{"text": "Он взволнованный.", "translation": "He is excited."}]}],
              "order": [0, 1]}
    applied: set[int] = set()
    corrected = make.revised_script(script, [make.Revision("Он взволнованный.", "Он очень ждёт.", "")], applied)
    assert corrected["intro"] == {"text": "Он очень ждёт.", "direction": "Он взволнованный."}
    assert corrected["beats"][0]["lines"][0]["text"] == "Он очень ждёт."
    assert corrected["order"] == [0, 1] and applied == {0}
    assert "Он взволнованный." not in list(make.strings_of(corrected))


def test_a_correction_sets_what_a_guide_line_quotes_once():
    remark = "Careful: парк is also a fleet, so a таксопарк is a taxi depot."
    script = {"words": [{"remark": {"kind": "false_friend", "text": "It sounds like park.", "quoted": ["park"]}}]}
    revisions = [make.Revision("It sounds like park.", remark, "a fleet", quoted=("парк", "таксопарк"))]
    applied: set[int] = set()
    corrected = make.revised_script(script, revisions, applied)
    assert corrected["words"][0]["remark"] == {"kind": "false_friend", "text": remark, "quoted": ["парк", "таксопарк"]}
    assert applied == {0}

    # A run before this one corrected the words but not what they quote: only the list changes.
    applied = set()
    before = {"words": [{"remark": {"kind": "false_friend", "text": remark, "quoted": ["парк"]}}]}
    assert make.revised_script(before, revisions, applied) == corrected
    assert applied == {0}

    again: set[int] = set()
    assert make.revised_script(corrected, revisions, again) == corrected
    assert [verdict for verdict, _ in make.outcomes(revisions, again, make.strings_of(corrected))] == ["already"]


def test_revisions_name_a_made_idea_and_a_form_only_in_a_story(tmp_path):
    _, selections = make.load_showcase()
    path = tmp_path / "revisions.yaml"
    path.write_text("ru:\n  A dog at the wedding:\n    - {from: свадьба в, to: свадьбу в, form: [свадьба, свадьбу], why: case}\n",
                    encoding="utf-8")
    loaded = make.load_revisions(selections, path)
    assert loaded["ru"][("stories", "A dog at the wedding")][0].form == ("свадьба", "свадьбу")

    path.write_text("ru:\n  How do you feel?:\n    - {from: a, to: b, form: [a, b]}\n", encoding="utf-8")
    with pytest.raises(make.ShowcaseError, match="only in a story"):
        make.load_revisions(selections, path)
    path.write_text("ru:\n  How do you feel?:\n    - {from: a, to: a b, quoted: [b]}\n", encoding="utf-8")
    assert make.load_revisions(selections, path)["ru"][("loops", "How do you feel?")][0].quoted == ("b",)
    path.write_text("ru:\n  How do you feel?:\n    - {from: a, to: b, quoted: [c]}\n", encoding="utf-8")
    with pytest.raises(make.ShowcaseError, match="does not say 'c'"):
        make.load_revisions(selections, path)
    path.write_text("ru:\n  A dog at the wedding:\n    - {from: a, to: b, quoted: [b]}\n", encoding="utf-8")
    with pytest.raises(make.ShowcaseError, match="only in a loop"):
        make.load_revisions(selections, path)
    path.write_text("ru:\n  No such idea:\n    - {from: a, to: b}\n", encoding="utf-8")
    with pytest.raises(make.ShowcaseError, match="no story or loop"):
        make.load_revisions(selections, path)


def test_a_form_on_its_own_adds_a_form_the_text_uses_and_changes_no_words(tmp_path):
    """The Arabic starter's writer lost three words' forms to their vowelling; the text uses them."""
    _, selections = make.load_showcase()
    path = tmp_path / "revisions.yaml"
    path.write_text("ru:\n  A dog at the wedding:\n    - {form: [свадьба, свадьбе], why: lost}\n", encoding="utf-8")
    [added] = make.load_revisions(selections, path)["ru"][("stories", "A dog at the wedding")]
    assert (added.before, added.after, added.form) == ("", "", ("свадьба", "свадьбе"))

    text = "Гости на свадьбе."
    applied: set[int] = set()
    assert make.revised_text(text, [added], applied) == text and not applied
    assert [verdict for verdict, _ in make.outcomes([added], applied, [text])] == ["already"]
    assert [verdict for verdict, _ in make.outcomes([added], applied, ["Гости."])] == ["nowhere"]

    path.write_text("ru:\n  How do you feel?:\n    - {form: [a, b]}\n", encoding="utf-8")
    with pytest.raises(make.ShowcaseError, match="only in a story"):
        make.load_revisions(selections, path)
    path.write_text("ru:\n  A dog at the wedding:\n    - {from: a, form: [a, b]}\n", encoding="utf-8")
    with pytest.raises(make.ShowcaseError, match="needs a `from` and a different `to`"):
        make.load_revisions(selections, path)


def test_a_revision_counts_in_what_was_collected():
    entry = {"vocabularyId": "v", "stories": {"S": {"id": "s"}}, "loops": {}}
    assert "revised" not in make.collectable(entry)
    assert make.collectable({**entry, "revised": 1}) != make.collectable(entry)


def test_a_loop_counts_as_voiced_only_after_a_change_of_music_finished_since_the_voices_wait():
    later = "2026-12-06T13:23:11.667Z"
    assert make.voiced({"state": "done", "input": {"family": "organic", "seed": "1"}, "createdAt": later})
    assert not make.voiced({"state": "done", "input": {}, "createdAt": later}), "a first render"
    assert not make.voiced({"state": "done", "input": {"family": "sunlit"}, "createdAt": later}), "a first render in a style"
    assert not make.voiced({"state": "done", "input": {"seed": "1"}, "createdAt": "2026-12-05T12:18:47.152Z"}), "before the wait"
    assert not make.voiced({"state": "failed", "input": {"seed": "1"}, "createdAt": later}), "a failed one"


class Rendering:
    """A client that answers jobs from a table, finishes an open one when it is next looked at, and
    remembers every change of music asked for."""

    def __init__(self, jobs: dict[str, dict[str, Any]]) -> None:
        self.jobs = jobs
        self.asked: list[tuple[str, dict[str, Any]]] = []

    def job(self, identifier: str) -> dict[str, Any]:
        job = self.jobs[identifier]
        answer = dict(job)
        if job["state"] in ("queued", "running"):
            job["state"] = "done"
        return answer

    def call(self, method: str, path: str, **options: Any) -> Any:
        assert method == "POST" and path.endswith("/music")
        loop_id = path.split("/")[-2]
        self.asked.append((loop_id, options["body"]))
        new = f"new-{loop_id}"
        self.jobs[new] = {"state": "queued", "input": {"seed": options["body"]["seed"]},
                          "createdAt": "2026-12-07T00:00:00Z"}
        return {"job": {"id": new}}


def test_render_again_leaves_voiced_loops_waits_on_open_ones_and_renders_the_rest_in_their_own_music(tmp_path, monkeypatch):
    monkeypatch.setattr(make, "POLL_SECONDS", 0)
    later = "2026-12-06T13:00:00Z"
    scratch = make.Scratch(tmp_path)
    scratch.open({"account": ACCOUNT})
    scratch.made = {"ru": {"vocabularyId": VOCABULARY, "stories": {}, "loops": {
        "Table": {"id": "loop1", "jobId": "first"},
        "Town": {"id": "loop2", "jobId": "revised"},
        "Feel": {"id": "loop3", "jobId": "open"},
        "Old": {"id": "loop4", "jobId": "early"}}}}
    client = Rendering({
        "first": {"state": "done", "input": {}, "createdAt": later},
        "revised": {"state": "done", "input": {"seed": "5"}, "createdAt": later},
        "open": {"state": "running", "input": {"seed": "6"}, "createdAt": later},
        "early": {"state": "failed", "input": {"seed": "7"}, "createdAt": "2026-12-05T12:20:37Z"}})
    run = make.Run.__new__(make.Run)
    run.scratch, run.client = scratch, client
    run.records = {"loops": {"loop1": {"styleId": "sunlit", "seed": 11}, "loop4": {"styleId": "organic", "seed": 44}}}
    run.pull = lambda: None
    selection = make.Selection(stories=(), loops=tuple(
        make.LoopAsk(idea, "classic", ()) for idea in ("Table", "Town", "Feel", "Old")))

    assert run.render_again("ru", selection) == (2, 2)
    assert client.asked == [("loop1", {"family": "sunlit", "seed": 11}), ("loop4", {"family": "organic", "seed": 44})]
    held = json.loads((tmp_path / "showcase-made.json").read_text())["ru"]
    assert held["loops"]["Table"]["jobId"] == "new-loop1" and held["rendered"] == 2
    assert held["loops"]["Feel"]["jobId"] == "open", "an open render is waited for, not asked for twice"

    assert run.render_again("ru", selection) == (0, 4), "a second run finds every loop voiced"


def test_a_render_again_counts_in_what_was_collected():
    entry = {"vocabularyId": "v", "stories": {}, "loops": {"L": {"id": "l"}}}
    assert make.collectable({**entry, "rendered": 1}) != make.collectable(entry)


def test_a_loop_whose_render_again_failed_is_not_whole_though_it_keeps_its_old_track(tmp_path):
    scratch = make.Scratch(tmp_path)
    scratch.open({"account": ACCOUNT})
    scratch.made = {"ru": {"vocabularyId": VOCABULARY, "stories": {}, "loops": {
        "Feel": {"id": "loop1", "jobId": "again"}, "Table": {"id": "loop2", "jobId": "first"}}}}
    jobs = {"again": {"state": "failed", "input": {"seed": "1"}, "message": "The voices refused."},
            "first": {"state": "failed", "input": {}}}
    run = make.Run.__new__(make.Run)
    run.scratch, run.pull = scratch, lambda: None
    run.client = type("Jobs", (), {"job": lambda self, identifier: jobs[identifier]})()
    track = {"audioRef": "t.mp3", "format": "classic", "fallbackFrom": None}
    run.records = {"loops": {"loop1": track, "loop2": track}}
    selection = make.Selection(stories=(), loops=(make.LoopAsk("Feel", "classic", ()), make.LoopAsk("Table", "classic", ())))

    verdicts = run.judge("ru", selection, narrated=True, retry=True)
    assert verdicts["loop: Feel"] == ("FAILED (failed): its render again kept the old track. "
                                      "The voices refused. --render-again asks for it again")
    assert verdicts["loop: Table"] is None, "a first render's track is judged by the track alone"


class Refusing:
    """A client that refuses the edit of one story part and accepts every other call."""

    def __init__(self, refused_part: str) -> None:
        self.refused_part = refused_part
        self.asked: list[tuple[str, str]] = []

    def call(self, method: str, path: str, **options: Any) -> Any:
        self.asked.append((method, path))
        if method == "PUT" and path.endswith(f"/parts/{self.refused_part}"):
            raise make.AcervoError("“Waldes” is not a form of “der Wald”.", "invalid_input", 422)
        return {"unmarked": []}


def test_a_refused_part_is_reported_and_the_other_parts_are_still_corrected_and_read(tmp_path: Path) -> None:
    scratch = make.Scratch(tmp_path)
    scratch.open({"account": ACCOUNT})
    scratch.made = {"de-DE": {"vocabularyId": VOCABULARY, "stories": {}, "loops": {}}}
    run = make.Run.__new__(make.Run)
    run.scratch, run.client = scratch, Refusing("p1")
    run.records = {"storyParts": {
        "p1": {"id": "p1", "storyId": "s", "position": 0, "revision": 1, "text": "Am Rand von einem Wald."},
        "p2": {"id": "p2", "storyId": "s", "position": 1, "revision": 1, "text": "Die Kinder gingen los."}},
        "storyWords": {}}
    revisions = [make.Revision("von einem Wald", "eines Waldes", "genitive"),
                 make.Revision("gingen los", "gingen in den Wald", "where to")]
    pending: dict[str, Any] = {}

    applied, now, refused = run.revise_story("de-DE", "Hansel", "s", revisions, pending, "stories:Hansel")
    assert applied == {1} and set(refused) == {0} and "not a form of" in refused[0]
    assert ("POST", f"{make.API_PATH}/stories/s/parts/p2/audio") in run.client.asked
    assert not any(path.endswith("/parts/p1/audio") for _, path in run.client.asked), "a refused part is not read again"
    assert pending == {}
    verdicts = [verdict for verdict, _ in make.outcomes(revisions, applied, now, refused)]
    assert verdicts[0].startswith("REFUSED (") and verdicts[1] == "applied"


# ── reading parts again ──

DIRECTED = {("vertex", "gemini-2.5-flash-tts")}


def narration(story: str, part: str, *pairs: str, kept: int = 0) -> list[str]:
    """One part's reading as the call log has it: its calls, any kept said-more, then its outcome."""
    lines = [f"2026-12-06 21:42:34,328 INFO pronounce-story {pair} ok in 3.1s characters=50 rid=r" for pair in pairs]
    lines += [f"2026-12-06 21:42:35,253 WARNING story-audio outcome result=said-more remedy=kept story={story} "
              f"part={part} passage=0 text=\"a b\" added=\"c d\" rid=r"] * kept
    lines.append(f"2026-12-06 21:42:39,284 INFO story-audio outcome story={story} part={part} order=expressive "
                 f"passages={len(pairs)} directed={len(pairs)} pair=vertex:gemini-2.5-flash-tts voice=Achernar rid=r")
    return lines


def test_the_call_log_names_a_part_read_partly_by_a_plain_voice_or_keeping_a_passage_that_said_more():
    lines = [*narration("s1", "p1", "vertex:gemini-2.5-flash-tts", "vertex:Wavenet", "vertex:gemini-2.5-flash-tts"),
             "2026-12-06 21:43:13,940 WARNING pronounce-story outcome lang=nl-NL result=undirected reason=rate_limited",
             *narration("s1", "p2", "vertex:gemini-2.5-flash-tts", kept=1),
             *narration("s1", "p3", "vertex:gemini-2.5-flash-tts", "vertex:gemini-2.5-flash-tts")]
    assert make.narration_faults(lines, DIRECTED) == {
        ("s1", "p1"): ["1 passage in a plain voice"],
        ("s1", "p2"): ["1 passage saying more than its text"]}


def test_a_part_read_again_cleanly_has_no_fault():
    lines = [*narration("s1", "p1", "vertex:Wavenet", "vertex:Wavenet", kept=1),
             *narration("s1", "p1", "vertex:gemini-2.5-flash-tts", "vertex:gemini-2.5-flash-tts")]
    assert make.narration_faults(lines, DIRECTED) == {}


def test_reread_names_a_made_story_and_its_parts_from_one():
    _, selections = make.load_showcase()
    assert make.rereads(["id-ID:A dog at the wedding:3,1", "id-ID:Why bees dance:2"], selections, 4) == {
        "id-ID": [("A dog at the wedding", [1, 3]), ("Why bees dance", [2])]}
    for wrong, said in (("id-ID:A dog at the wedding:5", "from 1 to 4"), ("id-ID:A dog at the wedding", "from 1 to 4"),
                        ("id-ID:At the table:1", "has no story"), ("xx:A dog at the wedding:1", "no starter")):
        with pytest.raises(make.ShowcaseError, match=said):
            make.rereads([wrong], selections, 4)


def test_a_part_read_again_counts_in_what_was_collected():
    entry = {"vocabularyId": "v", "stories": {"S": {"id": "s"}}, "loops": {}}
    assert make.collectable({**entry, "reread": 1}) != make.collectable(entry)


def test_reread_asks_for_each_named_part_in_the_story_and_counts_it(tmp_path: Path) -> None:
    scratch = make.Scratch(tmp_path)
    scratch.open({"account": ACCOUNT})
    scratch.made = {"id-ID": {"vocabularyId": VOCABULARY, "stories": {"Dog": {"id": "story1", "jobId": "j"}}, "loops": {}}}
    asked: list[tuple[str, str, Any]] = []
    run = make.Run.__new__(make.Run)
    run.scratch, run.pull = scratch, lambda: None
    run.client = type("Client", (), {"call": lambda self, method, path, **options: asked.append((method, path, options["body"]))})()
    run.records = {"storyParts": {f"p{n}": {"id": f"p{n}", "storyId": "story1", "position": n, "deleted": False}
                                  for n in range(4)}}

    run.reread("id-ID", [("Dog", [2, 4])])
    assert asked == [("POST", f"{make.API_PATH}/stories/story1/parts/p1/audio", {"deviceId": make.DEVICE}),
                     ("POST", f"{make.API_PATH}/stories/story1/parts/p3/audio", {"deviceId": make.DEVICE})]
    assert json.loads((tmp_path / "showcase-made.json").read_text())["id-ID"]["reread"] == 2
    with pytest.raises(make.ShowcaseError, match="not made"):
        run.reread("id-ID", [("Bees", [1])])


TAKE_LINES = [
    '2026-12-04 08:42:27,849 INFO pronounce-take outcome lang=en-US chars=5 text=angry emotion="Speak sharp." '
    'take=0 order=expressive seconds=2.54 result=recorded check_s=0.52 pair=vertex:gemini-2.5-flash-tts '
    'voice=Achernar bytes=21790 mime=audio/flac rid=first00000000aa',
    '2026-12-06 21:26:47,603 INFO pronounce-take outcome lang=en-US chars=5 text=angry emotion="Speak sharp." '
    'take=0 order=expressive seconds=0.01 result=cached pair=vertex:gemini-2.5-flash-tts bytes=21790 '
    'mime=audio/flac rid=again00000000bb',
    '2026-12-06 21:26:58,848 INFO pronounce-take outcome lang=en-US chars=5 text=angry emotion="Speak sharp." '
    'take=1 order=expressive seconds=0.00 result=cached pair=vertex:gemini-3.1-flash-tts-preview bytes=16991 '
    'mime=audio/flac rid=again00000000bb',
]


def test_a_retake_finds_where_the_take_a_render_used_was_recorded():
    recorded = make.take_recorded(TAKE_LINES, "again00000000bb", "angry", 0)
    assert recorded is not None
    assert (recorded["at"], recorded["bytes"], recorded["rid"]) == ("2026-12-04 08:42:27", "21790", "first00000000aa")
    # A take the render did not use, or a render that never said the line, is not found.
    assert make.take_recorded(TAKE_LINES, "again00000000bb", "angry", 1) is None
    assert make.take_recorded(TAKE_LINES, "other00000000cc", "angry", 0) is None


def test_an_apostrophe_in_a_take_line_does_not_hide_it():
    fields = make.take_fields('2026-12-22 19:47:37,422 INFO pronounce-take outcome lang=fr-FR text=l\'avion '
                              'emotion="Speak \\"slowly\\", it\'s late." take=0 result=recorded heard=L\'eau. bytes=8672')
    assert (fields["text"], fields["heard"], fields["emotion"]) == ("l'avion", "L'eau.", 'Speak "slowly", it\'s late.')


def test_a_take_kept_with_a_fault_is_found_as_well_as_a_right_one():
    lines = [TAKE_LINES[0].replace("result=recorded", 'result=kept-wrong message="None of 3 takes said only its text."'), *TAKE_LINES[1:]]
    recorded = make.take_recorded(lines, "again00000000bb", "angry", 0)
    assert recorded is not None and recorded["at"] == "2026-12-04 08:42:27"


def test_a_take_another_loop_had_recorded_again_is_known():
    recorded = make.take_recorded(TAKE_LINES, "again00000000bb", "angry", 0)
    assert not make.recorded_since(TAKE_LINES, recorded), "read from the cache since, not recorded"
    newer = TAKE_LINES[0].replace("2026-12-04 08:42:27", "2026-12-22 20:00:00").replace("bytes=21790", "bytes=18000").replace("gemini-2.5", "gemini-3.1")
    assert make.recorded_since([*TAKE_LINES, newer], recorded)
    assert not make.recorded_since([*TAKE_LINES, newer.replace("take=0", "take=1")], recorded)


def test_retakes_are_named_by_starter_loop_take_and_text():
    _, selections = make.load_showcase(make.SHOWCASE)
    assert make.retakes(["tr-TR:How do you feel?:0:angry"], selections) == {"tr-TR": [("How do you feel?", 0, "angry")]}
    with pytest.raises(make.ShowcaseError, match="ID:LOOP:TAKE:TEXT"):
        make.retakes(["tr-TR:How do you feel?:angry"], selections)
    with pytest.raises(make.ShowcaseError, match="has no loop"):
        make.retakes(["tr-TR:No such loop:0:angry"], selections)


def test_a_retake_drops_nothing_when_one_of_its_takes_cannot_be_found(tmp_path: Path) -> None:
    import os
    import time

    scratch = make.Scratch(tmp_path)
    scratch.open({"account": ACCOUNT})
    scratch.made = {"tr-TR": {"vocabularyId": VOCABULARY, "stories": {},
                              "loops": {"Feel": {"id": "loop1", "jobId": "first00000000aa"}}}}
    held = scratch.server / "takes" / "aa" / "bb" / "take.flac"
    held.parent.mkdir(parents=True)
    held.write_bytes(b"0" * 21790)
    when = time.mktime(time.strptime("2026-12-04 08:42:27", "%Y-%m-%d %H:%M:%S"))
    os.utime(held, (when, when))
    lost = TAKE_LINES[0].replace("take=0", "take=1").replace("bytes=21790", "bytes=5")
    scratch.server.joinpath("model-calls.log").write_text("\n".join([TAKE_LINES[0], lost]) + "\n", encoding="utf-8")
    run = make.Run.__new__(make.Run)
    run.scratch = scratch

    with pytest.raises(make.ShowcaseError, match="matches 0 cached files"):
        run.retake("tr-TR", [("Feel", 0, "angry"), ("Feel", 1, "angry")])
    assert held.exists()
