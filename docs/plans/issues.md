# Issues

Small defects, each deleted once fixed.

## A write made while an import is writing fails with SQLite's sentence

An import writes in one transaction, half a minute for a starter on the NAS
([`../features/export.md`](../features/export.md), "Import"). Reads go on meanwhile, but any other write
(a save, a capture, a job's step) waits `busy_timeout`, five seconds, and fails with "OperationalError:
database is locked", which reaches the owner as it is. It should say that an import is being written
and to try again in a moment, or wait for it.

## A loop take that says something else than its text is kept

The take check (`docs/features/loops.md` §2.4) re-records a directed take only when it speaks words of
its direction. A take saying something else entirely passes: in the Turkish starter's "How do you
feel?" loop, take 0 of the English *angry* (gemini-2.5-flash-tts) was heard by Whisper as «F you!»
and kept; the owner heard it on the tablet (2026-12-22) and it was recorded again by hand with
`make_showcase.py --retake`. Nothing flagged it, because "nothing else counts as wrong" was the rule
`experiments/take-verification/` settled: distance-and-likelihood rules raised the emotional
deliveries the owner wants.

A narrower rule may still be worth it: re-record when **none of the text's words is heard at all**
(no run of the transcript within a small distance of the text), as opposed to heard differently. It
must be measured before it ships, on the 2,032 stored loop lines of that experiment and its 82 judged
by ear, per language: Whisper base mishears short single words in some languages, and a laugh or
exclamation in place of the word may count as the text unheard. Run it over the twenty starters'
loops too, where it would have caught this take.

Measured in `experiments/said-otherwise/` (rule `unheard`): from τ 0.8 it fires only on the clips
judged wrong; over the starters' 5,811 loop takes Whisper turbo clears most of base's firings, except
single Chinese characters and Thai. Left: the owner's labels on the goldset task
`acervo-said-otherwise`, then the cell per language and the take route (`loops.md` §2.4).

## A take that says one of its words differently is kept

A voice that reads like a language model may change a word in place, and no check sees it. Of the
5,215 starter takes a Gemini voice read for ru, ar, th-TH and ja-JP (2026-12-22), the owner heard
three such in Russian, all kept by the check: «Я мою пол.» and «В анкете нужно указать пол.» as
«…половину» (the closing full stop read as the abbreviation, now left out of what a voice is sent,
`docs/features/pronunciation.md`), and the headword «работа» as «Работа-прайс». Whisper heard all
three as said; the check missed them because `hearing.rule.added` counts only words *outside* the
run of the transcript closest to the text, and only from three on (a story passage's threshold).
In the app nothing listens to a word's or an example's recording at all: only loop takes (for their
direction) and story passages are heard.

To do: a rule that flags a transcript whose closest run still differs from the text by a word — one
heard word longer than, or unlike, the text word it stands for — measured before it ships, then
used by `record.py` and, if it holds, by the app's recordings from a directed voice. The data is in
hand: each starter's `data/starter/<id>/heard.jsonl` (text, transcript) for the four Gemini
vocabularies, and the 17 others in the owner's listening, heard as right. The journal now holds the
three retakes, so the faults' transcripts are kept here: «Я – мою половину.», «Ванкисти нужно
указать половину.», «Работа-прайс.».
What a rule must survive, seen in the Russian scan: Whisper runs a preposition into the next word
(«на столе» → «настали»), hears single headwords loosely («отец» → «Айт-тец», right by ear), and
in Arabic (no short vowels), Thai (no spaces) and Japanese (kana for kanji) it is weaker still;
a by-ear sample per language sets the false-alarm rate it may cost.

Measured in the same experiment (rule `changed`): it catches the three faults in every cell, and at
k 4 (a heard word four letters longer) fires on none of the other 1,364 Russian takes; Arabic's
firings are nearly all base misspelling, cleared by turbo. Left: the same labels, then `record.py`.
