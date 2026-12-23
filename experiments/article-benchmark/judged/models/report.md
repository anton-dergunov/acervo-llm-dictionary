# models

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: flash-lite-a, flash-lite-b (their mean, word by word).

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| flash | gemini-3.8-flash | 62038ce0 | 200 | 196 | 4 | 0 | 200 | 10 |
| flash-lite-a | gemini-3.5-flash-lite | 62038ce0 | 191 | 171 | 16 | 4 | 190 | 2 |
| flash-lite-b | gemini-3.5-flash-lite | 62038ce0 | 200 | 190 | 4 | 6 | 198 | 1 |
| pro | gemini-3.1-pro-preview | 62038ce0 | 200 | 197 | 3 | 0 | 200 | 20 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| flash | 200 | 0.075 | 6.5% | -0.295 [-0.372, -0.215] | 0.55 | -0.998 [-1.147, -0.855] | 0.005 |
| flash-lite-a | 190 | 0.447 | 33.7% | – | 1.64 | – | 0.032 |
| flash-lite-b | 198 | 0.308 | 27.8% | – | 1.45 | – | 0.040 |
| pro | 200 | 0.080 | 7.5% | -0.290 [-0.365, -0.212] | 0.59 | -0.953 [-1.117, -0.792] | 0.005 |

The two runs compared with, flash-lite-b − flash-lite-a (chance, if nothing else differs): serious -0.138 [-0.255, -0.027], with milder -0.186 [-0.362, -0.005].

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| flash | 196 | 0.077 | 6.6% | -0.231 [-0.310, -0.156] | 0.55 | -0.949 [-1.097, -0.797] | 0.000 |
| flash-lite-a | 171 | 0.333 | 27.5% | – | 1.48 | – | 0.029 |
| flash-lite-b | 190 | 0.300 | 26.8% | – | 1.46 | – | 0.037 |
| pro | 197 | 0.081 | 7.6% | -0.224 [-0.296, -0.156] | 0.59 | -0.898 [-1.054, -0.740] | 0.005 |

The two runs compared with, flash-lite-b − flash-lite-a (chance, if nothing else differs): serious -0.037 [-0.141, +0.067], with milder -0.074 [-0.245, +0.092].

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | flash | flash-lite-a | flash-lite-b | pro |
| --- | ---: | ---: | ---: | ---: |
| note.false | 9 (18) | 27 (17) | 28 (10) | 8 (12) |
| sense.missing | 4 (6) | 14 (10) | 13 (10) | 4 (5) |
| language.wrong | 0 (0) | 21 (0) | 0 (0) | 0 (0) |
| example.unnatural | 0 (3) | 8 (12) | 7 (9) | 2 (4) |
| field.ipa | 1 (3) | 6 (2) | 8 (0) | 1 (2) |
| sense.wrong | 0 (1) | 6 (1) | 4 (0) | 1 (3) |
| text.corrupt | 0 (0) | 5 (1) | 5 (1) | 0 (0) |
| note.missing | 1 (21) | 2 (45) | 1 (47) | 0 (22) |
| gloss.wrong | 1 (4) | 0 (7) | 1 (5) | 0 (4) |
| definition.unclear | 0 (3) | 0 (13) | 1 (9) | 0 (4) |
| new:example-absent | 0 (3) | 1 (0) | 0 (4) | 0 (1) |
| field.pos | 0 (0) | 1 (2) | 0 (1) | 0 (1) |
| example.missing-word | 0 (0) | 0 (1) | 1 (0) | 0 (0) |
| field.gender | 0 (0) | 0 (0) | 0 (0) | 1 (0) |
| note.filler | 0 (22) | 0 (88) | 0 (109) | 0 (33) |
| example.translation | 0 (4) | 0 (9) | 0 (4) | 0 (6) |
| sense.marginal | 0 (3) | 0 (5) | 0 (3) | 0 (4) |
| shortgloss.mismatch | 0 (1) | 0 (5) | 0 (5) | 0 (0) |
| definition.form | 0 (1) | 0 (1) | 0 (4) | 0 (2) |
| example.wrong-sense | 0 (0) | 0 (3) | 0 (3) | 0 (1) |
| sense.oversplit | 0 (0) | 0 (3) | 0 (0) | 0 (0) |
| field.register | 0 (0) | 0 (2) | 0 (0) | 0 (0) |
| new:example-missing | 0 (2) | 0 (0) | 0 (0) | 0 (0) |
| new:senses-merged | 0 (1) | 0 (0) | 0 (1) | 0 (0) |
| new:example-derived-form | 0 (0) | 0 (1) | 0 (0) | 0 (0) |
| new:orthography-capitalization | 0 (0) | 0 (0) | 0 (1) | 0 (0) |
| new:sense-merged | 0 (1) | 0 (0) | 0 (0) | 0 (0) |
| new:unhelpful-note-example | 0 (0) | 0 (0) | 0 (1) | 0 (0) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | flash | flash-lite-a | flash-lite-b | pro |
| --- | ---: | ---: | ---: | ---: |
| ar | 1 (3) | 2 (19) | 4 (17) | 2 (7) |
| de-DE | 0 (3) | 3 (16) | 3 (18) | 1 (6) |
| el-GR | 2 (7) | 6 (18) | 6 (16) | 1 (8) |
| en-US | 0 (4) | 5 (13) | 5 (16) | 1 (10) |
| es-ES | 0 (3) | 9 (21) | 1 (15) | 0 (2) |
| es-MX | 1 (9) | 13 (20) | 3 (11) | 2 (6) |
| fr-FR | 2 (9) | 5 (19) | 2 (17) | 1 (7) |
| hi-IN | 1 (5) | 0 (7) | 2 (11) | 0 (2) |
| id-ID | 0 (4) | 4 (16) | 4 (12) | 0 (3) |
| it-IT | 1 (1) | 2 (8) | 5 (12) | 1 (1) |
| ja-JP | 0 (6) | 3 (14) | 3 (12) | 1 (4) |
| ko-KR | 0 (2) | 4 (19) | 5 (18) | 0 (6) |
| nl-NL | 0 (2) | 3 (10) | 3 (16) | 0 (6) |
| pl-PL | 0 (10) | 5 (23) | 4 (17) | 0 (11) |
| pt-BR | 0 (10) | 5 (15) | 4 (12) | 2 (6) |
| ru | 2 (7) | 1 (11) | 1 (6) | 1 (7) |
| th-TH | 4 (6) | 5 (19) | 2 (14) | 1 (5) |
| tr-TR | 0 (8) | 4 (14) | 1 (16) | 0 (7) |
| vi-VN | 1 (5) | 1 (16) | 2 (18) | 0 (5) |
| zh-CN | 0 (5) | 5 (13) | 1 (14) | 2 (9) |
