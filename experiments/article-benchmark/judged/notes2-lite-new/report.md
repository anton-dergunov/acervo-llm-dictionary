# notes2-lite-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: notes-lite-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| notes-lite-old | gemini-3.5-flash-lite | 62038ce0 | 90 | 83 | 5 | 2 | 89 | 2 |
| notes2-lite-new | gemini-3.5-flash-lite | fade3bfe | 90 | 84 | 5 | 1 | 89 | 2 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| notes-lite-old | 89 | 0.483 | 36.0% | – | 1.60 | – | 0.079 |
| notes2-lite-new | 89 | 0.472 | 33.7% | -0.011 [-0.169, +0.157] | 1.42 | -0.180 [-0.461, +0.101] | 0.034 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| notes-lite-old | 83 | 0.446 | 32.5% | – | 1.51 | – | 0.072 |
| notes2-lite-new | 84 | 0.357 | 29.8% | -0.075 [-0.212, +0.075] | 1.32 | -0.163 [-0.463, +0.150] | 0.036 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | notes-lite-old | notes2-lite-new |
| --- | ---: | ---: |
| note.false | 18 (5) | 18 (3) |
| language.wrong | 5 (0) | 8 (0) |
| sense.missing | 9 (3) | 2 (11) |
| example.unnatural | 3 (7) | 8 (6) |
| field.ipa | 7 (3) | 3 (5) |
| sense.wrong | 2 (1) | 3 (0) |
| text.corrupt | 3 (0) | 2 (0) |
| note.missing | 2 (26) | 0 (29) |
| sense.marginal | 1 (2) | 1 (4) |
| note.filler | 0 (38) | 0 (16) |
| definition.unclear | 0 (4) | 0 (6) |
| example.translation | 0 (5) | 0 (1) |
| shortgloss.mismatch | 0 (3) | 0 (3) |
| example.missing-word | 0 (1) | 0 (1) |
| gloss.wrong | 0 (2) | 0 (0) |
| sense.oversplit | 0 (1) | 0 (1) |
| example.wrong-sense | 0 (0) | 0 (1) |
| field.pos | 0 (0) | 0 (1) |
| new:example-absent | 0 (1) | 0 (0) |
| new:example-missing | 0 (0) | 0 (1) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | notes-lite-old | notes2-lite-new |
| --- | ---: | ---: |
| ar | 0 (5) | 2 (7) |
| de-DE | 3 (12) | 2 (6) |
| el-GR | 2 (6) | 2 (5) |
| en-US | 1 (9) | 0 (5) |
| es-ES | 4 (6) | 2 (4) |
| es-MX | 2 (9) | 2 (4) |
| fr-FR | 3 (9) | 3 (8) |
| hi-IN | 1 (7) | 2 (7) |
| id-ID | 1 (6) | 0 (4) |
| it-IT | 6 (10) | 9 (14) |
| ja-JP | 0 (9) | 1 (9) |
| ko-KR | 2 (5) | 0 (4) |
| nl-NL | 0 (5) | 3 (6) |
| pl-PL | 4 (5) | 2 (5) |
| pt-BR | 3 (10) | 5 (10) |
| ru | 2 (5) | 2 (6) |
| th-TH | 2 (4) | 1 (4) |
| tr-TR | 5 (9) | 3 (7) |
| vi-VN | 2 (6) | 0 (6) |
| zh-CN | 0 (5) | 1 (5) |
