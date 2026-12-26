"""When something the owner asked for does not happen, the server says why — in a file, by id.

Against the real application with its three logs pointed at a temporary directory, because the id
is stamped where a file is opened and a test that read the emitted records would never see it.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from graph_records import lexeme, sense, vocabulary

from acervo import activity
from acervo.models import journal as call_journal
from acervo.repository import accounts
from acervo.tokens import ALGORITHM, mint_render, signing_key
from acervo.work import journal as job_journal
from provider_rows import GOOGLE

API = "/api/acervo/v1"


@pytest.fixture
def logs(tmp_path, monkeypatch):
    """Named before `server` by every test here, so the application opens these files."""
    paths = {"call": tmp_path / "logs" / "model-calls.log", "job": tmp_path / "logs" / "jobs.log",
             "act": tmp_path / "logs" / "activity.log"}
    monkeypatch.setenv("ACERVO_CALL_LOG_PATH", str(paths["call"]))
    monkeypatch.setenv("ACERVO_JOB_LOG_PATH", str(paths["job"]))
    monkeypatch.setenv("ACERVO_ACTIVITY_LOG_PATH", str(paths["act"]))
    yield paths
    for name in (call_journal.LOGGER, job_journal.LOGGER, activity.LOGGER):
        logger = logging.getLogger(name)
        for handler in list(logger.handlers):
            if getattr(handler, "acervo_log_file", False):
                handler.close()
                logger.removeHandler(handler)
        logger.propagate = True


def lines(path) -> list[str]:
    for name in (call_journal.LOGGER, job_journal.LOGGER, activity.LOGGER):
        for handler in logging.getLogger(name).handlers:
            handler.flush()
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def refusals(logs) -> list[str]:
    return [line for line in lines(logs["act"]) if " refused " in line]


# ── every request has an id, and says which ─────────────────────────────────


def test_a_response_says_which_request_it_was(logs, server):
    answer = server.get("/health")
    assert len(answer.headers["X-Request-ID"]) == 15
    assert answer.headers["X-Request-ID"] != server.get("/health").headers["X-Request-ID"]


def test_a_callers_own_id_is_kept_and_a_strangers_is_replaced(logs, server):
    kept = server.client.get(f"{API}/health", headers={"X-Request-ID": "abcdefghij12345"})
    assert kept.headers["X-Request-ID"] == "abcdefghij12345"
    replaced = server.client.get(f"{API}/health", headers={"X-Request-ID": "x y\tINFO forged"})
    assert replaced.headers["X-Request-ID"] != "x y\tINFO forged"
    assert len(replaced.headers["X-Request-ID"]) == 15


def test_a_browser_may_read_the_id(logs, server):
    answer = server.client.get(f"{API}/health", headers={"Origin": "acervo://app"})
    assert "x-request-id" in answer.headers["access-control-expose-headers"].lower()


# ── a refusal is written down with its sentence ─────────────────────────────


def test_a_stale_write_says_which_record_and_which_revisions_disagreed(logs, server):
    word = lexeme()
    server.push({"vocabularies": [vocabulary()]})
    server.push({"lexemes": [word], "senses": [sense(word["id"])]})
    held = server.pull().json()["data"]["changes"]["lexemes"][0]["revision"]
    answer = server.push({"lexemes": [{**word, "revision": 0, "shortGloss": "stale"}]})
    assert answer.status_code == 409

    (line,) = refusals(logs)
    assert " WARNING refused status=409 code=stale_record method=POST " in line
    assert f"path={API}/graph" in line
    assert f"collection=lexemes id={word['id']} claimed=0 stored={held} device=device000000001" in line
    assert 'message="This entry was changed somewhere else.' in line
    # The same id the response carried, so the owner's failure and this line are one thing.
    assert line.endswith(f"rid={answer.headers['X-Request-ID']}")
    # And nothing the log was told reaches the wire.
    assert answer.json() == {"error": {"code": "stale_record", "message": answer.json()["error"]["message"]}}


def test_a_request_that_succeeds_leaves_no_line(logs, server):
    server.push({"vocabularies": [vocabulary()]})
    assert refusals(logs) == []


def test_a_malformed_body_and_a_missing_route_are_refusals_too(logs, server):
    server.client.post(f"{API}/session", content=b"not json", headers={"Content-Type": "application/json"})
    server.get("/no-such-route")
    codes = [line.split("code=")[1].split()[0] for line in refusals(logs)]
    assert "not_found" in codes and len(codes) == 2


def test_a_crash_is_logged_in_its_own_words_and_answered_in_none_of_them(logs, server, monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("the disk said no")

    monkeypatch.setattr("acervo.repository.graph.pull", broken)
    answer = server.pull()
    assert answer.status_code == 500
    assert "disk" not in answer.text
    (line,) = refusals(logs)
    assert " ERROR refused status=500 code=server_error " in line
    assert 'message="RuntimeError: the disk said no"' in line
    assert "rid=" in line


# ── a 401 says which 401 ────────────────────────────────────────────────────


def forged(server, **claims) -> str:
    user = accounts.by_id(server.owner)
    now = datetime.now(timezone.utc)
    body = {"sub": user["id"], "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()), **claims}
    key = claims.pop("_key", None) or signing_key(server.client.app.state.jwt_secret, user["token_key"])
    body.pop("_key", None)
    return jwt.encode(body, key, algorithm=ALGORITHM)


def reasons(logs) -> list[str]:
    return [line.split("reason=")[1].split()[0] for line in refusals(logs)]


def test_each_way_a_token_fails_is_named_and_the_caller_is_told_nothing(logs, server):
    past = int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp())
    tokens = [
        "",
        "nonsense",
        forged(server, exp=past),
        forged(server, _key=b"another key entirely, long enough to sign with"),
        forged(server, sub="nobodynobody001"),
        forged(server, aud=["acervo:pronunciations/take"]),
    ]
    bodies = []
    for token in tokens:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        answer = server.client.get(f"{API}/pronunciations/settings", headers=headers)
        assert answer.status_code == 401
        bodies.append(answer.json())

    assert reasons(logs) == ["missing", "malformed", "expired", "bad_signature", "no_account",
                             "wrong_audience"]
    assert all(body == {"error": {"code": "unauthenticated", "message": "Sign in to continue."}}
               for body in bodies)
    # A token is never in a line, whatever was wrong with it.
    assert not any(token in line for token in tokens if token for line in refusals(logs))


# ── a call home is filed under the work that asked ──────────────────────────


def test_a_take_asked_for_with_a_renders_token_is_filed_under_that_render(logs, server, monkeypatch, tmp_path):
    server.add_provider(GOOGLE)
    from test_takes import wav

    monkeypatch.setattr("acervo.models.google_tts.speech",
                        lambda row, model, words, **_: (wav(words), "audio/wav"))
    server.push({"vocabularies": [vocabulary()]})

    token = mint_render(server.client.app.state.jwt_secret, accounts.by_id(server.owner),
                        render="loopmorning0001", rid="jobjobjobjob001")
    answer = server.client.post(
        f"{API}/pronunciations/take", headers={"Authorization": f"Bearer {token}"},
        json={"text": "asco", "language": "es", "direction": None, "take": 0})
    assert answer.status_code == 200, answer.text

    written = lines(logs["call"])
    assert written, "the take made no model call line at all"
    assert all(line.endswith("rid=jobjobjobjob001") for line in written), written


@pytest.mark.parametrize(("hearing", "result"), [
    (["Asco. Repulsed.", "Asco, recoiling.", "Asco. Repulsed."], "kept_leaked=repulsed"),
    (["¡F you!", "", "¡Uf!"], 'message="None of 3 takes said only its text; the closest was kept."'),
    (RuntimeError("Invalid data found when processing input"), 'check="RuntimeError: Invalid data'),
], ids=["a take that spoke its direction every time", "a take that never said its text", "a check that could not run"])
def test_a_take_kept_with_a_fault_is_what_admin_log_failed_shows(logs, server, monkeypatch, ear, hearing, result):
    """Both are kept — the check never fails a loop — so the line is the only place they surface."""
    server.add_provider(GOOGLE)
    from test_takes import wav

    monkeypatch.setattr("acervo.models.google_tts.speech",
                        lambda row, model, words, **_: (wav(words), "audio/wav"))
    server.push({"vocabularies": [vocabulary()]})
    if isinstance(hearing, Exception):
        ear.failure = hearing
    else:
        ear.saying = list(hearing)
    answer = server.post("/pronunciations/take",
                         {"text": "asco", "language": "es", "direction": "repulsed, recoiling slightly", "take": 0})
    assert answer.status_code == 200, answer.text

    lines(logs["call"])
    failed = activity.select(activity.entries(logs), failed=True)
    assert any("pronounce-take outcome" in text and result in text for _, _, _, text in failed), failed


def test_a_take_refused_for_the_voices_allowance_says_so_and_is_not_a_failure(logs, server, monkeypatch):
    """The generator waits and asks again, so the refusal is a line for `admin log calls`; it is
    only a failure once the generator gives up, and then it is the render's, with this sentence."""
    from acervo.models.errors import ProviderUnavailable

    server.add_provider(GOOGLE)

    def refuse(row, model, words, **_):
        raise ProviderUnavailable("rate_limited", "quota", provider_id=row.id, model=model)

    monkeypatch.setattr("acervo.models.google_tts.speech", refuse)
    server.push({"vocabularies": [vocabulary()]})
    answer = server.post("/pronunciations/take",
                         {"text": "asco", "language": "es", "direction": "repulsed", "take": 0})
    assert answer.status_code == 503, answer.text

    outcome = [line for line in lines(logs["call"]) if "pronounce-take outcome" in line]
    assert any("result=refused" in line and "code=llm_rate_limited" in line for line in outcome), outcome
    assert not any("result=undirected" in line for line in outcome), outcome
    failed = activity.select(activity.entries(logs), failed=True)
    assert not any("pronounce-take outcome" in text and "result=refused" in text
                   for _, _, _, text in failed), failed


