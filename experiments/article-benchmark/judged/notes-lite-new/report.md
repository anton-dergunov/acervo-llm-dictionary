# notes-lite-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: notes-lite-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| notes-lite-new | gemini-3.5-flash-lite | aad13bc9 | 90 | 89 | 0 | 1 | 89 | 2 |
| notes-lite-old | gemini-3.5-flash-lite | 62038ce0 | 90 | 83 | 5 | 2 | 89 | 2 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| notes-lite-new | 89 | 0.292 | 25.8% | -0.102 [-0.239, +0.034] | 1.38 | -0.159 [-0.420, +0.114] | 0.045 |
| notes-lite-old | 89 | 0.393 | 30.3% | – | 1.56 | – | 0.056 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| notes-lite-new | 89 | 0.292 | 25.8% | -0.061 [-0.195, +0.073] | 1.38 | -0.073 [-0.354, +0.207] | 0.045 |
| notes-lite-old | 83 | 0.349 | 26.5% | – | 1.48 | – | 0.048 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | notes-lite-new | notes-lite-old |
| --- | ---: | ---: |
| note.false | 17 (4) | 15 (6) |
| sense.missing | 4 (6) | 6 (7) |
| field.ipa | 4 (5) | 5 (5) |
| example.unnatural | 1 (2) | 5 (5) |
| language.wrong | 0 (0) | 4 (0) |
| sense.marginal | 1 (2) | 1 (2) |
| sense.wrong | 1 (2) | 1 (1) |
| text.corrupt | 0 (0) | 2 (0) |
| note.missing | 0 (25) | 1 (28) |
| example.translation | 1 (7) | 0 (6) |
| example.missing-word | 1 (1) | 0 (1) |
| note.filler | 0 (30) | 0 (40) |
| definition.unclear | 0 (5) | 0 (4) |
| gloss.wrong | 0 (4) | 0 (2) |
| shortgloss.mismatch | 0 (4) | 0 (2) |
| example.wrong-sense | 0 (1) | 0 (0) |
| field.register | 0 (1) | 0 (0) |
| new:irrelevant-variety-note | 0 (1) | 0 (0) |
| new:note-incomplete | 0 (1) | 0 (0) |
| sense.oversplit | 0 (1) | 0 (0) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | notes-lite-new | notes-lite-old |
| --- | ---: | ---: |
| ar | 2 (7) | 0 (6) |
| de-DE | 1 (5) | 3 (13) |
| el-GR | 0 (4) | 2 (6) |
| en-US | 1 (6) | 0 (9) |
| es-ES | 1 (6) | 3 (6) |
| es-MX | 2 (6) | 2 (9) |
| fr-FR | 1 (5) | 2 (9) |
| hi-IN | 2 (12) | 1 (6) |
| id-ID | 1 (3) | 1 (6) |
| it-IT | 3 (8) | 4 (6) |
| ja-JP | 1 (11) | 0 (11) |
| ko-KR | 0 (2) | 1 (4) |
| nl-NL | 2 (6) | 0 (5) |
| pl-PL | 3 (6) | 5 (8) |
| pt-BR | 2 (7) | 2 (10) |
| ru | 1 (6) | 2 (4) |
| th-TH | 0 (4) | 1 (3) |
| tr-TR | 2 (9) | 4 (7) |
| vi-VN | 1 (6) | 2 (6) |
| zh-CN | 0 (4) | 0 (5) |
