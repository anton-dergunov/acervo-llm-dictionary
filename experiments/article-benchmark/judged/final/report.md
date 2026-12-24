# final

Judge: claude-sonnet-5-6, effort default, rubric 6002af6c1ac56180. Against: flash-lite-b.

## What was written

| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| final-flash | gemini-3.8-flash | 9561eaef | 200 | 195 | 5 | 0 | 200 | 10 |
| final-lite | gemini-3.5-flash-lite | 9561eaef | 200 | 192 | 4 | 4 | 200 | 2 |
| final-pro | gemini-3.1-pro-preview | 9561eaef | 200 | 196 | 4 | 0 | 200 | 21 |
| flash | gemini-3.8-flash | 62038ce0 | 200 | 196 | 4 | 0 | 200 | 10 |
| flash-lite-b | gemini-3.5-flash-lite | 62038ce0 | 200 | 190 | 4 | 6 | 198 | 1 |

## All answers

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| final-flash | 200 | 0.095 | 9.0% | -0.202 [-0.283, -0.121] | 0.49 | -0.965 [-1.116, -0.813] | 0.015 |
| final-lite | 200 | 0.375 | 31.5% | +0.081 [-0.010, +0.172] | 1.52 | +0.071 [-0.091, +0.232] | 0.040 |
| final-pro | 200 | 0.040 | 4.0% | -0.258 [-0.333, -0.182] | 0.62 | -0.833 [-0.990, -0.677] | 0.010 |
| flash | 200 | 0.050 | 4.5% | -0.247 [-0.333, -0.167] | 0.57 | -0.879 [-1.035, -0.722] | 0.010 |
| flash-lite-b | 198 | 0.298 | 26.8% | – | 1.45 | – | 0.040 |

## Only the answers compose's check lets through

Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. Δ is per article, paired by word, with its 95% interval.

| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |
| final-flash | 195 | 0.097 | 9.2% | -0.190 [-0.275, -0.111] | 0.51 | -0.947 [-1.106, -0.788] | 0.010 |
| final-lite | 192 | 0.365 | 30.2% | +0.070 [-0.027, +0.172] | 1.53 | +0.081 [-0.097, +0.253] | 0.036 |
| final-pro | 196 | 0.041 | 4.1% | -0.249 [-0.333, -0.175] | 0.62 | -0.820 [-0.979, -0.656] | 0.010 |
| flash | 196 | 0.051 | 4.6% | -0.243 [-0.328, -0.159] | 0.58 | -0.868 [-1.032, -0.704] | 0.005 |
| flash-lite-b | 190 | 0.289 | 25.8% | – | 1.45 | – | 0.037 |

## By kind, all answers

Severity 3, and severity 2 in brackets.

