# ref-lite

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: ref-lite-none.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ref-lite-expand | gemini-3.5-flash-lite | 62038ce0 | 60 | 47 | 13 | 0 | 60 | 2 |
| ref-lite-faithful | gemini-3.5-flash-lite | 62038ce0 | 60 | 50 | 10 | 0 | 60 | 2 |
| ref-lite-none | gemini-3.5-flash-lite | 62038ce0 | 60 | 59 | 1 | 0 | 60 | 2 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| ref-lite-expand | 60 | 0.833 | 53.3% | +0.350 [+0.100, +0.617] | 2.70 | +0.283 [-0.167, +0.733] | 0.000 |
| ref-lite-faithful | 60 | 1.100 | 56.7% | +0.617 [+0.283, +0.983] | 3.87 | +1.450 [+0.817, +2.133] | 0.000 |
| ref-lite-none | 60 | 0.483 | 38.3% | – | 2.42 | – | 0.017 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| ref-lite-expand | 47 | 0.660 | 40.4% | +0.170 [-0.106, +0.468] | 2.60 | +0.064 [-0.404, +0.553] | 0.000 |
| ref-lite-faithful | 50 | 0.900 | 48.0% | +0.400 [+0.060, +0.760] | 3.76 | +1.260 [+0.600, +1.980] | 0.000 |
| ref-lite-none | 59 | 0.475 | 37.3% | – | 2.42 | – | 0.017 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | ref-lite-expand | ref-lite-faithful | ref-lite-none |
| --- | ---: | ---: | ---: |
| language.wrong | 17 (0) | 14 (0) | 1 (0) |
| sense.missing | 9 (9) | 7 (7) | 11 (11) |
| sense.wrong | 6 (0) | 11 (1) | 2 (1) |
| example.unnatural | 7 (11) | 7 (21) | 2 (4) |
| sense.marginal | 3 (17) | 12 (39) | 0 (3) |
| note.missing | 1 (19) | 6 (29) | 3 (26) |
| gloss.wrong | 1 (4) | 3 (9) | 3 (5) |
| note.false | 3 (6) | 0 (0) | 4 (2) |
| text.corrupt | 0 (0) | 2 (1) | 2 (0) |
| example.translation | 2 (1) | 1 (7) | 0 (3) |
| definition.unclear | 1 (4) | 1 (6) | 0 (7) |
| example.wrong-sense | 0 (1) | 1 (1) | 1 (1) |
| field.ipa | 0 (0) | 0 (1) | 1 (0) |
| new:examples-missing | 0 (0) | 1 (1) | 0 (0) |
| note.filler | 0 (29) | 0 (0) | 0 (43) |
| sense.oversplit | 0 (4) | 0 (18) | 0 (0) |
| new:example-absent | 0 (2) | 0 (10) | 0 (3) |
| shortgloss.mismatch | 0 (2) | 0 (3) | 0 (6) |
| new:sense-order | 0 (2) | 0 (6) | 0 (0) |
| field.register | 0 (0) | 0 (3) | 0 (0) |
| new:example-missing | 0 (0) | 0 (2) | 0 (0) |
| definition.form | 0 (0) | 0 (1) | 0 (0) |
| new:example-too-hard | 0 (0) | 0 (1) | 0 (0) |
| new:note-muddled | 0 (0) | 0 (0) | 0 (1) |
| new:transliterated-headword | 0 (1) | 0 (0) | 0 (0) |

## Size of an article

Means over the drafts judged.

| run | meanings | examples | notes | articles with 6 or more meanings |
| --- | ---: | ---: | ---: | ---: |
| ref-lite-expand | 2.48 | 2.47 | 1.47 | 0 |
| ref-lite-faithful | 4.35 | 2.88 | 0.0 | 14 |
| ref-lite-none | 1.7 | 1.65 | 1.42 | 0 |

## By kind of word, all answers

Serious mistakes, with milder ones in brackets, and the mean number of meanings.

| words | ref-lite-expand | ref-lite-faithful | ref-lite-none |
| --- | ---: | ---: | ---: |
| many-meanings (20) | 19 (64); 3.4 | 26 (114); 8.0 | 16 (70); 2.5 |
| plain-noun (20) | 16 (51); 2.1 | 19 (64); 2.8 | 3 (30); 1.1 |
| slang-idiom (20) | 15 (47); 2.0 | 21 (54); 2.4 | 10 (45); 1.4 |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | ref-lite-expand | ref-lite-faithful | ref-lite-none |
| --- | ---: | ---: | ---: |
| de-DE | 5 (12) | 4 (17) | 3 (14) |
| en-US | 9 (32) | 14 (47) | 5 (29) |
| es-ES | 29 (70) | 28 (98) | 14 (55) |
| fr-FR | 2 (13) | 13 (27) | 2 (18) |
| ru | 5 (35) | 7 (43) | 5 (29) |