def test_an_id_in_a_token_that_does_not_verify_is_not_taken_up(logs, server):
    token = forged(server, aud=["acervo:pronunciations/take"], rid="jobjobjobjob001",
                   _key=b"another key entirely, long enough to sign with")
    answer = server.client.post(f"{API}/pronunciations/take",
                                headers={"Authorization": f"Bearer {token}"}, json={})
    assert answer.status_code == 401
    (line,) = refusals(logs)
    assert "rid=jobjobjobjob001" not in line


# ── what the server did to the owner's files, and when it came up ───────────


def test_removing_a_media_file_leaves_a_line_and_a_file_already_gone_leaves_none(logs, server):
    from acervo.services import media

    (server.media / "images").mkdir()
    (server.media / "images" / "one.webp").write_bytes(b"picture")
    assert media.remove(server.media, "images/one.webp", "replaced") is True
    assert media.remove(server.media, "images/one.webp", "replaced") is False
    assert media.remove(server.media, None, "deleted") is False
    assert not (server.media / "images" / "one.webp").exists()
    removed = [line for line in lines(logs["act"]) if " media removed " in line]
    assert len(removed) == 1 and removed[0].endswith("media removed ref=images/one.webp reason=replaced")


def test_the_server_says_which_version_came_up(logs, server):
    with server.client:
        pass
    started, stopped = [line for line in lines(logs["act"]) if " server " in line]
    assert "server start version=1.4.2 build=218" in started
    assert "server stop version=1.4.2 build=218" in stopped


