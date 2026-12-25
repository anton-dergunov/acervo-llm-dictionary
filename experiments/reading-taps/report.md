# Reading taps, scored

Written by `score.py`.

## What a tap selects, before the hit-test fix

| Browser  | Language | exact | part | wider | across | neighbour | nothing | wrong but held |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| chromium | zh | 67% | 7% | 5% | 1% | 20% | 0% | 5% |
| chromium | ja | 35% | 40% | 0% | 0% | 0% | 25% | 2% |
| webkit | zh | 67% | 7% | 5% | 1% | 20% | 0% | 5% |
| webkit | ja | 35% | 40% | 0% | 0% | 1% | 24% | 2% |

## What a tap selects, after it

| Browser  | Language | exact | part | wider | across | neighbour | nothing | wrong but held |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| chromium | zh | 84% | 10% | 6% | 1% | 0% | 0% | 1% |
| chromium | ja | 45% | 55% | 0% | 0% | 0% | 0% | 3% |
| webkit | zh | 84% | 10% | 6% | 1% | 0% | 0% | 1% |
| webkit | ja | 45% | 55% | 0% | 0% | 0% | 0% | 3% |

## The look-up's word: `shipped`

| Browser | Language | Sentences | taps | right | verbatim | median s |
| --- | --- | --- | --- | --- | --- | --- |
| chromium | zh | tune | 59 of 59 | 57 (97%) | 100% | 0.73 |
| chromium | zh | judge | 59 of 59 | 56 (95%) | 97% | 0.75 |
| chromium | zh | all | 118 of 118 | 113 (96%) | 98% | 0.74 |
| chromium | ja | tune | 59 of 59 | 54 (92%) | 100% | 0.81 |
| chromium | ja | judge | 58 of 58 | 51 (88%) | 98% | 0.81 |
| chromium | ja | all | 117 of 117 | 105 (90%) | 99% | 0.81 |
| webkit | zh | tune | 59 of 59 | 57 (97%) | 100% | 0.73 |
| webkit | zh | judge | 59 of 59 | 56 (95%) | 97% | 0.75 |
| webkit | zh | all | 118 of 118 | 113 (96%) | 98% | 0.74 |
| webkit | ja | tune | 59 of 59 | 54 (92%) | 100% | 0.81 |
| webkit | ja | judge | 58 of 58 | 51 (88%) | 98% | 0.81 |
| webkit | ja | all | 117 of 117 | 105 (90%) | 99% | 0.81 |

Misses (17):

