# The parts of a kanji: does KanjiVG with KANJIDIC2 explain them?

The character card says what a Chinese character is made of (`docs/features/articles.md`, "The character card"). Its table is Make
Me a Hanzi's, which is Chinese: Pinyin readings, Chinese stroke numbering, and no Japanese-only forms. This reads what the Japanese
sources would put on a kanji's card: **KanjiVG**'s parts (already pinned for the Write sheet, so its strokes are the ones the card
would light), and **KANJIDIC2**'s readings and meanings. It was the gate before the card was built for Japanese.

**Status:** read 25 Dec 2026, free. The owner chose to build it with the three changes under "Decided"; shipped
(`web/src/characters/kanji.json`; [`articles.md`](../../docs/features/articles.md), "The character card").

## Method

`look.py` downloads the pinned KanjiVG release and the newest KANJIDIC2 into the ignored `out/cache/`, and prints a table for any
kanji (its docstring has the rule for a part). `look.py count` counts the Japanese starter's kanji. `forms.py` reads, from English
Wiktionary, which kanji are simplified forms and which pictures, into `web/src/characters/kanjiForms.json`; its pages are cached
with the character pictures'.

**KANJIDIC2's licence** (EDRDG licence statement, read 25 Dec 2026): CC BY-SA 4.0, derived files included. An app must credit the
EDRDG on a screen of its own, such as About, not only on a start screen, link to the licence and the KANJIDIC project page, and keep
the data reasonably current. Settings ▸ About's Credits is that screen. Its SKIP codes are under a non-commercial licence; they
would not be used.

## Results

**Coverage, the starter's 426 kanji:** all are in KanjiVG (394 split into parts) and in KANJIDIC2 with an English meaning.
**41 are missing from the Chinese table** (両伝値働気蔵匂渇図塩壊売姉広弾臓悪晩歩歯氷汚舎窓単絵緑転薬覚観験読軽遅隣顔駅髪鶏黒), so
the card cannot simply reuse it. Their 824 parts (334 distinct) have a KANJIDIC2 meaning for 806; the 18 without are shapes such
as ⺍ and 𠂉 that are no character.

**Twenty kanji:**

| Kanji | Readings | Meaning | Parts (KanjiVG) |
| --- | --- | --- | --- |
| 気 | キ・ケ・いき・き | spirit; mind; air; atmosphere; mood | 气 1–4 · spirit; steam radical (no. 84)<br>乂 5–6 · mow; cut grass; subdue |
| 広 | コウ・ひろ.い・ひろ.まる | wide; broad; spacious | 广 1–3 · dotted cliff radical (no. 53)<br>厶 4–5 · I; myself; katakana mu radical (no. 28) |
| 売 | バイ・う.る・う.れる | sell | 士 (土) 1–3 · soil; earth; ground; Turkey<br>冖 4–5 · wa-shaped crown radical (no. 14)<br>儿 (八) 6–7 · eight; eight radical (no. 12) |
| 図 | ズ・ト・え・はか.る | map; drawing; plan | 囗 1,2,7 · box; box or enclosure radical (no. 31)<br>⺍ 3–4 · —<br>乂 5–6 · mow; cut grass; subdue |
| 黒 | コク・くろ・くろ.ずむ | black | 里 1–7 · ri; village; parent's home; league<br>灬 (火) 8–11 · fire |
| 楽 | ガク・ラク・たの.しい | music; comfort; ease | 白 1–5 · white<br>冫 6–7 · ice radical (no. 15)<br>木 10–13 · tree; wood |
| 歩 | ホ・ブ・ある.く | walk; counter for steps | 止 1–4 · stop; halt<br>少 5–8 · few; little |
| 薬 | ヤク・くすり | medicine; chemical; enamel | 艹 (艸) 1–3 · grass; plants<br>楽 4–16 · music; comfort; ease |
| 駅 | エキ | station | 馬 1–10 · horse<br>尺 11–14 · shaku; Japanese foot; measure |
| 鉄 | テツ・くろがね | iron | 金 1–8 · gold<br>失 9–13 · lose; error; fault |
| 車 山 雨 木 | | | not split |
| 休 | キュウ・やす.む | rest; day off | 亻 (人) 1–2 · person<br>木 3–6 · tree; wood |
| 明 | メイ・ミョウ・あか.るい | bright; light | 日 1–4 · day; sun; Japan<br>月 5–8 · month; moon |
| 時 | ジ・とき | time; hour | 日 1–4 · day; sun; Japan<br>寺 5–10 · Buddhist temple |
| 間 | カン・ケン・あいだ・ま | interval; space | 門 1–8 · gate<br>日 9–12 · day; sun; Japan |
| 新 | シン・あたら.しい | new | 立 1–5 · stand up<br>木 6–9 · tree; wood<br>斤 10–13 · axe |
| 校 | コウ・キョウ | exam; school | 木 1–4 · tree; wood<br>交 5–10 · mingle; mixing |