# ── chat: an edit that could not be made is on the record, whole ─────────────


def _chat(server, turn_id: str, **overrides):
    from conftest import DEVICE

    from acervo.domain import SCHEMA_VERSION
    body = {"schemaVersion": SCHEMA_VERSION, "deviceId": DEVICE,
            "subject": {"kind": "article", "lexemeId": "", "document": "headword: picar\nlanguage: es\n",
                        "focus": None},
            "turns": [{"role": "you", "text": "use mince instead of dice"}], **overrides}
    return server.client.post(f"{API}{overrides.pop('path', '/chat')}",
                              headers={**server.auth, "X-Request-ID": turn_id}, json=body)


def test_a_chat_proposal_the_server_could_not_read_is_logged_whole_under_its_turn(logs, server):
    server.push({"vocabularies": [vocabulary()]})
    server.model.chat = {"intent": "edit", "reply": "Here is a change.", "proposal": {
        "summary": "Swaps a gloss.", "ops": [{"op": "set", "target": "sense:sensepicarchop0",
                                              "value": [{"lang": "en", "terms": ["to mince"]}]}]}}
    assert _chat(server, "turnabcdefgh123").json()["data"]["proposalProblem"]
    filed = [line for line in lines(logs["call"]) if "rid=turnabcdefgh123" in line]
    outcome = next(line for line in filed if " chat outcome " in line)
    assert "result=dropped" in outcome and "intent=edit" in outcome
    assert 'problem="Operation 1 is a `set` with no `field`' in outcome
    # The answer itself, past the point a 400-character excerpt would have cut it.
    assert any(" chat answer " in line and "to mince" in line for line in filed)


