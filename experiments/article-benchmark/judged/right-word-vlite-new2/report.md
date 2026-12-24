# right-word-vlite-new2

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: right-word-vlite-old2.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| right-word-vlite-new2 | gemini-3.5-flash-lite | 9561eaef | 90 | 85 | 3 | 2 | 89 | 2 |
| right-word-vlite-old2 | gemini-3.5-flash-lite | 62038ce0 | 90 | 88 | 2 | 0 | 90 | 2 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| right-word-vlite-new2 | 89 | 0.494 | 37.1% | -0.067 [-0.236, +0.112] | 2.10 | +0.146 [-0.124, +0.416] | 0.056 |
| right-word-vlite-old2 | 90 | 0.556 | 42.2% | – | 1.96 | – | 0.044 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| right-word-vlite-new2 | 85 | 0.494 | 36.5% | -0.082 [-0.271, +0.106] | 2.12 | +0.165 [-0.118, +0.459] | 0.047 |
| right-word-vlite-old2 | 88 | 0.557 | 42.0% | – | 1.93 | – | 0.045 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | right-word-vlite-new2 | right-word-vlite-old2 |
| --- | ---: | ---: |
| note.false | 15 (7) | 17 (4) |
| sense.missing | 12 (11) | 13 (14) |
| sense.wrong | 5 (0) | 5 (0) |
| example.unnatural | 4 (11) | 5 (3) |
| field.ipa | 4 (1) | 2 (3) |
| gloss.wrong | 4 (5) | 1 (4) |
| shortgloss.mismatch | 1 (8) | 2 (4) |
| example.wrong-sense | 0 (3) | 3 (3) |
| example.missing-word | 0 (1) | 3 (0) |
| field.reading | 1 (0) | 2 (0) |
| text.corrupt | 2 (0) | 1 (0) |
| field.pos | 1 (1) | 0 (2) |
| note.filler | 0 (39) | 0 (40) |
| note.missing | 0 (35) | 0 (36) |
| sense.marginal | 0 (5) | 0 (6) |
| definition.unclear | 0 (7) | 0 (3) |
| sense.oversplit | 0 (5) | 0 (3) |
| example.translation | 0 (4) | 0 (1) |
| new:example-absent | 0 (0) | 0 (2) |
| definition.form | 0 (0) | 0 (1) |
| field.register | 0 (1) | 0 (0) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | right-word-vlite-new2 | right-word-vlite-old2 |
| --- | ---: | ---: |
| ar | 3 (8) | 3 (9) |
| de-DE | 3 (13) | 1 (5) |
| el-GR | 3 (7) | 3 (10) |
| en-US | 1 (8) | 2 (9) |
| es-ES | 2 (13) | 5 (7) |
| es-MX | 2 (7) | 1 (6) |
| fr-FR | 2 (16) | 1 (12) |
| hi-IN | 1 (8) | 0 (7) |
| id-ID | 0 (7) | 3 (7) |
| it-IT | 7 (12) | 4 (11) |
| ja-JP | 5 (11) | 2 (9) |
| ko-KR | 3 (14) | 8 (17) |
| nl-NL | 0 (3) | 1 (5) |
| pl-PL | 1 (8) | 2 (10) |
| pt-BR | 4 (10) | 5 (14) |
| ru | 1 (7) | 2 (8) |
| th-TH | 3 (11) | 2 (7) |
| tr-TR | 1 (8) | 1 (7) |
| vi-VN | 0 (6) | 2 (7) |
| zh-CN | 2 (10) | 2 (9) |
