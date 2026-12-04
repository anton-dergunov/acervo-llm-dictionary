# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures. They are listed in Settings ▸ Data ▸ Import. Their recordings are
made (the feature doc's "Recordings"), so far for es-MX only. Bundles carry stories and loops, a
loop with its track and script (`docs/features/export.md`, "What a bundle holds"). The stories and
loops of 13 starters are made and collected in `data/starter/showcase/` (their text is tracked).
What is left is the rest of that run, hand-correcting what reads wrong, the owner's review, and one
more release carrying all of it. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md); the folder is
[`vocabularies/`](../../../vocabularies/README.md).

Each step below is sized to be done in one go from a cold start: it names what to read, and nothing
else needs reading. A step that grows past that is split at the boundary it names. When a step is
done, its reasoning goes into the topic doc and the step leaves this list.

**The owner installs the starters once, from the release in step 3.** A rebuilt starter installs only
under another name (the feature doc, "The package"), so installing earlier means missing the
recordings, stories and loops.

## 1 · The rest of the run (the owner's terminal)

The first run (4 Dec 2026, 01:47–09:21) made 16 starters in ~7.5 hours, about 28 minutes each, with
$7.16 of model cost in the log, and collected 13. Its spot check found what this step repairs:

- **id-ID** is whole but uncollected (the run was stopped during collection); **vi-VN**'s "How do you
  feel?" loop failed on a voice rate limit; **ar** failed throughout, because Gemini voices refuse
  `ar-XA` (fixed: they are sent `ar-EG`); **el-GR, nl-NL, pl-PL, th-TH** were not reached (each of
  their locales was checked with one live word and is accepted).
