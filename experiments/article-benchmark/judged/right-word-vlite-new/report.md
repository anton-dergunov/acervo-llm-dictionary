# right-word-vlite-new

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: right-word-vlite-old.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| right-word-vlite-new | gemini-3.5-flash-lite | 9561eaef | 90 | 87 | 2 | 1 | 89 | 2 |
| right-word-vlite-old | gemini-3.5-flash-lite | 62038ce0 | 90 | 88 | 2 | 0 | 90 | 2 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| right-word-vlite-new | 89 | 0.517 | 33.7% | -0.169 [-0.337, +0.000] | 1.87 | -0.045 [-0.303, +0.202] | 0.056 |
| right-word-vlite-old | 90 | 0.678 | 50.0% | – | 1.91 | – | 0.022 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| right-word-vlite-new | 87 | 0.506 | 33.3% | -0.172 [-0.333, -0.011] | 1.84 | -0.057 [-0.322, +0.184] | 0.046 |
| right-word-vlite-old | 88 | 0.670 | 48.9% | – | 1.90 | – | 0.011 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | right-word-vlite-new | right-word-vlite-old |
| --- | ---: | ---: |
| note.false | 14 (11) | 19 (6) |
| sense.missing | 14 (9) | 16 (12) |
| sense.wrong | 7 (0) | 9 (2) |
| example.unnatural | 6 (5) | 5 (2) |
| field.ipa | 3 (3) | 2 (1) |
| note.missing | 1 (24) | 2 (27) |
| shortgloss.mismatch | 2 (10) | 1 (4) |
| example.missing-word | 1 (0) | 2 (1) |
| example.wrong-sense | 0 (2) | 2 (2) |
| field.pos | 0 (1) | 2 (3) |
| field.reading | 2 (0) | 0 (0) |
| definition.unclear | 0 (8) | 1 (3) |
| gloss.wrong | 0 (3) | 1 (2) |
| sense.marginal | 1 (3) | 0 (1) |
| text.corrupt | 0 (1) | 1 (2) |
| note.filler | 0 (32) | 0 (37) |
| sense.oversplit | 0 (4) | 0 (3) |
| example.translation | 0 (4) | 0 (1) |
| field.gender | 0 (1) | 0 (0) |
| new:artificial-word-spacing | 0 (1) | 0 (0) |
| new:example-absent | 0 (0) | 0 (1) |
| new:note-contradicts-senses | 0 (0) | 0 (1) |
| new:note-muddled | 0 (1) | 0 (0) |
| new:sense-order | 0 (0) | 0 (1) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | right-word-vlite-new | right-word-vlite-old |
| --- | ---: | ---: |
| ar | 1 (6) | 4 (7) |
| de-DE | 0 (11) | 4 (11) |
| el-GR | 5 (8) | 4 (7) |
| en-US | 2 (5) | 2 (7) |
| es-ES | 2 (7) | 2 (6) |
| es-MX | 2 (6) | 2 (8) |
| fr-FR | 0 (12) | 3 (13) |
| hi-IN | 0 (10) | 2 (5) |
| id-ID | 1 (9) | 2 (5) |
| it-IT | 6 (13) | 2 (9) |
| ja-JP | 5 (9) | 5 (12) |
| ko-KR | 7 (11) | 5 (10) |
| nl-NL | 2 (4) | 1 (6) |
| pl-PL | 1 (9) | 3 (11) |
| pt-BR | 4 (11) | 5 (11) |
| ru | 1 (8) | 1 (5) |
| th-TH | 3 (8) | 4 (9) |
| tr-TR | 0 (7) | 2 (11) |
| vi-VN | 1 (4) | 4 (10) |
| zh-CN | 3 (8) | 4 (9) |