def test_a_proposal_the_device_refused_is_logged_under_the_same_turn(logs, server):
    from conftest import DEVICE

    from acervo.domain import SCHEMA_VERSION
    server.push({"vocabularies": [vocabulary()]})
    server.model.chat = {"intent": "edit", "reply": "Here is a change.", "proposal": {
        "summary": "Removes it.", "ops": [{"op": "remove", "target": "example:nosuchexample01"}]}}
    sentence = "The model referred to a part of the entry that is not there, so nothing was changed."
    _chat(server, "turnzyxwvuts987", repair={"problem": sentence, "attempt": 1,
                                             "previous": {"summary": "Removes it.", "ops": []}})
    reported = server.client.post(f"{API}/chat/outcome",
                                  headers={**server.auth, "X-Request-ID": "turnzyxwvuts987"},
                                  json={"schemaVersion": SCHEMA_VERSION, "deviceId": DEVICE,
                                        "problem": sentence, "proposal": {"summary": "Removes it.",
                                                                          "ops": [{"op": "remove"}]}})
    assert reported.status_code == 200
    sent_back = [line for line in lines(logs["call"])
                 if "rid=turnzyxwvuts987" in line and " chat outcome " in line]
    assert len(sent_back) == 1 and "repair=1" in sent_back[0] and "that is not there" in sent_back[0]
    assert any(" chat sent back " in line and "Removes it." in line and "rid=turnzyxwvuts987" in line
               for line in lines(logs["call"]))
    refused = [line for line in lines(logs["act"]) if " chat proposal refused " in line]
    assert len(refused) == 1
    assert "rid=turnzyxwvuts987" in refused[0] and "that is not there" in refused[0] and "ops=1" in refused[0]


def test_a_language_list_that_cannot_be_read_is_logged_in_its_own_words(logs, server, monkeypatch):
    """`GET /languages` reads CLDR on its first call; a broken install says so in the log."""
    def broken():
        raise LookupError("no CLDR data for territory_languages")

    monkeypatch.setattr("acervo.models.locales.catalogue", broken)
    assert server.get("/languages").status_code == 500
    (line,) = refusals(logs)
    assert "path=/api/acervo/v1/languages" in line
    assert 'message="LookupError: no CLDR data for territory_languages"' in line


def test_a_story_passage_that_said_more_than_itself_is_what_admin_log_failed_shows(logs, server, monkeypatch, ear):
    """Recorded again and put right, so the story shows nothing: the line is where it surfaces."""
    from test_story_audio import narrate_reply, wav
    from test_story_jobs import Models, a_story, brief_reply, story_reply, translation_reply

    from acervo.repository import graph, image_settings, pronunciation_settings
    from acervo.work.runner import Runner
    from provider_rows import VERTEX_IMAGE

    server.add_provider(GOOGLE)
    server.add_provider(VERTEX_IMAGE)
    models = Models()
    monkeypatch.setattr("acervo.models.call.completion", lambda **kw: models.completion(**kw))
    monkeypatch.setattr("acervo.models.call.image_generation", lambda **kw: models.image_generation(**kw))
    monkeypatch.setattr("acervo.models.google_tts.speech", lambda row, model, words, **_: (wav(words), "audio/wav"))
    image_settings.save(server.owner, story_continuity="off")
    pronunciation_settings.save(server.owner, pregenerate={"stories": False})
    story = a_story(server, 2)
    models.texts = [story_reply(4), translation_reply(4), brief_reply(4)]
    Runner(server.settings).run_until_idle()
    part = graph.story_parts(server.owner, story["id"])[0]
    models.texts = [narrate_reply(part["text"])]
    ear.saying = ["Marcos vio algo asombroso, y luego se fue a su casa sin decir nada.", "Marcos vio algo asombroso."]

    answer = server.post(f"/stories/{story['id']}/parts/{part['id']}/audio", {"deviceId": "device000000001"})
    assert answer.status_code == 200, answer.text

    lines(logs["call"])
    failed = activity.select(activity.entries(logs), failed=True)
    assert any("story-audio outcome result=said-more remedy=retook" in text
               and "said more than its passage; recorded once more" in text for _, _, _, text in failed), failed