- **16 stories are made again**: 14 read in part or whole by Wavenet (the first story of each
  vocabulary ran out of Gemini voices while the loops rendered; stories now come first), and all three
  Hindi ones, read with no directions because of two bugs now fixed (Whisper hears Hindi in Urdu's
  script; the segmenter's `。` for `।`).

Same environment as the first run, in this order (each resumes where it stopped if run again):

```bash
cd <the repository>
export STARTER_EXPECT_ACCOUNT=<the digest account's email> STARTER_EXPECT_PROJECT=<its project>
export LEXIBEAT_BUNDLE_ROOT=<the pinned sample bundle's directory>      # lexibeat-production-core, v3
run() { nice -n 15 .venv/bin/python scripts/starter/make_showcase.py "$@"; }

run                                   # collects id-ID, then makes el-GR, nl-NL, pl-PL, th-TH (~2 h)
run --retry --only ar,vi-VN           # Arabic with ar-EG, and vi-VN's loop (~35 min)
run --remake "de-DE:A dog at the wedding" \
  --remake "en-US:A dog at the wedding" \
  --remake "es-MX:A dog at the wedding" \
  --remake "fr-FR:A dog at the wedding" \
  --remake "hi-IN:Why bees dance" \
  --remake "hi-IN:A dog at the wedding" \
  --remake "hi-IN:Holi" \
  --remake "it-IT:A dog at the wedding" \
  --remake "ja-JP:Why bees dance" \
  --remake "ja-JP:A dog at the wedding" \
  --remake "ko-KR:A dog at the wedding" \
  --remake "pt-BR:A dog at the wedding" \
  --remake "ru:A dog at the wedding" \
  --remake "tr-TR:A dog at the wedding" \
  --remake "tr-TR:Why bees dance" \
  --remake "zh-CN:A dog at the wedding"   # 16 stories, 64 pictures at one a minute (~2–2.5 h)
```

- **Watch it:** its own lines say what was asked for, what is running and what is whole, and it prints
  the command that reads the run's logs as `admin log --failed` does ("why something failed:"). The
  scratch directory `data/starter/showcase-run/` holds `logs/` (the server's and LexiBeat's) and
  `server/` (`jobs.log`, `model-calls.log`, `activity.log`). After each vocabulary it names any story
  still read by a plain voice, with the `--remake` argument for it: run those too.
- **Resume it:** run the same command again. What was asked for is not asked twice, and a job
  interrupted by stopping is queued again. A failed one is reported with its sentence and queued again
  only with `--retry`. A remake already done is skipped when the same command runs again, so a stopped
  remake run is resumed by repeating it; `--remake-again` makes one once more. Another account or
  credential in the same scratch directory is refused.
- **Collected:** a vocabulary that is whole is written to `data/starter/showcase/<id>/` (its text is
  tracked; its `media/` is ignored). Commit the text after each command.

## 2 · Hand-correcting the text (two sessions: the tools while step 1 runs, the review after it)

The owner reviews every vocabulary after this step, so what an agent can correct is corrected first,
**in all twenty**: the owner will re-record anything that needs it. A story's or loop's text is
spoken, so a correction is re-recorded through the app, never edited into the JSON.

**The bar is an error, not a preference**: wrong grammar (a form the language does not use there),
a wrong fact or remark (a "false friend" that is none), a line that contradicts itself or its
neighbour, a translation that says something else, a word forced in so the sentence is unnatural. A
sentence that is merely plain stays. A language that is the owner's (es, en, ru) is still corrected:
their review comes after. The first run's Russian errors show the kind:

- the "How do you feel?" loop (story format): «Ребёнок счастливый. Но он грустный.», «Мальчик
  испуганный», «Он взволнованный», «Никто не одинокий»: long adjective forms where Russian needs
  short ones, and a contradiction;
- the "Getting around town" radio lesson: a false-friend remark on «парк», which is no false friend,
  and «Друзья должны приезжать без предупреждения» ("friends should arrive without warning");
- the dog story's «Иван был удивлённый» (that story is remade in step 1; review the new one).

What to build, read first `docs/features/stories.md`, `docs/features/loops.md` and
`docs/architecture/server.md`:

1. **`PUT /stories/{id}/parts/{part}`** `{text, translation}`: replaces a part's text through
   `repository.graph` (a new revision) with an `activity.log` line. The existing
   `POST /stories/{id}/parts/{part}/audio` then re-records it in the story's own voice. Marks are found,
   not stored, so they follow.
2. **`PUT /loops/{id}/script`** `{script}`: stores an owner-edited script (`repository/loop_scripts.keep`).
   The existing `POST /loops/{id}/music`, with the loop's own style and seed, re-renders from the
   stored script (it already sends it to LexiBeat so new music keeps the lines). Check first in the
   `lexibeat` repository how it validates a supplied script (must a line hold the word verbatim? what
   happens to an invalid one?): an invalid edit must fail with LexiBeat's sentence and never fall back
   to writing new lines. A fix that belongs in LexiBeat is made there (version bump, tag, re-pin).
3. **`scripts/starter/revisions.yaml`** (tracked): per `ID:IDEA`, `{from, to}` replacements on the
   spoken text and its translation; **`make_showcase.py --revise`** applies them (story: PUT the
   part, POST its audio; loop: GET the script, replace, PUT it, POST music with the same style and
   seed), waits and re-collects. A `from` already replaced is skipped; one found nowhere is reported.
4. Write the Russian revisions, run `--revise --only ru` end to end on the scratch server, and check
   the collected JSON and `admin log --failed` (an invalid script refused with its sentence).

No interface for either edit yet; say so in the docs. Points 1–4 are one session and can run while
step 1 does.

5. **The review, once step 1 has collected all twenty** (a session of its own): read every story part
   and loop script (lines, remarks, intro, outro, translations) of every vocabulary in
   `data/starter/showcase/*/showcase.json`, one subagent per few languages, each returning
   `{from, to}` revisions with a one-line reason; check each proposal before it goes into
   `revisions.yaml` (the `to` must still hold the word the story or loop teaches, in a form the
   language uses). Then the owner runs `--revise` for all (one re-recorded part is ~1 minute, a
   re-rendered loop ~5), and the reasons go to the owner as the list to check by ear. A pattern that
   recurs across languages (a word forced in its dictionary form) is noted in `docs/plans/issues.md`
   against the writer's prompt, not fixed here.

## 3 · The release

First the recordings of the other nineteen, in the owner's terminal (a few minutes a vocabulary,
inside the free allowance; re-running carries on where it stopped):

```bash
.venv/bin/python scripts/starter/record.py run --chain vertex:Wavenet,vertex:Standard
```

Then as the feature doc's "The package" says: re-bundle, install one changed zip on a scratch server, the
owner's go-ahead, `--tag vocabularies-YYYY.MM.N`, `gh release create`, one link checked. The README's
"Importing costs nothing" paragraph then says what arrives with the words (recordings included, so
"Recordings are made only when you play a word" goes), its "Each one is the vocabulary's folder plus
its pictures" names the recordings, and the feature doc's zip sizes (~125 MB) are updated. Three loops
are ~13 MB and three stories ~7 MB a vocabulary, so a zip comes to ~150–180 MB.
