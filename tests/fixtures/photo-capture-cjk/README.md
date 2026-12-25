# Chinese, Japanese and Korean photo fixtures

Photos of printed pages, signs and handwriting, Google Vision's recorded answers for them, and their true text. The
layout is tested on the answers (`tests/unit/ocr/test_layout_cjk_photos.py`), and
[`experiments/photo-capture-cjk/`](../../../experiments/photo-capture-cjk/README.md) scores all of it. That experiment
also used photos that may not be shared; only their scores are in this repository.

## Sources and licences

All from Wikimedia Commons. **Every file was changed:** reduced to at most 2,048 pixels, saved again as a JPEG without
its metadata, and cut to the part with the text where the last column says so. A photo under CC BY-SA stays under
that licence here, and so does its changed version.

| File | Commons file | Author | Licence | Cut |
| --- | --- | --- | --- | --- |
| `zh-board.jpg` | [宝带桥介绍（桥栏）.jpg](https://commons.wikimedia.org/wiki/File:宝带桥介绍（桥栏）.jpg) | 云在动 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | yes |
| `zh-sign.jpg` | [Information board at a tourist attraction in Guizhou, China 2019-07-06.jpg](https://commons.wikimedia.org/wiki/File:Information_board_at_a_tourist_attraction_in_Guizhou,_China_2019-07-06.jpg) | Harald Groven | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) | yes |
| `ja-board.jpg` | [Daian-ji Nara 006.jpg](https://commons.wikimedia.org/wiki/File:Daian-ji_Nara_006.jpg) | Brakeet | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) | yes |
| `ja-plaque.jpg` | [Korekiyo Takahashi memorial park 0612150012.jpg](https://commons.wikimedia.org/wiki/File:Korekiyo_Takahashi_memorial_park_0612150012.jpg) | Tokyo Watcher | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | yes |
| `ja-vertical-board.jpg` | [Kumai zuido commentary board.jpg](https://commons.wikimedia.org/wiki/File:Kumai_zuido_commentary_board.jpg) | 利用者名42 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | yes |
| `ja-vertical-novel.jpg` | [Heibon-pp.10-11.jpg](https://commons.wikimedia.org/wiki/File:Heibon-pp.10-11.jpg) | a novel printed in 1908, uploaded by Hatukanezumi | public domain | no |
| `ja-vertical-brush.jpg` | [Nihon Kenpo01.jpg](https://commons.wikimedia.org/wiki/File:Nihon_Kenpo01.jpg) | the Japanese government, 1946 | public domain | no |
| `ja-handwriting.jpg` | [Japanese Writing System Yokogaki.jpg](https://commons.wikimedia.org/wiki/File:Japanese_Writing_System_Yokogaki.jpg) | Takashi Mukoda | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) | no |
| `ja-notice.jpg` | [Handwritten notice in Japanese-komejirushi at the bottom of each page.png](https://commons.wikimedia.org/wiki/File:Handwritten_notice_in_Japanese-komejirushi_at_the_bottom_of_each_page.png) | Tmtm | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | yes |
| `ko-board.jpg` | [Signs of Samcheung SeokTap and SeokDeung in Pyochungsa.JPG](https://commons.wikimedia.org/wiki/File:Signs_of_Samcheung_SeokTap_and_SeokDeung_in_Pyochungsa.JPG) | HappyMidnight | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | no |

## `truth.txt`

The text as printed and the words a learner would tap, written from the photos before Vision was asked. Claude wrote
it, and **no native speaker has read it**. The format is at the top of
[`common.py`](../../../experiments/photo-capture-cjk/common.py). **Never write the truth with the reader being tested.**

## `vision/`

One answer per photo and set of hints: `own` is the page's own language, `mixed` is Spanish, English, Chinese, Japanese
and Korean together, as for an owner with five vocabularies. Characters, outlines, breaks and languages are as Vision
sent them; the confidence of single characters is left out.