def test_a_queued_capture_between_two_vocabularies_is_what_admin_log_failed_shows(logs, server):
    """Nobody is there to ask which vocabulary, so the job fails, and its line names both."""
    from test_capture import ARTICLE, RESOLUTION

    from acervo.domain import SCHEMA_VERSION
    from acervo.work.runner import Runner

    server.push({"vocabularies": [vocabulary(), vocabulary(id="vocabstarter001", displayName="Everyday", order=1)]})
    server.model.resolution, server.model.article = dict(RESOLUTION), dict(ARTICLE)
    answer = server.post("/captures", {"schemaVersion": SCHEMA_VERSION, "deviceId": "device000000001",
                                       "mode": "single", "text": "El garfio."})
    assert answer.status_code == 202, answer.json()
    Runner(server.settings).run_until_idle()

    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any("vocabulary_ambiguous" in text and "(Spanish, Everyday)" in text for text in failed), failed


def test_a_refused_play_is_what_admin_log_shows_with_its_sentence(logs, server):
    """A play sent from a device's queue fails where nobody is watching: the line is the only witness."""
    from graph_records import play

    answer = server.push({"plays": [play()]})
    assert answer.status_code == 400
    (line,) = refusals(logs)
    assert "code=invalid_record" in line and "A play is of one loop or one story." in line


def test_a_refused_story_import_is_what_admin_log_shows_with_its_sentence(logs, server):
    """An import runs on a laptop's installer as often as in a browser: the line says which part
    failed, and that the import was rolled back."""
    server.push({"vocabularies": [vocabulary()]})
    word = lexeme(headword="hola", lemma="hola", status="active")
    server.push({"lexemes": [word], "senses": [sense(word["id"])]})
    body = {"vocabularyId": word["vocabularyId"], "title": "Hola",
            "words": [{"lexemeId": word["id"], "sourceText": "hola"}],
            "parts": [{"text": "Hola.", "passages": [{"text": "Hola.", "audio": "stories/hola/1.ogg"}]}]}
    answer = server.import_bundle({"stories": [body]}, {"stories/hola/1.ogg": b"nope"})
    assert answer.status_code == 400
    (line,) = refusals(logs)
    assert "code=unreadable_audio" in line and "Passage 1 of part 1 could not be read as audio." in line
    (rolled,) = [one for one in lines(logs["act"]) if "import rolled back" in one]
    assert "Passage 1 of part 1" in rolled


def test_a_refused_loop_import_is_what_admin_log_shows_with_its_sentence(logs, server):
    """A starter's loop arrives on a laptop's installer: the line says what was wrong with it."""
    server.push({"vocabularies": [vocabulary()]})
    word = lexeme(headword="hola", lemma="hola", status="active")
    server.push({"lexemes": [word], "senses": [sense(word["id"])]})
    body = {"vocabularyId": word["vocabularyId"], "format": "classic", "seed": 7,
            "items": [{"lexemeId": word["id"], "sourceText": "hola", "targetText": "hi",
                       "startSeconds": 0, "endSeconds": 2}],
            "cues": [], "track": "loops/hola.mp3"}
    answer = server.import_bundle({"loops": [body]}, {"loops/hola.mp3": b"OggS-not-an-mp3"})
    assert answer.status_code == 400
    (line,) = refusals(logs)
    assert "code=unreadable_audio" in line and "That loop's track is not an MP3." in line


