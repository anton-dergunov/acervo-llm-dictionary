# ref-flash

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: ref-flash-none.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ref-flash-expand | gemini-3.8-flash | 62038ce0 | 60 | 60 | 0 | 0 | 60 | 16 |
| ref-flash-faithful | gemini-3.8-flash | 62038ce0 | 60 | 60 | 0 | 0 | 60 | 20 |
| ref-flash-none | gemini-3.8-flash | 62038ce0 | 60 | 60 | 0 | 0 | 60 | 12 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| ref-flash-expand | 60 | 0.200 | 18.3% | -0.033 [-0.150, +0.083] | 1.05 | -0.067 [-0.367, +0.250] | 0.000 |
| ref-flash-faithful | 60 | 0.417 | 28.3% | +0.183 [+0.017, +0.367] | 2.17 | +1.050 [+0.683, +1.433] | 0.000 |
| ref-flash-none | 60 | 0.233 | 20.0% | – | 1.12 | – | 0.000 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| ref-flash-expand | 60 | 0.200 | 18.3% | -0.033 [-0.150, +0.083] | 1.05 | -0.067 [-0.367, +0.250] | 0.000 |
| ref-flash-faithful | 60 | 0.417 | 28.3% | +0.183 [+0.017, +0.367] | 2.17 | +1.050 [+0.683, +1.433] | 0.000 |
| ref-flash-none | 60 | 0.233 | 20.0% | – | 1.12 | – | 0.000 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | ref-flash-expand | ref-flash-faithful | ref-flash-none |
| --- | ---: | ---: | ---: |
| sense.missing | 5 (4) | 8 (7) | 7 (10) |
| note.false | 1 (5) | 0 (0) | 5 (6) |
| sense.marginal | 1 (9) | 4 (24) | 0 (1) |
| gloss.wrong | 1 (1) | 3 (2) | 1 (2) |
| sense.wrong | 1 (0) | 4 (0) | 0 (0) |
| note.missing | 0 (5) | 4 (35) | 0 (9) |
| example.unnatural | 2 (1) | 1 (9) | 1 (1) |
| new:example-absent | 0 (3) | 1 (9) | 0 (2) |
| example.wrong-sense | 1 (1) | 0 (0) | 0 (2) |
| note.filler | 0 (15) | 0 (0) | 0 (15) |
| new:example-missing | 0 (2) | 0 (3) | 0 (3) |
| sense.oversplit | 0 (1) | 0 (5) | 0 (0) |
| new:sense-order | 0 (0) | 0 (5) | 0 (0) |
| definition.unclear | 0 (3) | 0 (1) | 0 (0) |
| example.translation | 0 (0) | 0 (2) | 0 (1) |
| field.ipa | 0 (0) | 0 (0) | 0 (1) |
| field.register | 0 (0) | 0 (1) | 0 (0) |
| new:examples-absent | 0 (0) | 0 (0) | 0 (1) |
| new:examples-missing | 0 (0) | 0 (1) | 0 (0) |
| new:sense-merged | 0 (0) | 0 (1) | 0 (0) |
| shortgloss.mismatch | 0 (1) | 0 (0) | 0 (0) |

## Size of an article

Means over the drafts judged.

| run | meanings | examples | notes | articles with 6 or more meanings |
| --- | ---: | ---: | ---: | ---: |
| ref-flash-expand | 2.3 | 2.13 | 1.78 | 0 |
| ref-flash-faithful | 2.7 | 1.45 | 0.0 | 1 |
| ref-flash-none | 1.8 | 1.72 | 1.67 | 0 |

## By kind of word, all answers

Serious mistakes, with milder ones in brackets, and the mean number of meanings.

| words | ref-flash-expand | ref-flash-faithful | ref-flash-none |
| --- | ---: | ---: | ---: |
| many-meanings (20) | 5 (26); 3.6 | 14 (58); 3.9 | 10 (35); 2.9 |
| plain-noun (20) | 3 (21); 1.6 | 1 (31); 2.0 | 1 (15); 1.1 |
| slang-idiom (20) | 4 (16); 1.8 | 10 (41); 2.1 | 3 (17); 1.4 |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | ref-flash-expand | ref-flash-faithful | ref-flash-none |
| --- | ---: | ---: | ---: |
| de-DE | 1 (3) | 0 (10) | 1 (10) |
| en-US | 2 (14) | 1 (17) | 1 (14) |
| es-ES | 4 (24) | 10 (53) | 4 (19) |
| fr-FR | 2 (4) | 6 (14) | 4 (8) |
| ru | 3 (18) | 8 (36) | 4 (16) |
