# Japanese readings and Vietnamese tones in the starters

## Japanese: 517 words, 405 with kanji

| | reading | no reading | reading not in kana | no kanji |
| --- | ---: | ---: | ---: | ---: |
| raw reply | 218 | 0 | 187 | 112 |
| first draft | 218 | 187 | 0 | 112 |
| corrected | 405 | 0 | 0 | 112 |

First drafts without a reading, by model: gemini-api:gemini-3.1-flash-lite 187

## Vietnamese: 511 words

| | match | differ | no tone it can read | no transcription | syllables do not line up |
| --- | ---: | ---: | ---: | ---: | ---: |
| raw reply | 178 | 58 | 154 | 114 | 7 |
| first draft | 186 | 58 | 153 | 106 | 8 |
| corrected | 505 | 0 | 1 | 0 | 5 |
| first draft, first reader | 182 | 61 | 154 | 106 | 8 |
| corrected, first reader | 501 | 4 | 1 | 0 | 5 |

First drafts writing tones as marks over the vowel: 46, classed no tone it can read 40, differ 3, match 2, syllables do not line up 1

By model, first drafts: gemini-api:gemini-3.1-flash-lite: match 48, no transcription 36, no tone it can read 16, differ 7; gemini-api:gemini-3.5-flash-lite: match 138, no tone it can read 137, no transcription 70, differ 51, syllables do not line up 8

### Where this reader and the first one differ

| word | stage | transcription | first reader | this one |
| --- | --- | --- | --- | --- |
| cuộc họp | corrected | `/kuək˨˩ hɔp˨˩/` | differ | match |
| đẹp | first | `/ɗɛp˨˩/` | differ | match |
| lười biếng | first | `/lɨəj˨˩ ˀbiəŋ˧˥/` | differ | match |
| lười biếng | corrected | `/lɨəj˨˩ ˀbiəŋ˧˥/` | differ | match |
| mệt | first | `/mə̰t˨/` | missing | match |
| mệt | corrected | `/mḛt˨˩/` | differ | match |
| đọc | first | `/ɗɔk͡p˨˩/` | differ | match |
| đọc | corrected | `/ɗawk͡p˨˩/` | differ | match |

### Corrected articles the check doubts

| word | spelled | transcription | read | class |
| --- | --- | --- | --- | --- |
| cơn đau | ngang ngang | `/ɗaw˧˧/` | ngang | syllables do not line up |
| email | ngang | `/i˧˧ mew˧˧/` | ngang ngang | syllables do not line up |
| ghế sofa | sắc ngang | `/ɣe˧˥ so˧˧ faː˧˧/` | sắc ngang ngang | syllables do not line up |
| taxi | ngang | `/tak̚˧˦ si˧˧/` | sắc ngang | syllables do not line up |
| vali | ngang | `/vaː˧˧ li˧˧/` | ngang ngang | syllables do not line up |
| vườn | huyền | `/vɨə̀n/` | None | no tone it can read |

## What the whole shipped check does with the raw reply

| vocabulary | outcome | words |
| --- | --- | ---: |
| ja-JP | passes | 329 |
| ja-JP | demoted by reading (incomplete) | 187 |
| ja-JP | passed over by another check | 1 |
| vi-VN | demoted by tone (incomplete) | 267 |
| vi-VN | passes | 153 |
| vi-VN | demoted by tone | 58 |
| vi-VN | demoted by dictionary | 33 |