**What reads well.** Kanji shared with Chinese split cleanly, pictures (車 山 雨 木) are not cut, and the strokes of each part are
the Write sheet's, so a part can be lit as on the Chinese card.

**What reads wrong:**

1. **Radical names in the meanings** ("dotted cliff radical (no. 53)") and stray senses: 土 "Turkey", 米 "USA", 日 "Japan", 亜 "Asia".
   Both are mechanical to clean.
2. **The parts of Japanese simplified forms mislead.** The 41 kanji the Chinese table lacks are mostly shinjitai, whose parts are
   shapes, not meanings: 売's top is "soil" (it was 出 in 賣), 気's and 図's 乂 "mow" (it was 米 and 啚), 広's and 窓's 厶 "myself",
   黒's 里 "village", 楽's 冫 "ice", 歩's 少 "few", 両 is one, a box and a mountain, 舎 a person over "good luck", 転 and 伝 a car and
   a person who "say". About half of the 41 are like this, and they are the very kanji the plan wanted the card for. It is the
   problem the Chinese card solved for simplified characters by taking roles only from Wiktionary's origins.
3. **No part says which carries the meaning and which the sound.** KanjiVG marks a sound part (`kvg:phon`), which is the Chinese
   sound, but Japanese on'yomi came from Chinese. **Of the 234 starter kanji with one, 105 share an on'yomi with it**: 時 ジ from 寺
   ジ, 校 コウ from 交, 飯 ハン from 反, 議 ギ from 義. The other 129 do not (待 タイ from 寺 ジ, 店 テン from 占 セン), and the
   rule would mark nothing there. So a sound role can be shown truthfully for Japanese where the on'yomi agree, which the plan
   had ruled out.

## Decided

The owner chose, on these results, to build the card with:

- **Meanings cleaned**: radical names, country abbreviations, units and counters left out (`build_kanji.senses`).
- **A sound part where the on'yomi agree**, and the meaning in the other part of a two-part kanji. 611 of the table's kanji have one.
- **Simplified forms whole.** Wiktionary names a shinjitai and its old form in one template (`{{ja-kanji forms|売|賣}}`): 338 of the
  Jōyō and Jinmeiyō kanji. A Chinese section on the same page does not count, since it may describe another history of the same
  shape (the Chinese 鉄 is 金 with 失 for the sound; in Japan 失 replaced 戴). Showing all 338 whole would also hide parts that are
  true, where only a stroke changed (渇 from 渴, 晩 from 晚), so a shinjitai is still cut where its own Japanese origin names its parts
  (5: 臓 囲 奨 畳 増) or where every part is one of the old form's in the Chinese table: **57 cut, 281 whole** (売 気 図 広 読 薬 駅 間).

The table: 3,267 rows, 2,377 of them split, 286 KB. A part KanjiVG names by a glyph code (`CDP-8BC4` in 原) is left unnamed.

