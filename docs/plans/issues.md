# Issues

Small defects, each deleted once fixed.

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
