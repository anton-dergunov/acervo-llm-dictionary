# mm2-vlite-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: missing-meanings-vlite-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| missing-meanings-vlite-old | gemini-3.5-flash-lite | 62038ce0 | 90 | 87 | 1 | 2 | 89 | 2 |
| mm2-vlite-new | gemini-3.5-flash-lite | 23e00eec | 90 | 87 | 2 | 1 | 89 | 2 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| missing-meanings-vlite-old | 89 | 0.820 | 59.6% | – | 2.42 | – | 0.022 |
| mm2-vlite-new | 89 | 0.854 | 53.9% | +0.057 [-0.114, +0.250] | 2.46 | +0.045 [-0.239, +0.341] | 0.011 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| missing-meanings-vlite-old | 87 | 0.816 | 58.6% | – | 2.38 | – | 0.023 |
| mm2-vlite-new | 87 | 0.874 | 55.2% | +0.060 [-0.131, +0.262] | 2.51 | +0.095 [-0.202, +0.393] | 0.000 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | missing-meanings-vlite-old | mm2-vlite-new |
| --- | ---: | ---: |
| sense.missing | 48 (18) | 36 (14) |
| note.false | 9 (7) | 16 (6) |
| example.unnatural | 5 (9) | 7 (7) |
| sense.wrong | 3 (1) | 6 (0) |
| gloss.wrong | 1 (2) | 4 (5) |
| note.missing | 1 (35) | 3 (38) |
| field.ipa | 2 (0) | 1 (1) |
| text.corrupt | 1 (0) | 2 (0) |
| example.translation | 1 (1) | 1 (4) |
| example.wrong-sense | 2 (1) | 0 (3) |
| sense.marginal | 1 (1) | 1 (1) |
| example.missing-word | 1 (0) | 0 (0) |
| note.filler | 0 (45) | 0 (48) |
| shortgloss.mismatch | 0 (10) | 0 (3) |
| definition.unclear | 0 (3) | 0 (9) |
| sense.oversplit | 0 (4) | 0 (4) |
| field.pos | 0 (1) | 0 (1) |
| new:example-absent | 0 (1) | 0 (0) |
| new:nonstandard-spelling | 0 (1) | 0 (0) |
| new:note-incomplete-conjugation | 0 (1) | 0 (0) |
| new:sense-merged | 0 (1) | 0 (0) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | missing-meanings-vlite-old | mm2-vlite-new |
| --- | ---: | ---: |
| ar | 2 (12) | 4 (13) |
| de-DE | 5 (14) | 3 (10) |
| el-GR | 4 (7) | 2 (9) |
| en-US | 1 (5) | 2 (11) |
| es-ES | 2 (8) | 6 (13) |
| es-MX | 2 (10) | 2 (9) |
| fr-FR | 3 (12) | 3 (10) |
| hi-IN | 6 (16) | 4 (13) |
| id-ID | 2 (10) | 1 (15) |
| it-IT | 6 (10) | 6 (13) |
| ja-JP | 6 (11) | 6 (11) |
| ko-KR | 2 (11) | 8 (16) |
| nl-NL | 4 (9) | 2 (7) |
| pl-PL | 7 (12) | 7 (12) |
| pt-BR | 4 (12) | 3 (10) |
| ru | 5 (13) | 4 (11) |
| th-TH | 5 (13) | 5 (10) |
| tr-TR | 2 (14) | 3 (10) |
| vi-VN | 2 (10) | 3 (9) |
| zh-CN | 3 (6) | 2 (7) |