def test_an_import_and_an_abandoned_upload_are_lines_in_admin_log(logs, server):
    """How long an import took, and an upload a stopped server removed: both read back."""
    from bundle_plans import word

    from acervo.services import bundle_import

    server.push({"vocabularies": [vocabulary()]})
    assert server.import_bundle({"words": [word("hola")]}).status_code == 200
    (imported,) = [one for one in lines(logs["act"]) if "bundle imported" in one]
    assert "words=1" in imported and "seconds=" in imported

    server.client.put(f"{API}/imports", headers=server.auth, content=b"left behind")
    assert any("bundle received" in one and "bytes=11" in one for one in lines(logs["act"]))
    bundle_import.sweep(server.settings)
    (abandoned,) = [one for one in lines(logs["act"]) if "import abandoned" in one]
    assert "bytes=11" in abandoned


def test_a_compose_answer_passed_over_by_its_check_is_what_admin_log_and_calls_show(logs, server, capsys):
    """A demotion inside the chain leaves the pair's line with its sentence, and a corrected field
    is counted per model in `admin calls`."""
    from test_capture import (CLOUDFLARE_MODEL, GEMINI_SECOND, IN_ENGLISH, IN_RUSSIAN, RESOLUTION,
                              WIRE_CLOUDFLARE, WIRE_SECOND)
    from provider_rows import CLOUDFLARE

    from acervo.admin import call_timings
    from acervo.settings import settings as read_settings

    server.add_provider(CLOUDFLARE)
    server.push({"vocabularies": [vocabulary(glossLangs=["ru", "en"], notesLang="ru")]})
    server.client.put(f"{API}/models/selection", headers=server.auth, json={"chains": {"text": [
        {"provider": "cloudflare", "model": CLOUDFLARE_MODEL},
        {"provider": "gemini-api", "model": GEMINI_SECOND},
    ]}})
    server.model.resolution = dict(RESOLUTION)
    server.model.articles = {WIRE_CLOUDFLARE: IN_ENGLISH,
                             WIRE_SECOND: {**IN_RUSSIAN, "primaryGloss": "крюк; багор"}}
    assert server.capture().status_code == 200

    lines(logs["call"])
    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any(f"compose cloudflare:{CLOUDFLARE_MODEL} unusable" in text
               and "the glosses are in Latin script, and the vocabulary glosses into Russian first" in text
               for text in failed), failed

    assert call_timings(read_settings()) == 0
    shown = capsys.readouterr().out
    assert f"gemini-api:{GEMINI_SECOND}" in shown and "fixed primaryGloss ×1" in shown, shown


def test_a_dictionary_demotion_is_what_admin_log_shows_and_admin_calls_counts_what_was_kept(
        logs, server, capsys, monkeypatch):
    """Every pair disagrees with the dictionary: each pass keeps its sentence in `admin log --failed`,
    and the kept answer is counted per model in `admin calls`."""
    from test_capture import ARTICLE, CLOUDFLARE_MODEL, GEMINI_SECOND, RESOLUTION
    from provider_rows import CLOUDFLARE

    from acervo.admin import call_timings
    from acervo.services.capture import compose
    from acervo.services.dictionaries.lookup import Found
    from acervo.settings import settings as read_settings

    monkeypatch.setattr(compose, "articles_for", lambda _directory, _language, _keys: [
        Found("kaikki-es-en", "garfio", [{"genders": ["masculine"]}])])
    server.add_provider(CLOUDFLARE)
    server.push({"vocabularies": [vocabulary()]})
    server.client.put(f"{API}/models/selection", headers=server.auth, json={"chains": {"text": [
        {"provider": "cloudflare", "model": CLOUDFLARE_MODEL},
        {"provider": "gemini-api", "model": GEMINI_SECOND},
    ]}})
    server.model.resolution = dict(RESOLUTION)
    server.model.article = {**ARTICLE, "gender": "feminine"}
    assert server.capture().status_code == 200

    lines(logs["call"])
    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any(f"compose gemini-api:{GEMINI_SECOND} unusable" in text
               and "kaikki-es-en has el garfio as masculine; the model wrote feminine" in text
               for text in failed), failed

    assert call_timings(read_settings()) == 0
    shown = capsys.readouterr().out
    assert any(f"cloudflare:{CLOUDFLARE_MODEL}" in line and "kept dictionary ×1" in line
               for line in shown.splitlines()), shown