| kind | final-flash | final-lite | final-pro | flash | flash-lite-b |
| --- | ---: | ---: | ---: | ---: | ---: |
| note.false | 13 (12) | 32 (14) | 6 (25) | 5 (22) | 27 (12) |
| sense.missing | 4 (7) | 12 (5) | 2 (9) | 4 (8) | 12 (9) |
| field.ipa | 3 (2) | 8 (2) | 2 (1) | 2 (0) | 8 (0) |
| example.unnatural | 0 (1) | 9 (7) | 0 (3) | 0 (3) | 8 (6) |
| text.corrupt | 0 (0) | 8 (3) | 0 (0) | 0 (1) | 5 (2) |
| gloss.wrong | 0 (5) | 4 (6) | 0 (8) | 1 (6) | 2 (5) |
| sense.wrong | 1 (1) | 2 (1) | 0 (0) | 0 (0) | 4 (2) |
| definition.unclear | 0 (7) | 3 (10) | 0 (6) | 0 (3) | 1 (12) |
| language.wrong | 0 (0) | 2 (1) | 0 (0) | 0 (1) | 0 (1) |
| note.missing | 0 (17) | 1 (51) | 0 (22) | 0 (16) | 0 (55) |
| example.translation | 0 (1) | 1 (11) | 0 (7) | 0 (5) | 0 (5) |
| example.wrong-sense | 0 (1) | 1 (5) | 0 (0) | 0 (0) | 0 (2) |
| field.gender | 1 (0) | 0 (0) | 0 (0) | 0 (1) | 0 (0) |
| note.filler | 0 (22) | 0 (88) | 0 (25) | 0 (25) | 0 (102) |
| sense.marginal | 0 (1) | 0 (11) | 0 (4) | 0 (3) | 0 (2) |
| shortgloss.mismatch | 0 (0) | 0 (12) | 0 (1) | 0 (2) | 0 (4) |
| new:example-absent | 0 (2) | 0 (1) | 0 (1) | 0 (4) | 0 (4) |
| sense.oversplit | 0 (2) | 0 (1) | 0 (2) | 0 (1) | 0 (0) |
| field.pos | 0 (1) | 0 (2) | 0 (0) | 0 (0) | 0 (1) |
| definition.form | 0 (0) | 0 (0) | 0 (2) | 0 (0) | 0 (0) |
| new:capitalization-error | 0 (0) | 0 (0) | 0 (0) | 0 (0) | 0 (1) |
| new:definition-too-narrow | 0 (0) | 0 (0) | 0 (0) | 0 (0) | 0 (1) |
| new:example-missing | 0 (0) | 0 (0) | 0 (0) | 0 (0) | 0 (1) |
| new:example-spelling | 0 (0) | 0 (0) | 0 (0) | 0 (0) | 0 (1) |
| new:example.absent | 0 (0) | 0 (0) | 0 (0) | 0 (1) | 0 (0) |
| new:merged-senses | 0 (0) | 0 (0) | 0 (0) | 0 (1) | 0 (0) |
| new:no-examples | 0 (0) | 0 (0) | 0 (1) | 0 (0) | 0 (0) |
| new:sense-merged | 0 (0) | 0 (0) | 0 (0) | 0 (0) | 0 (1) |
| new:senses-merged | 0 (0) | 0 (0) | 0 (0) | 0 (1) | 0 (0) |
| new:ungrammatical-note | 0 (0) | 0 (0) | 0 (0) | 0 (1) | 0 (0) |

## By language, all answers

Serious mistakes in ten articles, and with milder ones in brackets. Ten words are an anecdote: read a language only where every run agrees.

| language | final-flash | final-lite | final-pro | flash | flash-lite-b |
| --- | ---: | ---: | ---: | ---: | ---: |
| ar | 3 (6) | 4 (16) | 0 (9) | 0 (7) | 4 (18) |
| de-DE | 1 (5) | 2 (12) | 0 (6) | 0 (4) | 4 (17) |
| el-GR | 2 (8) | 5 (17) | 1 (5) | 0 (5) | 5 (18) |
| en-US | 0 (5) | 6 (23) | 0 (7) | 1 (6) | 6 (15) |
| es-ES | 1 (7) | 4 (18) | 0 (4) | 0 (4) | 0 (13) |
| es-MX | 1 (4) | 3 (9) | 1 (6) | 1 (10) | 3 (10) |
| fr-FR | 1 (7) | 4 (17) | 1 (6) | 1 (7) | 2 (17) |
| hi-IN | 0 (5) | 3 (10) | 0 (4) | 0 (5) | 2 (10) |
| id-ID | 2 (6) | 3 (10) | 0 (4) | 0 (4) | 3 (13) |
| it-IT | 1 (1) | 3 (13) | 0 (2) | 1 (1) | 5 (13) |
| ja-JP | 1 (4) | 5 (16) | 1 (6) | 0 (5) | 3 (13) |
| ko-KR | 1 (4) | 4 (15) | 1 (11) | 0 (3) | 2 (13) |
| nl-NL | 0 (4) | 5 (13) | 2 (6) | 0 (4) | 2 (18) |
| pl-PL | 0 (8) | 5 (20) | 1 (9) | 1 (12) | 3 (17) |
| pt-BR | 1 (6) | 7 (17) | 0 (7) | 0 (10) | 5 (12) |
| ru | 0 (3) | 2 (9) | 0 (5) | 2 (5) | 2 (8) |
| th-TH | 2 (4) | 1 (14) | 0 (4) | 3 (7) | 2 (17) |
| tr-TR | 1 (4) | 2 (19) | 0 (13) | 0 (6) | 2 (13) |
| vi-VN | 1 (6) | 3 (21) | 0 (3) | 0 (7) | 2 (18) |
| zh-CN | 0 (2) | 4 (15) | 0 (7) | 0 (3) | 2 (15) |
