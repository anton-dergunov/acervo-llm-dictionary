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
| fr-FR | 153 | 3 | 23 | 20 | 13 | 9 | 5 | 4 | 4 |
| hi-IN | 69 | 66 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| id-ID | 155 | 1 | 17 | 11 | 0 | 0 | 0 | 0 | 0 |
| it-IT | 153 | 1 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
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
| **all** | 5851 | 216 | 402 | 236 | 110 | 106 | 84 | 66 | 66 |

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

`unheard` τ ≥ 0.6; `changed` k = 3, θ = 0.6, m = 3. 485 rows fired: {('changed', 'ar'): 202, ('unheard', 'zh-CN'): 44, ('unheard', 'en-US'): 39, ('unheard', 'th-TH'): 27, ('unheard', 'vi-VN'): 26, ('unheard', 'en'): 25, ('unheard', 'ar'): 22, ('unheard', 'fr-FR'): 20, ('changed', 'ru'): 13, ('unheard', 'id-ID'): 11, ('unheard', 'es-MX'): 10, ('unheard', 'pt-BR'): 9, ('unheard', 'nl-NL'): 6, ('unheard', 'pl-PL'): 5, ('unheard', 'ja-JP'): 5, ('changed', 'th-TH'): 4, ('unheard', 'es'): 3, ('unheard', 'ru'): 3, ('unheard', 'el-GR'): 3, ('unheard', 'ko-KR'): 3, ('unheard', 'tr-TR'): 3, ('unheard', 'zh'): 1, ('unheard', 'de-DE'): 1}

## Against every label

`unheard` by threshold, over the loop lines judged by ear here and in `take-verification/`.

| τ | wrong caught | right fired on |
| --- | --- | --- |
| 0.5 | 41 | 66 |
| 0.6 | 41 | 55 |
| 0.67 | 21 | 18 |
| 0.75 | 21 | 12 |
| 0.8 | 19 | 5 |
| 0.9 | 9 | 2 |
| 1.0 | 9 | 2 |

`unheard` as it ships (τ 0.6; in a script written without spaces only a silent take or six characters more than the text; a transcript of three words more held to whole words), rows fired per language; and `added` (three words heard outside the text), rows it fires on that `unheard` does not and that did not leak a word of a known direction:

| lang | rows | fired | judged wrong | judged right | not judged | added |
| --- | --- | --- | --- | --- | --- | --- |
| ar | 149 | 22 | 0 | 0 | 22 | 0 |
| de | 151 | 1 | 0 | 1 | 0 | 0 |
| el | 161 | 3 | 0 | 0 | 3 | 1 |
| en | 3877 | 67 | 38 | 27 | 2 | 7 |
| es | 1330 | 14 | 2 | 11 | 1 | 4 |
| fr | 153 | 20 | 1 | 14 | 5 | 1 |
| hi | 69 | 0 | 0 | 0 | 0 | 0 |
| id | 155 | 11 | 0 | 0 | 11 | 0 |
| it | 153 | 0 | 0 | 0 | 0 | 0 |
| ja | 146 | 0 | 0 | 0 | 0 | 0 |
| ko | 158 | 3 | 0 | 0 | 3 | 1 |
| nl | 157 | 6 | 0 | 0 | 6 | 0 |
| pl | 166 | 5 | 0 | 0 | 5 | 0 |
| pt | 156 | 9 | 0 | 0 | 9 | 1 |
| ru | 269 | 3 | 1 | 2 | 0 | 0 |
| th | 154 | 1 | 0 | 0 | 1 | 0 |
| tr | 160 | 3 | 0 | 0 | 3 | 0 |
| vi | 152 | 26 | 0 | 0 | 26 | 2 |
| zh | 168 | 1 | 0 | 0 | 1 | 1 |

What `added` alone fires on, none of it judged by ear:

| lang | text | heard |
| --- | --- | --- |
| es | parpadear | ¡Ah! Para pa' de ya |
| en | Imagine a bus so long it looks like a tr | Imagine a bus so long it looks like a train. Think Leo for train for back quote quoted bac |
| el | το ταξί | Τα, τ' όταν ξέρω, όχι, όχι, όχι, όχι, όχι, όχι, όχι, όχι, όχι, όχι, όχι, όχι, όχι, όχι, όχ |
| vi | bình tĩnh | Bình tỉnh Đừng lò sả |
| vi | bình tĩnh | Bình tỉnh Đừng lo lắng Bình sẽ giúp bảng. |
| en | smile | Smile! It's great to have you here and it's good to see you! |
| en | arrive | arrive, alleviated and satisfied. I'll turn to know, a long vacation or task. |
| en | apple | Apple, fresh go and natural, thinking in a bite, cruciant and saladable. |
| fr | arriver | Arrivé... Oh... En fin... |
| en | Imagine a wolf moving in slow motion, sa | Imagine a wolf moving in slow motion saying, back quote, volny, back quote. |
| en | In Mexico, we call the bus `el camión`. | In Mexico, we call the bus back, quote, el camión. |
| es | aburrido | Ah, ya hubo ruido. |
| en | rice | Rice, the moment you put it in the plate, reconforting and cotidian. |
| es | tener hambre | Tener hambre, teniendo hambre, robando la pancita y ya listos para comer. Pero claro, un p |
| es | aburrido | ¡Ahh! ¡No ha borrido! |
| zh | 吃 | 吃,那咋等着啦,还吃点饭吧 |
| pt | com fome | Confome, rodando barriga com ansiosa antecipação, mas claramente saiu um pouco. Confome. |
| ko | 무섭다 | 부.. 부.. 부.. 부섭다 |

Over the word and example takes, `changed` as it ships (four letters longer) and what `unheard` would fire on:

| lang | rows | changed | unheard | of those judged right |
| --- | --- | --- | --- | --- |
| ar | 1238 | 9 | 61 | 0 |
| ja | 1165 | 0 | 1 | 0 |
| ru | 1364 | 0 | 5 | 4 |
| th | 1238 | 0 | 2 | 0 |

Known changed words caught: 3 of 3.