def test_definitions_in_the_wrong_language_are_what_admin_log_shows_and_admin_calls_counts(
        logs, server, capsys):
    """A vocabulary defining a Spanish word in English: one pair defines it in Cyrillic and is passed
    over, the other in Spanish and is doubted but kept. Both sentences reach `admin log --failed`."""
    from test_capture import ARTICLE, CLOUDFLARE_MODEL, GEMINI_SECOND, RESOLUTION, WIRE_CLOUDFLARE, WIRE_SECOND
    from provider_rows import CLOUDFLARE

    from acervo.admin import call_timings
    from acervo.settings import settings as read_settings

    def defined(text):
        return {**ARTICLE, "senses": [{**ARTICLE["senses"][0], "definition": text}]}

    server.add_provider(CLOUDFLARE)
    server.push({"vocabularies": [vocabulary(definitionLang="en")]})
    server.client.put(f"{API}/models/selection", headers=server.auth, json={"chains": {"text": [
        {"provider": "cloudflare", "model": CLOUDFLARE_MODEL},
        {"provider": "gemini-api", "model": GEMINI_SECOND},
    ]}})
    server.model.resolution = dict(RESOLUTION)
    server.model.articles = {WIRE_CLOUDFLARE: defined("Изогнутый металлический крюк для захвата вещей."),
                             WIRE_SECOND: defined("Gancho de metal curvo que se usa para agarrar cosas.")}
    assert server.capture().status_code == 200

    lines(logs["call"])
    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any(f"compose cloudflare:{CLOUDFLARE_MODEL} unusable" in text
               and "the definitions are in Cyrillic script, and the vocabulary defines its senses in English" in text
               for text in failed), failed
    assert any(f"compose gemini-api:{GEMINI_SECOND} unusable" in text
               and "a definition of el garfio reads as Spanish, and the vocabulary defines its senses in English"
               in text for text in failed), failed

    assert call_timings(read_settings()) == 0
    shown = capsys.readouterr().out
    assert any(f"gemini-api:{GEMINI_SECOND}" in line and "kept language ×1" in line
               for line in shown.splitlines()), shown


def test_a_mandarin_word_saved_without_ipa_is_what_admin_log_failed_shows(logs, server):
    """A reading that is not Pinyin leaves the derived IPA empty: the line says which word and why."""
    from test_capture import ARTICLE, RESOLUTION, chinese

    server.push({"vocabularies": [vocabulary()]})
    server.model.resolution = dict(RESOLUTION)
    server.model.article = dict(ARTICLE)
    assert chinese(server, "dou fu", "/tou˥˩ fu/")["ipa"] is None

    lines(logs["call"])
    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any("compose outcome" in text and "ipa=unparsed" in text and 'reading="dou fu"' in text
               and "the reading is not Pinyin syllables, so the word has no IPA" in text
               for text in failed), failed


def test_a_capture_with_two_vocabularies_to_choose_from_is_what_admin_log_shows(logs, server):
    """The device asks which vocabulary; if it never does, the line is what says why nothing was
    added, naming the vocabularies it was between."""
    from test_capture import ARTICLE, RESOLUTION

    server.push({"vocabularies": [vocabulary(), vocabulary(id="vocabstarter001", displayName="Everyday", order=1)]})
    server.model.resolution, server.model.article = dict(RESOLUTION), dict(ARTICLE)
    assert server.capture(text="El garfio.").status_code == 409
    (line,) = refusals(logs)
    assert "code=vocabulary_ambiguous" in line and "vocabstarter001" in line
    assert "you keep 2 vocabularies in it (Spanish, Everyday). Choose which one it goes in." in line


