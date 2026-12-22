# Said otherwise: results

## `unheard`, over loop lines

Rows fired per threshold τ (share of the text's letters the closest stretch is away). `n/c`: cannot compare (digits, or a script of the text missing from the transcript).

### stored

| lang | rows | n/c | τ 0.5 | τ 0.6 | τ 0.67 | τ 0.75 | τ 0.8 | τ 0.9 | τ 1.0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| en | 1028 | 23 | 43 | 24 | 7 | 6 | 3 | 1 | 1 |
| es | 882 | 4 | 7 | 3 | 0 | 0 | 0 | 0 | 0 |
| ru | 117 | 7 | 2 | 1 | 1 | 0 | 0 | 0 | 0 |
| zh | 5 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| **all** | 2032 | 34 | 53 | 29 | 8 | 6 | 3 | 1 | 1 |

### starter

| lang | rows | n/c | τ 0.5 | τ 0.6 | τ 0.67 | τ 0.75 | τ 0.8 | τ 0.9 | τ 1.0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ar | 149 | 0 | 42 | 22 | 8 | 8 | 2 | 1 | 1 |
| de-DE | 151 | 0 | 8 | 1 | 1 | 1 | 1 | 0 | 0 |
| el-GR | 161 | 0 | 9 | 3 | 1 | 1 | 1 | 0 | 0 |
| en | 72 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| en-US | 2776 | 83 | 48 | 38 | 14 | 14 | 12 | 5 | 5 |
| es-MX | 448 | 2 | 25 | 10 | 2 | 2 | 2 | 2 | 2 |
| fr-FR | 134 | 1 | 17 | 15 | 11 | 7 | 3 | 2 | 2 |
| hi-IN | 69 | 66 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| id-ID | 155 | 1 | 17 | 11 | 0 | 0 | 0 | 0 | 0 |
| it-IT | 132 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ja-JP | 146 | 46 | 14 | 5 | 4 | 4 | 4 | 4 | 4 |
| ko-KR | 158 | 1 | 11 | 3 | 2 | 2 | 2 | 1 | 1 |
| nl-NL | 157 | 4 | 17 | 6 | 1 | 1 | 0 | 0 | 0 |
| pl-PL | 166 | 0 | 8 | 5 | 1 | 1 | 0 | 0 | 0 |
| pt-BR | 156 | 1 | 15 | 9 | 2 | 2 | 2 | 0 | 0 |
| ru | 152 | 1 | 9 | 2 | 1 | 1 | 1 | 0 | 0 |
| th-TH | 154 | 3 | 40 | 27 | 6 | 6 | 4 | 2 | 2 |
| tr-TR | 160 | 0 | 8 | 3 | 1 | 1 | 1 | 1 | 1 |
| vi-VN | 152 | 2 | 46 | 26 | 11 | 11 | 5 | 4 | 4 |
| zh-CN | 163 | 1 | 55 | 44 | 41 | 41 | 41 | 41 | 41 |
| **all** | 5811 | 214 | 393 | 231 | 108 | 104 | 82 | 64 | 64 |

### known

| lang | rows | n/c | τ 0.5 | τ 0.6 | τ 0.67 | τ 0.75 | τ 0.8 | τ 0.9 | τ 1.0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| en-US | 1 | 0 | 1 | 1 | 1 | 1 | 1 | 0 | 0 |
| **all** | 1 | 0 | 1 | 1 | 1 | 1 | 1 | 0 | 0 |

### Against what was judged by ear (the 82, and «F you!»)

| τ | wrong | right | unsure |
| --- | --- | --- | --- |
| 0.5 | 4 | 27 | 1 |
| 0.6 | 4 | 17 | 1 |
| 0.67 | 3 | 5 | 0 |
| 0.75 | 3 | 3 | 0 |
| 0.8 | 3 | 0 | 0 |
| 0.9 | 1 | 0 | 0 |
| 1.0 | 1 | 0 | 0 |

## `changed`, over word and example takes

Spaced scripts: rows fired per `k` (letters longer) and θ (unlike, share of the longer; `off` counts only longer). The known faults are the three Russian takes.

Rows: {'ar': 1238, 'ja-JP': 4, 'ru': 1364}; not comparable: 21.

| k | θ | ar | ja-JP | ru | known caught |
| --- | --- | --- | --- | --- | --- |
| 2 | 0.5 | 377 | 0 | 32 | 3/3 |
| 2 | 0.6 | 272 | 0 | 14 | 3/3 |
| 2 | 0.7 | 208 | 0 | 9 | 3/3 |
| 2 | 0.8 | 177 | 0 | 6 | 3/3 |
| 2 | off | 153 | 0 | 6 | 3/3 |
| 3 | 0.5 | 326 | 0 | 29 | 3/3 |
| 3 | 0.6 | 202 | 0 | 10 | 3/3 |
| 3 | 0.7 | 121 | 0 | 5 | 3/3 |
| 3 | 0.8 | 83 | 0 | 2 | 3/3 |
| 3 | off | 47 | 0 | 1 | 3/3 |
| 4 | 0.5 | 314 | 0 | 28 | 3/3 |
| 4 | 0.6 | 177 | 0 | 9 | 3/3 |
| 4 | 0.7 | 90 | 0 | 4 | 3/3 |
| 4 | 0.8 | 49 | 0 | 1 | 3/3 |
| 4 | off | 9 | 0 | 0 | 3/3 |
| 5 | 0.5 | 314 | 0 | 28 | 3/3 |
| 5 | 0.6 | 174 | 0 | 9 | 3/3 |
| 5 | 0.7 | 86 | 0 | 4 | 3/3 |
| 5 | 0.8 | 43 | 0 | 1 | 3/3 |
| 5 | off | 3 | 0 | 0 | 3/3 |

Scripts written without spaces: rows fired per `m` (characters heard beyond the text, in one run).
Rows: {'ja-JP': 1161, 'th-TH': 1238}; not comparable: 121.

| m | ja-JP | th-TH |
| --- | --- | --- |
| 2 | 10 | 25 |
| 3 | 0 | 4 |
| 4 | 0 | 0 |
| 5 | 0 | 0 |
| 6 | 0 | 0 |

## Loose cell sent to the ear

`unheard` τ ≥ 0.6; `changed` k = 3, θ = 0.6, m = 3. 480 rows fired: {('changed', 'ar'): 202, ('unheard', 'zh-CN'): 44, ('unheard', 'en-US'): 39, ('unheard', 'th-TH'): 27, ('unheard', 'vi-VN'): 26, ('unheard', 'en'): 25, ('unheard', 'ar'): 22, ('unheard', 'fr-FR'): 15, ('changed', 'ru'): 13, ('unheard', 'id-ID'): 11, ('unheard', 'es-MX'): 10, ('unheard', 'pt-BR'): 9, ('unheard', 'nl-NL'): 6, ('unheard', 'pl-PL'): 5, ('unheard', 'ja-JP'): 5, ('changed', 'th-TH'): 4, ('unheard', 'es'): 3, ('unheard', 'ru'): 3, ('unheard', 'el-GR'): 3, ('unheard', 'ko-KR'): 3, ('unheard', 'tr-TR'): 3, ('unheard', 'zh'): 1, ('unheard', 'de-DE'): 1}

