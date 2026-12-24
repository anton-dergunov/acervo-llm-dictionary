# right-word-flash-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: right-word-flash-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| right-word-flash-new | gemini-3.8-flash | 9561eaef | 90 | 89 | 1 | 0 | 90 | 11 |
| right-word-flash-old | gemini-3.8-flash | 62038ce0 | 90 | 89 | 1 | 0 | 90 | 11 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| right-word-flash-new | 90 | 0.100 | 7.8% | -0.056 [-0.144, +0.044] | 0.59 | +0.011 [-0.167, +0.189] | 0.000 |
| right-word-flash-old | 90 | 0.156 | 15.6% | – | 0.58 | – | 0.011 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| right-word-flash-new | 89 | 0.101 | 7.9% | -0.056 [-0.157, +0.045] | 0.60 | +0.011 [-0.169, +0.202] | 0.000 |
| right-word-flash-old | 89 | 0.157 | 15.7% | – | 0.58 | – | 0.011 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | right-word-flash-new | right-word-flash-old |
| --- | ---: | ---: |
| note.false | 4 (6) | 5 (2) |
| sense.missing | 2 (6) | 4 (4) |
| sense.wrong | 2 (0) | 1 (0) |
| gloss.wrong | 1 (2) | 1 (3) |
| example.unnatural | 0 (2) | 2 (2) |
| field.ipa | 0 (1) | 1 (1) |
| definition.unclear | 0 (0) | 1 (1) |
| note.filler | 0 (7) | 0 (9) |
| note.missing | 0 (10) | 0 (6) |
| example.translation | 0 (3) | 0 (2) |
| new:example-absent | 0 (2) | 0 (3) |
| example.wrong-sense | 0 (2) | 0 (1) |
| sense.marginal | 0 (1) | 0 (2) |
| shortgloss.mismatch | 0 (1) | 0 (2) |
| sense.oversplit | 0 (1) | 0 (1) |
| text.corrupt | 0 (1) | 0 (0) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | right-word-flash-new | right-word-flash-old |
| --- | ---: | ---: |
| ar | 3 (7) | 0 (2) |
| de-DE | 0 (2) | 1 (2) |
| el-GR | 0 (1) | 0 (0) |
| en-US | 0 (2) | 0 (0) |
| es-ES | 0 (2) | 1 (5) |
| es-MX | 0 (3) | 0 (4) |
| fr-FR | 1 (5) | 1 (3) |
| hi-IN | 1 (2) | 0 (3) |
| id-ID | 0 (1) | 1 (2) |
| it-IT | 0 (5) | 1 (1) |
| ja-JP | 0 (2) | 0 (2) |
| ko-KR | 1 (3) | 1 (2) |
| nl-NL | 0 (1) | 1 (4) |
| pl-PL | 0 (2) | 1 (3) |
| pt-BR | 0 (1) | 1 (2) |
| ru | 2 (3) | 1 (4) |
| th-TH | 1 (1) | 2 (3) |
| tr-TR | 0 (4) | 1 (4) |
| vi-VN | 0 (3) | 1 (4) |
| zh-CN | 0 (3) | 0 (2) |
