"""Correcting a story part by hand: a new revision of its words, then the part read again.

Built on `test_story_audio.py`'s stubs: the real service and chains, with only the providers faked.
"""

from __future__ import annotations

from test_story_audio import (  # noqa: F401  (fixtures are found by name)
    DEVICE, a_voice, models, parts_of, read, runner, switch, written,
)

from acervo.pronunciation.speak import as_said
from acervo.repository import graph


def edit(server, story, part, expect: int = 200, **body):
    answer = server.put(f"/stories/{story['id']}/parts/{part['id']}",
                        {"deviceId": DEVICE, "revision": part["revision"], **body})
    assert answer.status_code == expect, answer.text
    return answer.json()["data"] if expect == 200 else answer.json()["error"]


def words_of(server, story) -> list[dict]:
    return graph.story_words(server.owner, story["id"])


def marked(server, story) -> dict:
    """The story's `asombroso`, with the form the stubbed writer used recorded against it."""
    word = next(row for row in words_of(server, story) if row["sourceText"] == "asombroso")
    part = parts_of(server, story)[0]
    edit(server, story, part, text=part["text"], forms={word["id"]: ["asombroso"]})
    return next(row for row in words_of(server, story) if row["id"] == word["id"])


def test_an_edit_is_a_new_revision_and_the_part_is_read_again_in_the_same_voice(server, models, runner):
    story = written(server, models, runner)
    switch(server, delivery={"stories": "plain"})   # one passage a part, so no text call to stub
    part = parts_of(server, story)[0]
    before = read(server, story, part)
    part = parts_of(server, story)[0]

    text = part["text"].replace("Marcos", "Lucía")
    answered = edit(server, story, part, text=text, translation="Lucía saw something amazing.")
    assert answered["part"]["text"] == text and answered["part"]["revision"] > part["revision"]
    assert answered["part"]["translation"] == "Lucía saw something amazing."
    assert answered["unmarked"] == []
    assert answered["part"]["imageRef"] == part["imageRef"], "the picture is not touched"

    again = read(server, story, answered["part"])
    assert [one["text"] for one in again["audioSegments"]] == [text]
    assert server.speech.calls[-1]["words"] == as_said(text)
    assert (again["audioProviderId"], again["audioModelId"], again["audioVoice"]) == (
        before["audioProviderId"], before["audioModelId"], before["audioVoice"])


def test_an_edit_from_a_stale_revision_is_refused(server, models, runner):
    story = written(server, models, runner)
    part = parts_of(server, story)[0]
    edit(server, story, part, text=part["text"] + " Otra frase.")
    stale = edit(server, story, part, expect=409, text="Nada.")
    assert stale["code"] == "stale_record"


def test_a_word_whose_form_changed_is_reported_until_its_new_form_is_sent(server, models, runner):
    story = written(server, models, runner)
    word = marked(server, story)
    part = parts_of(server, story)[0]
    text = part["text"].replace("asombroso", "asombrosa")

    lost = edit(server, story, part, text=text)
    assert lost["unmarked"] == [word["sourceText"]]

    part = parts_of(server, story)[0]
    kept = edit(server, story, part, text=text, forms={word["id"]: ["asombrosa"]})
    assert kept["unmarked"] == []
    grown = next(row for row in words_of(server, story) if row["id"] == word["id"])
    assert grown["forms"] == ["asombroso", "asombrosa"]


def test_a_new_form_must_be_in_the_text_and_is_trusted_as_a_form_of_the_word(server, models, runner):
    story = written(server, models, runner)
    word = marked(server, story)
    part = parts_of(server, story)[0]
    absent = edit(server, story, part, expect=422, forms={word["id"]: ["asombrosísimo"]})
    assert "not in the part's new text" in absent["message"]
    # A hand correction is the person's claim: no shared stem is asked for, unlike the writer's
    # forms, since the stem check misses hollow verbs and short stems (طَارَ → تَطِيرُ, πετώ → πετά).
    part = parts_of(server, story)[0]
    kept = edit(server, story, part, text="Marcos vio algo sorprendente.",
                forms={word["id"]: ["sorprendente"]})
    assert kept["unmarked"] == []
    grown = next(row for row in words_of(server, story) if row["id"] == word["id"])
    assert grown["forms"] == ["asombroso", "sorprendente"]


def test_a_story_still_being_made_is_not_edited(server, models, runner):
    story = written(server, models, runner)
    part = parts_of(server, story)[0]
    # Asking for its audio queues nothing, so open the job the way the dialog's Try again would.
    from acervo.repository import jobs
    jobs.enqueue(server.owner, "story", trigger="manual", subject_kind="story", subject_id=story["id"])
    busy = edit(server, story, part, expect=409, text="Nada.")
    assert busy["code"] == "story_busy"


def test_a_form_counts_as_marked_only_where_the_reader_would_mark_it():
    from acervo.stories.marks import marks as _marks
    assert _marks("помидор", "Красный помидор.") and not _marks("помидор", "красные помидоры")
    assert _marks("удивлённый", "Удивленный народ") and not _marks("pan", "panadería")
