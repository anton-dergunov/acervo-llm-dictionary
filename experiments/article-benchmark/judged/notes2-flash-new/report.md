# notes2-flash-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: notes-flash-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| notes-flash-old | gemini-3.8-flash | 62038ce0 | 90 | 89 | 1 | 0 | 90 | 10 |
| notes2-flash-new | gemini-3.8-flash | fade3bfe | 90 | 88 | 1 | 1 | 90 | 10 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| notes-flash-old | 90 | 0.067 | 6.7% | – | 0.51 | – | 0.011 |
| notes2-flash-new | 90 | 0.111 | 11.1% | +0.044 [-0.033, +0.133] | 0.51 | +0.000 [-0.178, +0.178] | 0.011 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| notes-flash-old | 89 | 0.067 | 6.7% | – | 0.49 | – | 0.011 |
| notes2-flash-new | 88 | 0.114 | 11.4% | +0.057 [-0.023, +0.148] | 0.50 | +0.011 [-0.182, +0.205] | 0.011 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | notes-flash-old | notes2-flash-new |
| --- | ---: | ---: |
| note.false | 5 (9) | 4 (3) |
| sense.missing | 0 (4) | 4 (3) |
| field.ipa | 1 (1) | 1 (1) |
| gloss.wrong | 0 (0) | 1 (2) |
| sense.wrong | 0 (0) | 1 (1) |
| text.corrupt | 1 (0) | 0 (0) |
| note.filler | 0 (13) | 0 (10) |
| note.missing | 0 (8) | 0 (9) |
| example.unnatural | 0 (2) | 0 (2) |
| new:example-absent | 0 (2) | 0 (1) |
| definition.unclear | 0 (0) | 0 (2) |
| example.translation | 0 (1) | 0 (1) |
| definition.form | 0 (1) | 0 (0) |
| new:example-missing | 0 (0) | 0 (1) |
| sense.oversplit | 0 (0) | 0 (1) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | notes-flash-old | notes2-flash-new |
| --- | ---: | ---: |
| ar | 0 (2) | 1 (4) |
| de-DE | 0 (1) | 0 (1) |
| el-GR | 1 (4) | 1 (5) |
| en-US | 1 (4) | 0 (3) |
| es-ES | 0 (1) | 1 (2) |
| es-MX | 0 (3) | 0 (1) |
| fr-FR | 0 (3) | 0 (2) |
| hi-IN | 0 (5) | 1 (4) |
| id-ID | 0 (4) | 1 (1) |
| it-IT | 0 (3) | 2 (8) |
| ja-JP | 1 (3) | 0 (2) |
| ko-KR | 1 (3) | 0 (0) |
| nl-NL | 1 (2) | 1 (3) |
| pl-PL | 0 (1) | 0 (0) |
| pt-BR | 0 (3) | 0 (2) |
| ru | 1 (3) | 0 (0) |
| th-TH | 0 (0) | 0 (2) |
| tr-TR | 0 (0) | 1 (2) |
| vi-VN | 0 (1) | 1 (3) |
| zh-CN | 0 (0) | 0 (1) |