- zh11-3 `后羿得到了长生不老*药*，他不想离开他的妻子。` → **药** (medicine, elixir, pill); wanted 长生不老药
- zh25-4 `天气冷了，我穿了*一件*厚毛衣。` → **一件** (one piece (measure word)); wanted 件
- zh14-5 `嫦娥因为太想念她的丈夫，停在了离地球*最近*的月亮上。` → **最近** (closest); wanted 近
- zh32-4 `这家餐厅的厨师*很有*名。` → **很有名** (very famous); wanted 有名
- zh34-2 `请借给我*一支*笔。` → **一支** (a (measure word for pens)); wanted 支
- ja03-3 `太郎は若い女性たちと*楽*しく過ごしました。` → **楽しむ** (to enjoy oneself); wanted 楽しい
- ja11-2 `亀は感謝し*て*、太郎を背中に乗せて海の中の竜宮城へ連れて行きました。` → **て** (conjunctive particle showing action sequence); wanted 感謝する
- ja13-3 `ある日、太郎は砂浜でいじめられ*てい*た亀を助けました。` → **ている** (indicates an ongoing or continuous action); wanted いじめる
- ja25-3 `手伝ってくれて、ありがとうござい*ます*。` → **ます** (polite auxiliary verb); wanted ありがとうございます
- ja33-4 `今日は暑いから、窓を開けま*しょう*。` → **ましょう** (let's (do something)); wanted 開ける
- ja02-6 `そのとき、テーブルの下から、しわくちゃのシャツを着*た*男の人がはい出してきました。` → **た** (past tense auxiliary verb); wanted 着る
- ja12-4 `田中さんは、ある結婚式の招待状を受け取り*ま*した。` → **もらう** (polite past tense suffix); wanted 受け取る
- ja14-1 `何*百年*もの月日が流れていたのです。` → **百年** (hundred years); wanted 何百年
- ja14-2 `何百年もの*月*日が流れていたのです。` → **年月** (months and years, passage of time); wanted 月日
- ja20-5 `結婚式に寝坊した新郎本人が、自分の犬を代わり*に*座らせて、そこに隠れていたのです。` → **わりに** (in place of); wanted 代わりに
- ja20-6 `結婚式に寝坊した新郎本人が、自分の犬を代わりに座らせ*て*、そこに隠れていたのです。` → **て** (te-form connecting action); wanted 座らせる
- ja32-2 `新しい機械の*試験*を行う。` → **試験を行う** (to conduct a test); wanted 試験

## The look-up's word: `shipped-again`

| Browser | Language | Sentences | taps | right | verbatim | median s |
| --- | --- | --- | --- | --- | --- | --- |
| chromium | zh | tune | 59 of 59 | 57 (97%) | 98% | 0.75 |
| chromium | zh | judge | 59 of 59 | 56 (95%) | 98% | 0.74 |
| chromium | zh | all | 118 of 118 | 113 (96%) | 98% | 0.74 |
| chromium | ja | tune | 59 of 59 | 54 (92%) | 100% | 0.85 |
| chromium | ja | judge | 58 of 58 | 52 (90%) | 98% | 0.74 |
| chromium | ja | all | 117 of 117 | 106 (91%) | 99% | 0.78 |
| webkit | zh | tune | 59 of 59 | 57 (97%) | 98% | 0.75 |
| webkit | zh | judge | 59 of 59 | 56 (95%) | 98% | 0.74 |
| webkit | zh | all | 118 of 118 | 113 (96%) | 98% | 0.74 |
| webkit | ja | tune | 59 of 59 | 54 (92%) | 100% | 0.85 |
| webkit | ja | judge | 58 of 58 | 52 (90%) | 98% | 0.74 |
| webkit | ja | all | 117 of 117 | 106 (91%) | 99% | 0.78 |

Misses (16):

- zh11-3 `后羿得到了长生不老*药*，他不想离开他的妻子。` → **药** (medicine, potion, pill); wanted 长生不老药
- zh25-4 `天气冷了，我穿了*一件*厚毛衣。` → **一件** (one piece (measure word)); wanted 件
- zh14-5 `嫦娥因为太想念她的丈夫，停在了离地球*最近*的月亮上。` → **最近** (closest); wanted 近
- zh32-4 `这家餐厅的厨师*很有*名。` → **很有名** (very famous); wanted 有名
- zh34-2 `请借给我*一支*笔。` → **一支** (one (for pens/sticks)); wanted 支
- ja03-3 `太郎は若い女性たちと*楽*しく過ごしました。` → **楽しむ** (to enjoy oneself); wanted 楽しい
- ja11-2 `亀は感謝し*て*、太郎を背中に乗せて海の中の竜宮城へ連れて行きました。` → **て** (conjunctive particle showing sequence or cause); wanted 感謝する
- ja13-3 `ある日、太郎は砂浜でいじめられ*てい*た亀を助けました。` → **ている** (indicates an ongoing or continuous state); wanted いじめる
- ja25-3 `手伝ってくれて、ありがとうござい*ます*。` → **ます** (polite auxiliary verb suffix); wanted ありがとうございます
- ja33-4 `今日は暑いから、窓を開けま*しょう*。` → **~ましょう** (let's (do something)); wanted 開ける
- ja02-6 `そのとき、テーブルの下から、しわくちゃのシャツを着*た*男の人がはい出してきました。` → **た** (past tense auxiliary verb); wanted 着る
- ja12-4 `田中さんは、ある結婚式の招待状を受け取り*ま*した。` → **もらう** (to receive); wanted 受け取る
- ja14-1 `何*百年*もの月日が流れていたのです。` → **百年** (one hundred years); wanted 何百年
- ja14-2 `何百年もの*月*日が流れていたのです。` → **年月** (months and years, time); wanted 月日
- ja20-5 `結婚式に寝坊した新郎本人が、自分の犬を代わり*に*座らせて、そこに隠れていたのです。` → **わりに** (instead of); wanted 代わりに
- ja32-2 `新しい機械の*試験*を行う。` → **試験を行う** (to conduct a test); wanted 試験

## The look-up's word: `pieces`

| Browser | Language | Sentences | taps | right | verbatim | median s |
| --- | --- | --- | --- | --- | --- | --- |
| chromium | zh | tune | 59 of 59 | 57 (97%) | 98% | 0.73 |
| chromium | zh | judge | 59 of 59 | 57 (97%) | 100% | 0.74 |
| chromium | zh | all | 118 of 118 | 114 (97%) | 99% | 0.74 |
| chromium | ja | tune | 59 of 59 | 50 (85%) | 97% | 0.78 |
| chromium | ja | judge | 58 of 58 | 51 (88%) | 98% | 0.73 |
| chromium | ja | all | 117 of 117 | 101 (86%) | 97% | 0.77 |
| webkit | zh | tune | 59 of 59 | 57 (97%) | 98% | 0.73 |
| webkit | zh | judge | 59 of 59 | 57 (97%) | 100% | 0.74 |
| webkit | zh | all | 118 of 118 | 114 (97%) | 99% | 0.74 |
| webkit | ja | tune | 59 of 59 | 50 (85%) | 97% | 0.78 |
| webkit | ja | judge | 58 of 58 | 51 (88%) | 98% | 0.73 |
| webkit | ja | all | 117 of 117 | 101 (86%) | 97% | 0.77 |

Misses (20):

- zh23-1 `我*得了*重感冒，必须在家休息。` → **得重感冒** (to catch a bad cold); wanted 得
- zh25-4 `天气冷了，我穿了*一件*厚毛衣。` → **一件** (one piece of); wanted 件
- zh14-5 `嫦娥因为太想念她的丈夫，停在了离地球*最近*的月亮上。` → **最近** (closest); wanted 近
- zh32-4 `这家餐厅的厨师*很有*名。` → **很有名** (very famous); wanted 有名
- ja03-3 `太郎は若い女性たちと*楽*しく過ごしました。` → **楽しむ** (to enjoy oneself); wanted 楽しい
- ja03-4 `太郎は若い女性たちと楽しく過ごしま*した*。` → **食べる** (to spend time); wanted 過ごす
- ja07-1 `悲*しく*なった太郎は、禁じられた箱を開けました。` → **悲しむ** (to become sad); wanted 悲しい
- ja11-2 `亀は感謝し*て*、太郎を背中に乗せて海の中の竜宮城へ連れて行きました。` → **連れて行く** (to take someone along); wanted 感謝する
- ja13-3 `ある日、太郎は砂浜でいじめられ*てい*た亀を助けました。` → **助ける** (to rescue or save); wanted いじめる
- ja13-4 `ある日、太郎は砂浜でいじめられていた*亀*を助けました。` → **助ける** (to save); wanted 亀
- ja25-2 `手伝ってく*れ*て、ありがとうございます。` → **手伝う** (to help); wanted くれる
- ja25-3 `手伝ってくれて、ありがとうござい*ます*。` → **手伝う** (to help); wanted ありがとうございます
- ja37-2 `昨夜は*映画*を見ました。` → **見る** (to watch a movie); wanted 映画
- ja02-6 `そのとき、テーブルの下から、しわくちゃのシャツを着*た*男の人がはい出してきました。` → **食べる** (wearing); wanted 着る
- ja04-3 `仲間を呼ぶため*に*、巣に戻ります。` → **に** (in order to); wanted ために
- ja12-4 `田中さんは、ある結婚式の招待状を受け取り*ま*した。` → **食べる** (received); wanted 受け取る
- ja14-1 `何*百年*もの月日が流れていたのです。` → **百年** (hundred years); wanted 何百年
- ja16-6 `披露宴の準備が整うと、会場の中央に巨大なケーキが運ば*れ*ました。` → **～れる** (passive or polite auxiliary suffix); wanted 運ぶ
- ja20-6 `結婚式に寝坊した新郎本人が、自分の犬を代わりに座らせ*て*、そこに隠れていたのです。` → **代わりにする** (to have sit in place of); wanted 座らせる
- ja40-4 `塩を少し入れて*くだ*さい。` → **下ださい** (please (do something)); wanted ください

## The look-up's word: `attached`

| Browser | Language | Sentences | taps | right | verbatim | median s |
| --- | --- | --- | --- | --- | --- | --- |
| chromium | zh | tune | 59 of 59 | 58 (98%) | 98% | 0.75 |
| chromium | zh | judge | 59 of 59 | 56 (95%) | 97% | 0.75 |
| chromium | zh | all | 118 of 118 | 114 (97%) | 97% | 0.75 |
| chromium | ja | tune | 59 of 59 | 56 (95%) | 93% | 0.79 |
| chromium | ja | judge | 58 of 58 | 52 (90%) | 97% | 0.75 |
| chromium | ja | all | 117 of 117 | 108 (92%) | 95% | 0.77 |
| webkit | zh | tune | 59 of 59 | 58 (98%) | 98% | 0.75 |
| webkit | zh | judge | 59 of 59 | 56 (95%) | 97% | 0.75 |
| webkit | zh | all | 118 of 118 | 114 (97%) | 97% | 0.75 |
| webkit | ja | tune | 59 of 59 | 56 (95%) | 93% | 0.79 |
| webkit | ja | judge | 58 of 58 | 52 (90%) | 97% | 0.75 |
| webkit | ja | all | 117 of 117 | 108 (92%) | 95% | 0.77 |

Misses (13):

- zh25-4 `天气冷了，我穿了*一件*厚毛衣。` → **一件** (one (piece of clothing)); wanted 件
- zh14-5 `嫦娥因为太想念她的丈夫，停在了离地球*最近*的月亮上。` → **最近** (closest); wanted 近
- zh32-4 `这家餐厅的厨师*很有*名。` → **很有名** (very famous); wanted 有名
- zh34-2 `请借给我*一支*笔。` → **一支** (one (for pens/sticks)); wanted 支
- ja03-3 `太郎は若い女性たちと*楽*しく過ごしました。` → **楽しむ** (to enjoy oneself); wanted 楽しい
- ja13-3 `ある日、太郎は砂浜でいじめられ*てい*た亀を助けました。` → **ている** (be in the process of (progressive)); wanted いじめる
- ja35-3 `友達が家に遊び*に*来る。` → **来る** (to come over to visit); wanted 遊ぶ
- ja02-6 `そのとき、テーブルの下から、しわくちゃのシャツを着*た*男の人がはい出してきました。` → **はい出す** (to crawl out); wanted 着る
- ja04-3 `仲間を呼ぶため*に*、巣に戻ります。` → **呼ぶ** (to call); wanted ために
- ja20-6 `結婚式に寝坊した新郎本人が、自分の犬を代わりに座らせ*て*、そこに隠れていたのです。` → **寝坊する** (to oversleep); wanted 座らせる
- ja30-2 `犬が地面の*匂い*を嗅いでいる。` → **匂う** (scent or smell); wanted 匂い
- ja32-2 `新しい機械の*試験*を行う。` → **試験を行う** (to conduct a test); wanted 試験
- ja40-4 `塩を少し入れて*くだ*さい。` → **入れる** (to add); wanted ください

## The look-up's word: `attached-again`

| Browser | Language | Sentences | taps | right | verbatim | median s |
| --- | --- | --- | --- | --- | --- | --- |
| chromium | zh | tune | 59 of 59 | 58 (98%) | 98% | 0.73 |
| chromium | zh | judge | 59 of 59 | 56 (95%) | 98% | 0.72 |
| chromium | zh | all | 118 of 118 | 114 (97%) | 98% | 0.73 |
| chromium | ja | tune | 59 of 59 | 55 (93%) | 97% | 0.77 |
| chromium | ja | judge | 58 of 58 | 52 (90%) | 98% | 0.73 |
| chromium | ja | all | 117 of 117 | 107 (91%) | 97% | 0.75 |
| webkit | zh | tune | 59 of 59 | 58 (98%) | 98% | 0.73 |
| webkit | zh | judge | 59 of 59 | 56 (95%) | 98% | 0.72 |
| webkit | zh | all | 118 of 118 | 114 (97%) | 98% | 0.73 |
| webkit | ja | tune | 59 of 59 | 55 (93%) | 97% | 0.77 |
| webkit | ja | judge | 58 of 58 | 52 (90%) | 98% | 0.73 |
| webkit | ja | all | 117 of 117 | 107 (91%) | 97% | 0.75 |

Misses (14):

- zh25-4 `天气冷了，我穿了*一件*厚毛衣。` → **一件** (one (piece of clothing)); wanted 件
- zh14-5 `嫦娥因为太想念她的丈夫，停在了离地球*最近*的月亮上。` → **最近** (closest); wanted 近
- zh32-4 `这家餐厅的厨师*很有*名。` → **很有名** (very famous); wanted 有名
- zh34-2 `请借给我*一支*笔。` → **一支** (one (for pens/sticks)); wanted 支
- ja03-3 `太郎は若い女性たちと*楽*しく過ごしました。` → **楽しむ** (to enjoy oneself); wanted 楽しい
- ja13-3 `ある日、太郎は砂浜でいじめられ*てい*た亀を助けました。` → **生きる** (was (doing something)); wanted いじめる
- ja25-2 `手伝ってく*れ*て、ありがとうございます。` → **手伝う** (to help); wanted くれる
- ja35-3 `友達が家に遊び*に*来る。` → **来る** (to come); wanted 遊ぶ
- ja02-6 `そのとき、テーブルの下から、しわくちゃのシャツを着*た*男の人がはい出してきました。` → **はい出す** (to crawl out); wanted 着る
- ja04-3 `仲間を呼ぶため*に*、巣に戻ります。` → **呼ぶ** (in order to); wanted ために
- ja20-6 `結婚式に寝坊した新郎本人が、自分の犬を代わりに座らせ*て*、そこに隠れていたのです。` → **寝坊する** (to oversleep); wanted 座らせる
- ja30-2 `犬が地面の*匂い*を嗅いでいる。` → **匂う** (scent or smell); wanted 匂い
- ja32-2 `新しい機械の*試験*を行う。` → **試験を行う** (to conduct a test); wanted 試験
- ja40-4 `塩を少し入れて*くだ*さい。` → **入れる** (to put in); wanted ください

## The look-up's word: `edges`

| Browser | Language | Sentences | taps | right | verbatim | median s |
| --- | --- | --- | --- | --- | --- | --- |
| chromium | zh | tune | 59 of 59 | 58 (98%) | 93% | 0.75 |
| chromium | zh | all | 59 of 118 | 58 (98%) | 93% | 0.75 |
| chromium | ja | tune | 59 of 59 | 57 (97%) | 93% | 0.82 |
| chromium | ja | all | 59 of 117 | 57 (97%) | 93% | 0.82 |
| webkit | zh | tune | 59 of 59 | 58 (98%) | 93% | 0.75 |
| webkit | zh | all | 59 of 118 | 58 (98%) | 93% | 0.75 |
| webkit | ja | tune | 59 of 59 | 57 (97%) | 93% | 0.82 |
| webkit | ja | all | 59 of 117 | 57 (97%) | 93% | 0.82 |

Misses (3):

- zh25-4 `天气冷了，我穿了*一件*厚毛衣。` → **一件** (one (measure word for clothing)); wanted 件
- ja13-3 `ある日、太郎は砂浜でいじめられ*てい*た亀を助けました。` → **ている** (was being (doing)); wanted いじめる
- ja23-2 `遠くに*光*が見えた。` → **光る** (light); wanted 光
