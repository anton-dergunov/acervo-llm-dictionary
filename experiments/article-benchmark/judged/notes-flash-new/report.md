# notes-flash-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: notes-flash-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| notes-flash-new | gemini-3.8-flash | aad13bc9 | 90 | 88 | 1 | 1 | 90 | 10 |
| notes-flash-old | gemini-3.8-flash | 62038ce0 | 90 | 89 | 1 | 0 | 90 | 10 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| notes-flash-new | 90 | 0.033 | 3.3% | -0.067 [-0.156, +0.011] | 0.58 | +0.111 [-0.078, +0.300] | 0.011 |
| notes-flash-old | 90 | 0.100 | 8.9% | – | 0.47 | – | 0.011 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| notes-flash-new | 88 | 0.034 | 3.4% | -0.057 [-0.136, +0.023] | 0.58 | +0.125 [-0.068, +0.318] | 0.011 |
| notes-flash-old | 89 | 0.101 | 9.0% | – | 0.46 | – | 0.011 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | notes-flash-new | notes-flash-old |
| --- | ---: | ---: |
| note.false | 0 (7) | 7 (5) |
| sense.missing | 1 (5) | 1 (1) |
| field.ipa | 1 (3) | 1 (1) |
| definition.unclear | 1 (1) | 0 (0) |
| gloss.wrong | 1 (1) | 0 (0) |
| text.corrupt | 0 (0) | 1 (0) |
| note.filler | 0 (13) | 0 (11) |
| note.missing | 0 (11) | 0 (8) |
| example.unnatural | 0 (3) | 0 (2) |
| example.translation | 0 (2) | 0 (1) |
| new:example-absent | 0 (2) | 0 (0) |
| sense.marginal | 0 (1) | 0 (1) |
| definition.form | 0 (0) | 0 (1) |
| language.wrong | 0 (1) | 0 (0) |
| new:example-missing | 0 (0) | 0 (1) |
| new:examples-absent | 0 (1) | 0 (0) |
| new:no-examples | 0 (0) | 0 (1) |
| sense.oversplit | 0 (0) | 0 (1) |
| sense.wrong | 0 (1) | 0 (0) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | notes-flash-new | notes-flash-old |
| --- | ---: | ---: |
| ar | 1 (6) | 0 (3) |
| de-DE | 0 (2) | 0 (1) |
| el-GR | 0 (2) | 1 (2) |
| en-US | 0 (3) | 1 (3) |
| es-ES | 0 (2) | 0 (1) |
| es-MX | 0 (5) | 0 (3) |
| fr-FR | 0 (7) | 0 (1) |
| hi-IN | 1 (5) | 0 (4) |
| id-ID | 0 (1) | 2 (4) |
| it-IT | 0 (4) | 1 (3) |
| ja-JP | 0 (1) | 1 (3) |
| ko-KR | 0 (1) | 1 (3) |
| nl-NL | 0 (0) | 1 (2) |
| pl-PL | 0 (2) | 0 (1) |
| pt-BR | 0 (3) | 0 (3) |
| ru | 1 (2) | 1 (2) |
| th-TH | 0 (1) | 0 (0) |
| tr-TR | 0 (2) | 0 (0) |
| vi-VN | 0 (3) | 0 (3) |
| zh-CN | 0 (0) | 0 (0) |
