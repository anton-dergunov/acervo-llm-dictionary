# missing-meanings-vlite-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: missing-meanings-vlite-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| missing-meanings-vlite-new | gemini-3.5-flash-lite | 03767b40 | 90 | 85 | 1 | 4 | 89 | 2 |
| missing-meanings-vlite-old | gemini-3.5-flash-lite | 62038ce0 | 90 | 87 | 1 | 2 | 89 | 2 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| missing-meanings-vlite-new | 89 | 0.831 | 57.3% | -0.057 [-0.205, +0.102] | 2.29 | -0.227 [-0.489, +0.034] | 0.000 |
| missing-meanings-vlite-old | 89 | 0.899 | 64.0% | – | 2.51 | – | 0.034 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| missing-meanings-vlite-new | 85 | 0.788 | 55.3% | -0.108 [-0.265, +0.048] | 2.25 | -0.241 [-0.506, +0.012] | 0.000 |
| missing-meanings-vlite-old | 87 | 0.897 | 63.2% | – | 2.46 | – | 0.034 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | missing-meanings-vlite-new | missing-meanings-vlite-old |
| --- | ---: | ---: |
| sense.missing | 43 (16) | 50 (17) |
| note.false | 7 (3) | 11 (4) |
| example.unnatural | 4 (6) | 5 (9) |
| sense.wrong | 4 (0) | 5 (1) |
| example.wrong-sense | 3 (1) | 3 (1) |
| note.missing | 4 (25) | 1 (32) |
| gloss.wrong | 3 (6) | 2 (4) |
| text.corrupt | 4 (1) | 1 (1) |
| field.ipa | 0 (2) | 3 (0) |
| shortgloss.mismatch | 1 (8) | 1 (9) |
| example.translation | 1 (0) | 0 (3) |
| example.missing-word | 0 (0) | 1 (0) |
| note.filler | 0 (48) | 0 (45) |
| definition.unclear | 0 (4) | 0 (8) |
| sense.oversplit | 0 (5) | 0 (4) |
| sense.marginal | 0 (3) | 0 (1) |
| field.pos | 0 (2) | 0 (1) |
| new:example-absent | 0 (1) | 0 (1) |
| new:note-unclear-contrast | 0 (0) | 0 (1) |
| new:sense-overmerged | 0 (1) | 0 (0) |
| new:senses-merged | 0 (0) | 0 (1) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | missing-meanings-vlite-new | missing-meanings-vlite-old |
| --- | ---: | ---: |
| ar | 5 (10) | 2 (11) |
| de-DE | 6 (15) | 5 (15) |
| el-GR | 4 (15) | 4 (9) |
| en-US | 2 (10) | 2 (6) |
| es-ES | 3 (8) | 2 (10) |
| es-MX | 3 (9) | 3 (7) |
| fr-FR | 1 (5) | 2 (10) |
| hi-IN | 4 (14) | 6 (15) |
| id-ID | 2 (7) | 2 (10) |
| it-IT | 5 (13) | 6 (10) |
| ja-JP | 3 (13) | 6 (13) |
| ko-KR | 5 (13) | 3 (12) |
| nl-NL | 3 (7) | 3 (10) |
| pl-PL | 6 (9) | 8 (12) |
| pt-BR | 3 (10) | 6 (15) |
| ru | 6 (12) | 5 (14) |
| th-TH | 7 (14) | 6 (15) |
| tr-TR | 2 (6) | 3 (13) |
| vi-VN | 1 (8) | 3 (10) |
| zh-CN | 3 (6) | 3 (6) |
