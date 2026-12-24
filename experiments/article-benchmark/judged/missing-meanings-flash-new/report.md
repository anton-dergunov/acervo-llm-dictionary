# missing-meanings-flash-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: missing-meanings-flash-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| missing-meanings-flash-new | gemini-3.8-flash | 03767b40 | 90 | 89 | 1 | 0 | 90 | 13 |
| missing-meanings-flash-old | gemini-3.8-flash | 62038ce0 | 90 | 88 | 2 | 0 | 90 | 12 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| missing-meanings-flash-new | 90 | 0.211 | 18.9% | -0.100 [-0.244, +0.022] | 0.97 | -0.122 [-0.356, +0.111] | 0.022 |
| missing-meanings-flash-old | 90 | 0.311 | 24.4% | – | 1.09 | – | 0.011 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| missing-meanings-flash-new | 89 | 0.180 | 18.0% | -0.114 [-0.250, +0.011] | 0.93 | -0.148 [-0.386, +0.091] | 0.022 |
| missing-meanings-flash-old | 88 | 0.295 | 23.9% | – | 1.09 | – | 0.011 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | missing-meanings-flash-new | missing-meanings-flash-old |
| --- | ---: | ---: |
| sense.missing | 11 (20) | 14 (17) |
| note.false | 8 (2) | 10 (11) |
| field.ipa | 2 (1) | 1 (1) |
| note.missing | 0 (12) | 1 (13) |
| example.unnatural | 0 (3) | 1 (0) |
| example.wrong-sense | 0 (3) | 1 (0) |
| sense.wrong | 0 (1) | 1 (1) |
| note.filler | 0 (11) | 0 (11) |
| gloss.wrong | 0 (4) | 0 (5) |
| example.translation | 0 (3) | 0 (3) |
| definition.unclear | 0 (3) | 0 (2) |
| new:example-missing | 0 (1) | 0 (1) |
| sense.oversplit | 0 (1) | 0 (1) |
| definition.form | 0 (1) | 0 (0) |
| new:example-absent | 0 (0) | 0 (1) |
| new:example.absent | 0 (1) | 0 (0) |
| new:gloss-missing | 0 (1) | 0 (0) |
| new:note-duplicates-example | 0 (0) | 0 (1) |
| new:sense-merged | 0 (1) | 0 (0) |
| new:sense-overmerged | 0 (0) | 0 (1) |
| new:senses-merged | 0 (0) | 0 (1) |
| sense.marginal | 0 (0) | 0 (1) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | missing-meanings-flash-new | missing-meanings-flash-old |
| --- | ---: | ---: |
| ar | 0 (7) | 3 (10) |
| de-DE | 3 (9) | 3 (7) |
| el-GR | 0 (3) | 1 (7) |
| en-US | 0 (5) | 0 (5) |
| es-ES | 1 (4) | 2 (5) |
| es-MX | 0 (1) | 1 (3) |
| fr-FR | 0 (1) | 1 (2) |
| hi-IN | 0 (5) | 0 (1) |
| id-ID | 0 (1) | 3 (6) |
| it-IT | 1 (4) | 0 (6) |
| ja-JP | 1 (5) | 3 (4) |
| ko-KR | 1 (3) | 1 (6) |
| nl-NL | 2 (5) | 1 (8) |
| pl-PL | 1 (8) | 4 (8) |
| pt-BR | 1 (7) | 1 (4) |
| ru | 0 (1) | 1 (3) |
| th-TH | 2 (5) | 0 (1) |
| tr-TR | 4 (5) | 3 (5) |
| vi-VN | 1 (5) | 0 (5) |
| zh-CN | 1 (3) | 0 (2) |
