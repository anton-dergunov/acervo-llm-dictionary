# interim

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: flash-lite-a.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| flash | gemini-3.8-flash | 62038ce0 | 200 | 196 | 4 | 0 | 200 | 10 |
| flash-lite-a | gemini-3.5-flash-lite | 62038ce0 | 191 | 171 | 16 | 4 | 190 | 2 |
| pro | gemini-3.1-pro-preview | 62038ce0 | 200 | 197 | 3 | 0 | 200 | 20 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| flash | 200 | 0.065 | 6.5% | -0.321 [-0.411, -0.232] | 0.53 | -1.021 [-1.200, -0.847] | 0.005 |
| flash-lite-a | 190 | 0.384 | 32.1% | – | 1.56 | – | 0.037 |
| pro | 200 | 0.085 | 8.5% | -0.295 [-0.395, -0.195] | 0.59 | -0.958 [-1.126, -0.784] | 0.005 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| flash | 196 | 0.066 | 6.6% | -0.238 [-0.327, -0.155] | 0.53 | -0.958 [-1.137, -0.786] | 0.000 |
| flash-lite-a | 171 | 0.298 | 26.9% | – | 1.43 | – | 0.035 |
| pro | 197 | 0.086 | 8.6% | -0.213 [-0.308, -0.124] | 0.59 | -0.864 [-1.036, -0.692] | 0.005 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | flash | flash-lite-a | pro |
| --- | ---: | ---: | ---: |
| note.false | 9 (18) | 25 (19) | 9 (14) |
| sense.missing | 4 (9) | 13 (11) | 4 (9) |
| language.wrong | 0 (0) | 14 (1) | 0 (0) |
| example.unnatural | 0 (2) | 7 (13) | 2 (2) |
| field.ipa | 1 (2) | 7 (1) | 1 (2) |
| sense.wrong | 0 (1) | 5 (2) | 1 (3) |
| text.corrupt | 0 (1) | 4 (1) | 0 (0) |
| note.missing | 0 (17) | 1 (49) | 0 (24) |
| definition.unclear | 0 (2) | 1 (12) | 0 (3) |
| new:example-absent | 0 (3) | 1 (0) | 0 (2) |
| field.pos | 0 (0) | 1 (2) | 0 (0) |
| field.gender | 0 (0) | 0 (0) | 1 (0) |
| new:definition-ungrammatical | 0 (0) | 1 (0) | 0 (0) |
| note.filler | 0 (21) | 0 (86) | 0 (29) |
| gloss.wrong | 0 (5) | 0 (6) | 0 (5) |
| example.translation | 0 (4) | 0 (6) | 0 (4) |
| sense.marginal | 0 (2) | 0 (2) | 0 (4) |
| shortgloss.mismatch | 0 (1) | 0 (6) | 0 (0) |
| example.wrong-sense | 0 (1) | 0 (3) | 0 (0) |
| sense.oversplit | 0 (1) | 0 (3) | 0 (0) |
| definition.form | 0 (0) | 0 (1) | 0 (2) |
| new:example-missing | 0 (2) | 0 (0) | 0 (0) |
| new:sense-merged | 0 (2) | 0 (0) | 0 (0) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | flash | flash-lite-a | pro |
| --- | ---: | ---: | ---: |
| ar | 0 (3) | 1 (18) | 1 (8) |
| de-DE | 0 (5) | 3 (13) | 1 (6) |
| el-GR | 1 (9) | 5 (19) | 1 (7) |
| en-US | 0 (4) | 5 (13) | 1 (10) |
| es-ES | 0 (2) | 8 (19) | 0 (3) |
| es-MX | 1 (9) | 8 (16) | 2 (7) |
| fr-FR | 1 (6) | 5 (16) | 2 (7) |
| hi-IN | 1 (6) | 0 (7) | 0 (2) |
| id-ID | 0 (4) | 3 (15) | 0 (3) |
| it-IT | 1 (1) | 2 (7) | 1 (2) |
| ja-JP | 0 (5) | 3 (16) | 1 (4) |
| ko-KR | 0 (5) | 6 (16) | 0 (8) |
| nl-NL | 0 (2) | 3 (11) | 0 (6) |
| pl-PL | 1 (11) | 5 (23) | 0 (8) |
| pt-BR | 0 (7) | 5 (15) | 2 (5) |
| ru | 2 (6) | 1 (11) | 1 (7) |
| th-TH | 4 (7) | 3 (18) | 2 (5) |
| tr-TR | 0 (5) | 4 (13) | 0 (7) |
| vi-VN | 0 (5) | 1 (18) | 0 (5) |
| zh-CN | 1 (3) | 2 (12) | 2 (8) |