def test_a_render_that_gave_up_waiting_for_a_take_is_what_admin_log_failed_shows(logs, server, monkeypatch):
    """The other half of the line above: once the generator stops asking, the render fails, and the
    sentence it fails with names the voices that refused."""
    from test_loop_jobs import LEXIBEAT_URL, Clock, GeneratorStub, a_loop, drive, recorded

    from acervo.work.runner import Runner

    stub = GeneratorStub()
    monkeypatch.setattr(server.settings, "lexibeat_url", LEXIBEAT_URL)

    class Client:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def request(self, method, url, **kwargs):
            return stub.request(method, url, **kwargs)

        def get(self, url, **kwargs):
            return stub.get(url, **kwargs)

    monkeypatch.setattr("acervo.loops.client.httpx.Client", Client)
    sentence = ("Acervo refused a take (503): The speech model is temporarily rate limited, so nothing "
                "was created. Google Cloud is out of allowance for now.")
    stub.completed = {**recorded("completed"), "status": "failed", "successful": False,
                      "error": sentence, "result": None}
    clock = Clock()
    a_loop(server, 1)
    drive(Runner(server.settings, clock=clock), clock)

    lines(logs["job"])
    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any("loops_failed" in text and "Acervo refused a take (503)" in text for text in failed), failed


def test_a_snapshot_that_could_not_be_taken_is_what_admin_log_failed_shows(logs, server):
    """The daily copy runs where nobody is watching: its sentence is the only sign it stopped."""
    from acervo.services import snapshots

    server.settings.snapshots_path.parent.mkdir(parents=True, exist_ok=True)
    server.settings.snapshots_path.write_text("a file where the directory should be")
    with pytest.raises(snapshots.SnapshotFailed):
        snapshots.take(server.settings, snapshots.DAILY)

    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any(text.startswith("snapshot failed") and "reason=daily" in text
               and "could not be copied" in text for text in failed), failed


def test_a_refused_account_deletion_is_what_admin_log_failed_shows(logs, server, other):
    from acervo.services import accounts as account_service
    from acervo.repository import jobs

    jobs.enqueue(other.owner, "story", trigger="save", subject_kind="story", subject_id="a" * 15)
    with pytest.raises(account_service.Refused):
        account_service.delete_account(server.settings, "second@account.example.com")

    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any(text.startswith("account delete refused") and "open job" in text for text in failed), failed


def test_a_refused_restore_is_what_admin_log_failed_shows(logs, server):
    from acervo.services import snapshots

    with pytest.raises(snapshots.RestoreRefused):
        snapshots.restore(server.settings, "acervo-20261222T090000Z-manual.db",
                          server_address=("127.0.0.1", 9))

    failed = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert any(text.startswith("snapshot restore failed") and "There is no snapshot called" in text
               for text in failed), failed


@pytest.mark.parametrize("status, answer, code, sentence", [
    (409, {"json": {"error": {"code": "corpus_busy", "message": "The corpus is being updated."}}},
     "corpus_busy", "The corpus is being updated."),
    (502, {"text": "Bad gateway"}, "corpus_error", "Bad gateway"),
])
def test_what_the_corpus_itself_refused_is_what_admin_log_failed_shows(
        logs, server, monkeypatch, status, answer, code, sentence):
    """Its answer is forwarded as it stands, past the handlers that log every other refusal."""
    import httpx

    from acervo.services import speech

    monkeypatch.setattr(server.settings, "speech_url", "http://speech-retrieval:8000/api/v1")
    monkeypatch.setattr(server.settings, "speech_operator_token", "operator-token")
    monkeypatch.setattr(speech.httpx, "request", lambda *_, **__: httpx.Response(status, **answer))
    assert server.delete("/speech/channels/es/luzu-tv").status_code == status

    (line,) = [text for _, _, _, text in activity.select(activity.entries(logs), failed=True)]
    assert f"status={status} code={code} method=DELETE path=/speech/channels/es/luzu-tv" in line
    assert sentence in line


def test_a_stored_clip_that_left_the_corpus_is_not_a_failure(logs, server, monkeypatch):
    """The player falls back to the stored passage, so nobody was refused anything."""
    import httpx

    from acervo.services import speech

    gone = {"error": {"code": "segment_not_found", "message": "Segment was not found"}}
    monkeypatch.setattr(server.settings, "speech_url", "http://speech-retrieval:8000/api/v1")
    monkeypatch.setattr(speech.httpx, "request", lambda *_, **__: httpx.Response(404, json=gone))
    assert server.get("/speech/clips/seg_gone").status_code == 404
    assert refusals(logs) == []
