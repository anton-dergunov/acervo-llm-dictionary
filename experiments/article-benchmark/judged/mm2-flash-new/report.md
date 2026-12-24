# mm2-flash-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: missing-meanings-flash-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| missing-meanings-flash-old | gemini-3.8-flash | 62038ce0 | 90 | 88 | 2 | 0 | 90 | 12 |
| mm2-flash-new | gemini-3.8-flash | 23e00eec | 90 | 89 | 1 | 0 | 90 | 12 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| missing-meanings-flash-old | 90 | 0.267 | 21.1% | – | 1.01 | – | 0.011 |
| mm2-flash-new | 90 | 0.267 | 22.2% | +0.000 [-0.122, +0.122] | 1.09 | +0.078 [-0.111, +0.267] | 0.011 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| missing-meanings-flash-old | 88 | 0.273 | 21.6% | – | 1.00 | – | 0.011 |
| mm2-flash-new | 89 | 0.247 | 21.3% | -0.023 [-0.136, +0.091] | 1.06 | +0.068 [-0.114, +0.273] | 0.011 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | missing-meanings-flash-old | mm2-flash-new |
| --- | ---: | ---: |
| sense.missing | 11 (17) | 15 (17) |
| note.false | 9 (7) | 8 (5) |
| field.ipa | 1 (0) | 1 (2) |
| note.missing | 1 (15) | 0 (20) |
| gloss.wrong | 1 (6) | 0 (2) |
| definition.unclear | 1 (2) | 0 (3) |
| example.wrong-sense | 1 (0) | 0 (1) |
| definition.form | 0 (0) | 1 (0) |
| note.filler | 0 (12) | 0 (14) |
| example.translation | 0 (2) | 0 (3) |
| example.unnatural | 0 (1) | 0 (3) |
| sense.oversplit | 0 (1) | 0 (2) |
| new:example-missing | 0 (1) | 0 (1) |
| new:example-absent | 0 (1) | 0 (0) |
| new:gloss-missing | 0 (0) | 0 (1) |
| new:note-incomplete | 0 (0) | 0 (1) |
| new:senses-merged | 0 (1) | 0 (0) |
| sense.marginal | 0 (1) | 0 (0) |
| shortgloss.mismatch | 0 (0) | 0 (1) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | missing-meanings-flash-old | mm2-flash-new |
| --- | ---: | ---: |
| ar | 3 (8) | 2 (6) |
| de-DE | 1 (5) | 0 (10) |
| el-GR | 0 (5) | 1 (2) |
| en-US | 0 (5) | 1 (7) |
| es-ES | 2 (6) | 2 (3) |
| es-MX | 0 (3) | 2 (4) |
| fr-FR | 1 (2) | 0 (1) |
| hi-IN | 0 (2) | 1 (2) |
| id-ID | 3 (5) | 2 (5) |
| it-IT | 0 (6) | 0 (3) |
| ja-JP | 4 (4) | 1 (6) |
| ko-KR | 1 (4) | 2 (4) |
| nl-NL | 2 (6) | 3 (7) |
| pl-PL | 3 (10) | 0 (8) |
| pt-BR | 1 (3) | 1 (3) |
| ru | 1 (2) | 0 (3) |
| th-TH | 0 (2) | 1 (4) |
| tr-TR | 1 (6) | 3 (8) |
| vi-VN | 0 (3) | 0 (7) |
| zh-CN | 1 (4) | 2 (5) |
