# Articles · reading a word, and editing it as a document

An article is one word as the owner reads it: the headword, its senses with their definitions and
glosses, the examples and the sentences the owner met it in, pictures, clips and recordings. It is
read in the article view and edited as a YAML document. The view models are `web/src/selectors.ts`,
the document is `web/src/yaml.ts`, the editor is `YamlPane.tsx`, and the one writer is
`repository.saveArticle`. Asking a model about an article is [`article-chat.md`](article-chat.md).

---

## One view model, two feeders, one renderer

`LexemeArticle.tsx` renders an `Article`, and there are exactly two ways to make one:

- **`articleFor(graph, lexemeId)`** assembles a stored word from the replica.
- **`articleFromDraft(graph, draft)`** assembles an unsaved proposal from a parsed document — a
  capture's draft, or a draft under edit.

So a generated entry is reviewed in the same component a stored one is read in, and approving a
proposal means reading the entry you are about to get. What `articleFromDraft` returns is
**render-only**: its placeholder ids are deliberately not valid record ids, so it can never be saved by
mistake. **Do not render an article by round-tripping stored records through YAML text**: the
projection is for editing and serialising, not for display.

**A card says a noun's gender only where its article does not**: `l'heure` and `el agua` are feminine. Any other article shows it, and the
page always says it.

**Two ways to read it.** *Page* is the whole article in one column; *Cards* is one sense at a time in
the same deck a story is read in. Which one an article opens in is a per-device preference — `auto` is
Cards on a touch screen, where a word is glanced at, and Page where there is a pointer — and the switch
above an article changes it for that sitting only. After a save the word opens in Page, because that is
where the reserved slots keep the layout still while clips and pictures arrive
([`../architecture/jobs.md`](../architecture/jobs.md), "What the interface shows").

## Readings

What a language's spelling hides — a tone, a stress, how a kanji is said — is drawn on the word itself, in the
notation that language's own dictionaries use. `Reading.tsx` is the one renderer, and three rules hold for
every language:

- **What is drawn on a headword is generated content**, from a `data-*` attribute, so the heading's text is
  still exactly the headword: that is what a selection reads aloud, a tap looks up and a copy takes. A stored
  headword is never changed to carry a mark, because dictionaries, search, clips and voices match on it.
- **When it cannot be sure, it draws the word plainly.** A guess would teach a mistake.
- **What needs height is drawn on the word page only**: contours, syllables, furigana and pitch accents. A card and a list row
  show the reading as a line. A stress mark takes no room, so it is drawn on all three and in a dictionary entry.

**A reading is stored only where nothing else says it**: Mandarin, Cantonese and Japanese. For Arabic, Persian,
Hebrew, Korean, Thai and Hindi it is worked out from the word each time it is drawn (`computedReading.ts`; "Worked out
from the word" below), as Russian stress is. A Japanese pitch accent is neither: it is looked up.

### Mandarin

A word's `reading` is shown as a learner reads it, never as it happens to be stored. For Mandarin
(`isMandarin`: every `zh` tag but Cantonese) the reading is parsed into syllables with tones by
`web/src/pinyin.ts`, which accepts numbered Pinyin (`tu2 shu1 guan3`, CC-CEDICT's `r5` for 儿),
tone-marked Pinyin, and marked syllables run together (`túshūguǎn`, cut against the syllable table,
one mark per syllable). So a reading typed with digits needs no conversion, and none is stored.

- **On the page**, each character of the headword stands over its own syllable, with its tone's pitch
  contour above it: Chao's values on a five-level scale (55 level, 35 rising, 214 dipping, 51 falling).
  The neutral tone has no contour of its own, so it is a dot at the height the tone before it leaves
  the voice: half-low after the 1st, mid after the 2nd, half-high after the 3rd, low after the 4th. The syllable and the contour are generated content from `data-reading`
  and the tone class, so the heading's text is still exactly the headword: a selection of it reads
  the characters aloud, and the separate reading line is not drawn. A syllable with erhua takes the
  儿 after it as one column.
- **When the syllables and characters do not pair** — a Latin letter in the word (卡拉OK), a count that
  differs — the headword is drawn as usual and the reading as one line underneath. A column that
  guessed would teach a wrong tone.
- **Everywhere a reading is a line** (the fallback, a card, a list row) each syllable is tone-marked and
  coloured by its tone. The colours follow the convention Pleco and MDBG made familiar (1 red, 2
  orange, 3 green, 4 blue, neutral grey), as the `--tone-*` tokens, at 4.5:1 or better in both themes.
  The page's columns colour the characters too, but a row's characters stay ink.
- **Tones are citation tones**, as a dictionary prints them: 一 is `yī` and 不 is `bù` wherever they
  stand, and third-tone sandhi is not drawn.
- **A Mandarin `ipa` is derived from the reading, never asked of a model.** Pinyin is phonemic, so
  compose cuts the reading into syllables (`acervo/pinyin.py`, the Python twin of `pinyinSyllables`,
  both held to `web/src/testFixtures/pinyinSyllableVectors.json`) and writes each one's broad IPA from
  a table (`acervo/mandarin_ipa.py`). A transcription is then as right as the reading and always in
  one notation, and the prompt asks for `null`. The values are Wikipedia's "Standard Chinese
  phonology" and "Erhua" articles, written like this:
  - Syllables are separated by spaces, and each ends in its tone's Chao letters: 1 `˥`, 2 `˧˥`,
    3 `˨˩˦`, 4 `˥˩`, neutral unmarked. `豆腐` `dòu fu` is `/tou̯˥˩ fu/`, `东西` `dōng xi` is
    `/tʊŋ˥ ɕi/`. The tones are citation tones, like the reading's: no sandhi (`nǐ hǎo` is
    `/ni˨˩˦ xau̯˨˩˦/`).
  - A non-syllabic vowel is marked with `̯`: `ai̯`, `i̯a`, `u̯o`, `y̯ɛn`. There are no tie bars
    (`tɕ`, `ʈʂ`, `ts`).
  - The apical vowels are `ɻ̩` after zh ch sh r and `ɹ̩` after z c s (`shì` `/ʂɻ̩˥˩/`, `sī` `/sɹ̩˥/`).
  - Erhua drops a coda `i̯` or `n` (`diǎnr` `/ti̯ɐ˞˨˩˦/`). It nasalises the vowel of a dropped `ŋ`
    (`kòngr` `/kʰʊ̃˞˥˩/`), and turns a high or apical vowel into `ɚ` (`shìr` `/ʂɚ˥˩/`, `jīr`
    `/tɕi̯ɚ˥/`). It marks any other vowel rhotic with `˞` (`huār` `/xu̯a˞˥/`).

  A reading that does not cut into syllables leaves `ipa` empty rather than guessed, and
  `admin log --failed` shows the word and its reading. Derivation happens on the compose path only.
  An `ipa` typed in the editor or changed in chat is saved as written, and words composed earlier
  keep theirs.
- **Search** reads a Mandarin reading in every way it is typed. `tushu`, `tú shū` and `tu2 shu1` all
  find 图书馆.
- **Outside the interface** the reading leaves tone-marked too: the Obsidian mirror, and Anki's
  `Reading` field through `acervo/pinyin.py`, the Python twin of the numbered-to-marked step. The two
  are held to one case file, `web/src/testFixtures/pinyinVectors.json`.

**Beside a Mandarin or Japanese headword's listen button is Write** — a brush, on the page and on a card — which
opens the sheet for practising the word's characters stroke by stroke
([`writing.md`](writing.md)). It sits beside the heading, never inside it, for the reason the columns
are generated content: the heading's text is the word.

#### The character card

**A tap on a character of a Mandarin headword, or on a kanji of a Japanese one, opens its card** (`web/src/characters/`): what it is
made of, and the owner's own words with it. A dictionary explains any character; only Acervo can explain it through the words somebody chose. It opens where the
IPA guide does (`WordPanel.tsx`): under the word, or as a sheet on a phone. A dotted underline says a character can be tapped, and a
button that only the keyboard and a screen reader meet opens it without a pointer. On a phone's Cards the word is the toolbar's
title, so the card is on Page there, as Write is.

- **Each part has its reading, its meaning and, where known, its role**: 妈 is 女 for the meaning beside 马 *mǎ* for the sound.
- **A part is drawn from the character's own strokes**, lit among the rest, never as a letter: Android's fonts lack parts such as ⺼ and ⺮.
  The strokes are the Write sheet's, already on the device. Before they arrive the parts are letters.
- **Your words with it** are the vocabulary's others, without those set aside. Each opens its article, except from a proposal, which
  leaving would lose. **Write** opens the sheet on that character.
- **The parts are Make Me a Hanzi's; the roles are Wiktionary's where it has them.** A role goes only to a part still visible in the
  character. A part that simplification put in the sound's place has one only if it rhymes with the character (中 in 钟, not 力 in 边).
  Of 100 common characters read against their origins, 96 were right
  ([`experiments/character-parts/`](../../experiments/character-parts/README.md)).
- **Where the sources do not support a role, the part is shown without one**, and a picture such as 车 is not cut up: it would be a seven and a
  ten. Make Me a Hanzi's hints about origins are left out, because many are folk stories.
- **The meanings are in English**, as the source is, whatever the vocabulary's glosses are.
- **Not for Cantonese**, whose readings the table does not have.

**A kanji has a table of its own** (`kanji.json`), since the Chinese one has Pinyin, numbers the strokes in Chinese order and lacks
Japanese forms such as 気, 広 and 売: 41 of the Japanese starter's 426 kanji. Read for twenty kanji and the starter's before it was built
([`experiments/kanji-parts/`](../../experiments/kanji-parts/README.md)).

- **The parts are KanjiVG's**, the release the Write sheet's strokes come from, so a part lights the strokes the sheet draws. A
  variant is named as the character it stands for (亻 as 人).
- **The readings and meanings are KANJIDIC2's**: two on'yomi and two kun'yomi, and English senses without radical names, country
  abbreviations (米 "USA") or counters. Its licence asks for the credit in Settings ▸ About.
- **A part is the sound only where it shares an on'yomi with the kanji**: 寺 ジ in 時 ジ, not in 待 タイ. KanjiVG marks the part that
  gave the Chinese sound, and on'yomi came from Chinese, so where the two agree the part still says how the kanji is read; it holds
  for 105 of the 234 starter kanji KanjiVG marks one in. In a kanji of two parts the other then has the meaning.
- **A Japanese simplified form is shown whole, with the form it came from** (売, simplified from 賣): its parts are often shapes,
  not meanings, and read as they look they teach something false (売's top would be "soil", 気's 乂 "mow"). Wiktionary names the
  pair. It is cut where its own Japanese origin names its parts (臓 is 肉 with 蔵), or where every part is one of the old form's
  (渇 is 氵 and 曷, as 渴 is). A kanji Wiktionary calls a picture (車) is not cut either.
- **The reading it has in this word** is shown where the furigana gives it that kanji alone (食 た in 食べる); 学生 is がくせい as a
  whole, so 学 shows its readings from the table. 々 has no card: it repeats the kanji before it.

#### Measure words

**A Mandarin noun shows the measure words it takes** (书 `本 běn`), after the part of speech on the page and after the reading on a card. A measure word is
to a Chinese noun what gender is to a Spanish one.

- **Looked up in CC-CEDICT, never asked of a model**, so it reached every word already saved and is not a field of the word. Up to three are
  shown, in the script of the headword; a noun it has none for shows nothing.
- **A tap on them says what each one counts**, since they are not interchangeable: for 书, 本 is a copy, 册 a volume and 部 a whole work. The
  panel opens where the character card does, one of the two at a time, and each row shows the word in use (一本书).
- **The explanations are written by hand** (`measureNotes.ts`), one for each of the measure words in the table and the same whatever the noun,
  in English. They were checked against CC-CEDICT's own definitions, not by a teacher. A test names any that a newer table adds.
- **All are shown beside the noun, not a main one**: CC-CEDICT does not say that its first is the usual one.
- **Matched on the reading too**, a neutral tone matching any, and for nouns only: 画 saved as a verb takes none.
- **Nothing moves when it appears.** The table is read before the first frame, and a word is drawn with it or without it until it is next
  opened.

**The tables ship in the web build**, precached and loaded when needed, so they need no route and no store on the device. Each is written by the
script beside it. CC-CEDICT's and KANJIDIC2's addresses always serve their newest release, so what is committed is the extracted table, with its date.

### Cantonese

**A Cantonese reading is Jyutping**, the romanisation Cantonese dictionaries and courses use, which writes
a syllable's tone as a digit from 1 to 6 after it (`學生` `hok6 saang1`).

- **On the page each character stands over its syllable**, as in Mandarin, with its tone's contour above it on the
  same five levels: 55, 35, 33, 21, 13 and 22. Jyutping has one syllable for each character, so pairing is a
  count. There are no colours: six are too many to remember, and three of the tones are level, so the height of
  the line is what tells them apart. The syllable keeps its digit (`hok6`), which settles 33 against 22 for a word
  of one character. The digit is full size there, because the shipped mono face has no raised 4, 5 or 6.
- **Everywhere else, and where the two do not pair** (卡拉OK), **it is one line, with each tone number small and
  raised** (`jyutping.ts`, `Reading.tsx`). Jyutping has
  no marked form, so nothing is converted, and the line's text is still `hok6 saang1`: what is copied is
  what is stored. The digits have no line height of their own, so no text moves; under the word page's
  headword, whose characters fill their line, the reading stands 6px lower to clear them. A reading that is
  not Jyutping is shown as written.
- **Search** finds it without its tones, spaced or run together: `hok saang` and `hoksaang` both find 學生.
- **Only Jyutping is kept.** `acervo/jyutping.py` cuts a reading into an initial, a final and a tone, and
  one that will not cut is dropped: Mandarin's Pinyin, with marks or digits, Yale, a syllable with no tone.
  The next model is then asked, and when none writes Jyutping the word is saved without a reading
  ([`capture.md`](capture.md), "Compose's checks").
- **A changed tone is written as it is said** (`電話` `din6 waa2`, never the character's own `waa6`), which is
  how dictionaries print it and what a learner has to say.
- **Its `ipa` is derived from the reading**, as Mandarin's is, by the table in `acervo/cantonese_ipa.py`.
  The values are the ones Wiktionary gives Cantonese syllables, in the Mandarin table's notation: 794 of
  the 795 compared are the same, and the last is `ŋ̩`, which Wiktionary marks above the letter. Vowel length
  is written because it separates words (三 `/saːm˥/`, 心 `/sɐm˥/`), and final stops are unreleased (`k̚`). The
  tones are 1 `˥`, 2 `˧˥`, 3 `˧`, 4 `˨˩`, 5 `˩˧`, 6 `˨`. With no reading there is no `ipa`, and
  `admin log --failed` names the word.

### Japanese

**On the page the reading is furigana**: hiragana set small over the kanji, with the word's own kana left bare
(`furigana.ts`). The word's kana are matched against the reading, katakana compared as hiragana, and what is left
between them belongs to the kanji: 食べ物 with たべもの is 食 た, べ, 物 もの.

- **One piece for each run of kanji, not for each kanji.** Splitting 学生 into がく and せい needs a dictionary of kanji
  readings, and a word like 今日 (きょう) cannot be split at all.
- **More than one possible split, or none, means the line** under the word. All 405 starter words with a reading
  split in exactly one way.
- **It is a column, not `<ruby>`**: Safari and Chrome leave different gaps over a ruby's kanji.

**The pitch accent is a line over the high morae, with a step down where the voice falls** (`accent.ts`), as the NHK
accent dictionary and OJAD draw it: 箸 はし falls after は, 橋 はし after し, 端 はし not at all. It runs over the furigana, or
over the letters of a word in kana, at one height across a mixed word (食べる). When the furigana cannot be split it goes
over the reading line. A small kana belongs to the mora before it, and っ, ん and ー are morae of their own.

- **It is looked up, never asked of a model.** Models make accents up: asked in chat, one invented a number for a
  word that had none. Compose's check strips one a model writes.
- **The source is Kanjium's `accents.txt`** (124,137 words, CC BY-SA 4.0, credited in Settings ▸ About as its README
  asks), pinned in the server image like the stroke data. Where its accents come from is not stated, so they were
  checked against Wiktionary's: 25,220 of the 25,429 words both have agree, and 371 of the starter's 373
  ([`experiments/pitch-accent/`](../../experiments/pitch-accent/README.md)).
- **What is drawn is the first accent it lists** for the word with its reading. A list by part of speech gives the
  word's own, or none. A word in hiragana is mostly filed under its kanji (りんご is 林檎), so it takes the accent of the
  words said that way when they all share one: いる is 居る, 要る and 射る, and has none. A word in katakana does not, because
  what sounds like a borrowed word is another word (イラン, 要らん). A noun with する takes the noun's.
- **`POST /accents`** answers up to 200 words at once. The device asks after a pull and keeps the answers, "none"
  included, in an IndexedDB database of its own keyed by the dataset (`accentStore.ts`), so the line is there offline.
  A server built without the data answers `503 accents_unavailable`, which `admin log --failed` shows; the words are drawn plainly.
- **It is corrected in the `reading`**, with the number Japanese dictionaries print: `はし[1]` falls after the first mora,
  `[0]` never. A word in kana takes `りんご[0]`. The number wins over the looked-up accent, and deleting it goes back to that
  one. It can be typed in the YAML or told to chat ([`article-chat.md`](article-chat.md) §5.1). Every line, card and
  search leaves it out; an export, the Obsidian mirror and Anki keep the reading as written. A number larger than the
  word has morae is ignored.
- **Not stored on the word as a field**, so it reached every word already saved, and a new dataset reaches them again.

### Russian and Ukrainian

**The stressed vowel carries an acute** (молоко́), as learner dictionaries print it (`stress.ts`). The vowels
before `ˈ` in the word's `ipa` are counted, word by word in a phrase, and the same vowel of the spelling is marked.
A vowel letter with `◌̯` is a glide and is not counted.

- **It comes from the word's own transcription and not from a dictionary**, because the transcription is of the
  meaning that was saved: за́мок and замо́к are one spelling. A dictionary entry holding both is left unmarked.
- **No mark is drawn** when the counts of vowels or words differ, when a word has no `ˈ` or two, on a word of one
  vowel, and on a word with ё, which is always stressed. No other word of the 508 Russian
  starters is left without its mark.
- **A mark is as right as the transcription.** Compose's dictionary check compares sounds and not stress, so a
  transcription wrong only in its stress passes it.
- **The marked letter is drawn over the plain one**, whose ink is taken off. A mark in an element of its own would
  depend on the browser joining it to a letter outside it.

### Finding a word by how it is typed

One comparison, `finder` in `selectors.ts`, serves the word list, the loop and story lists and the map's find. It treats the
query and the text alike.

- **What ordinary writing leaves out is never compared**: Arabic's vowel marks and tatweel, Hebrew's points, and a stress
  mark on a Cyrillic letter. `سماء` finds `سَمَاء`.
- **Plain letters find the accented word**, since not every keyboard has the accents: `cafe` finds *café*, `duong` finds
  *đường*, `istanbul` finds *İstanbul*. A short table covers what is a letter of its own and not a letter with a mark (*đ*,
  *ł*, *ø*, *ß* and a few more), and Russian *ё*, which is ordinarily written *е*.
- **What matches exactly as typed comes first**, or `año` would be lost among `ano`. The chosen order holds within each part.
- **Marks come off Latin and Greek letters only.** Elsewhere a mark makes a different letter: Japanese が is not か, Cyrillic
  й is not и, and a Hindi or Thai vowel sign is a vowel.

A tapped word is matched to a word you have by the same rule: as it is spelled first, then in plain letters.

### Worked out from the word: Arabic, Persian, Hebrew, Korean, Thai and Hindi

The spelling and the `ipa` of these six already hold the reading, in a form a learner cannot read yet, so a rule
writes it out (`computedReading.ts`, and a module for each language). It is one line, on the page, a card, a list row
and a dictionary entry whose source gives none.

- **No model is asked for it.** Models wrote half a dozen romanisations, some with tone marks the language does not
  have (`experiments/compose-audit/`). A rule always writes the same one, costs nothing, and gives every word its
  reading at once, those already saved included.
- **It is not stored**, so it is not in the YAML, an export, the Obsidian mirror or Anki. A `reading` somebody types in
  the editor is stored, and is shown in its place.
- **A word the rule is not sure of has no reading**, by the rule every language here follows.
- **Search** finds the letters with their marks or without: `kitāb` and `kitab` both find كِتَاب. A `č`, `š` or `ž` is also
  found as `ch`, `sh` or `zh`.
- **The line is set in the IPA face behind the mono one** (`--mono-ipa`), which has the `ʔ`, `ḥ`, `ɔ` and tone marks Plex
  Mono lacks, and it stands lower than a Latin word's, clear of the vowels written below the letters.

How often each agrees with Wiktionary is in [`experiments/computed-readings/`](../../experiments/computed-readings/README.md),
with every difference listed.

**Arabic: Latin letters, from the vowelled headword** (`arabicReading.ts`): كِتَاب `kitāb`. The letters are Wiktionary's.

- The article's *l* becomes a sun letter as it is said (السَّلَامَة `as-salāma`), and an opening alif with no hamza is `i`
  (اسْم `ism`) unless a `u` follows, where it may be either.
- A noun in ة is said with a *t* before a noun it belongs to and without before an adjective (`ḡurfat nawm`, `ḥadīqa
  ʕāmma`). The spelling does not say which, so the `ipa` is read for that.
- **Nothing** when a vowel is not written: كتاب is `kitāb` and `kuttāb`. Nor for the few words whose long ā is never
  written (لكن, هذا), unless it is marked.

**Persian: Latin letters, from the `ipa`** (`persianReading.ts`): کتاب `ketâb`. The spelling has no short vowels, so unlike
Arabic it cannot give the reading alone. The letters are the ones Wiktionary romanises the Persian of Iran with.

- **ق, غ and خ come from the spelling** (`q`, `ġ`, `x`). The first two are one sound in Iran, and ق is said like خ before a
  consonant (وقت `vaqt`), so a transcription cannot say which it is. Wiktionary writes `ġ` for ق in half its entries, and
  its reading in a dictionary entry is shown as it gives it.
- **Nothing** when the transcription has a sound Iran's Persian has not, as Dari's has, or more or fewer of those three
  sounds than the spelling has letters.

**Hebrew: Latin letters with the stress marked, from the `ipa`** (`hebrewReading.ts`): שלום `shalóm`. Stress is marked because
it separates words, and not on a word of one vowel. ח and כ are both `kh`, one sound today.

- **Nothing** when the transcription has a sound modern Hebrew has not, as a biblical one's has.

**Both are as right as the transcription.** What compose wrote for 50 everyday words of each language was read
through these rules: with the language's dictionary installed 99 of the 100 readings were right, and without it 91, the
misses being mostly Persian vowels and Hebrew stress ([`experiments/computed-readings/`](../../experiments/computed-readings/README.md)). So
install `kaikki-fa-en` or `kaikki-he-en` before learning either.

**Korean: the word as it is said, in Hangul and brackets** (`koreanReading.ts`): 국물 [궁물], 같이 [가치]. It follows the
Standard Pronunciation, and is shown only when it differs from the spelling. It matters most here, since many Korean
words have no `ipa` for the guide to open.

- **Nothing** where a compound may add a ㄴ (담요 is [담뇨]) or ends in a part that is mostly tensed (달빛 [달삗]). Both are habits of
  the word and not of its spelling.
- **A tensed consonant the spelling does not hint at is missed**: 손가락 is said [손까락] and has no reading. So a word
  without one is not always said as it is spelled.
- A verb's ending is tensed after its own ㄴ or ㅁ (신다 [신따]), which takes the part of speech to know.
- Vowel length, which Wiktionary marks as `(ː)`, is left out.
- Of the 7,814 readings it gives over every Korean word in Wiktionary, 1.4% differ from Wiktionary's.

**Thai: Paiboon, from the `ipa`** (`thaiReading.ts`): ขอบคุณ `kɔ̀ɔp-kun`. Paiboon marks tones, which the government's
romanisation does not. It has one letter for each sound, so the transcription is rewritten, whether its tones are Chao
letters or accents.

- **It is as right as the transcription**, as a Russian stress mark is.
- **It is a line and not contours over syllables**, as Mandarin has, because Thai is written with no mark between
  syllables. Pairing them needs Wiktionary's respelling (`ขอบ-คุน`) or a segmenter.
- **Nothing** when the transcription left a tone out: on a short syllable or one closed by a stop, which is never mid;
  when the spelling has more tone marks than the transcription has tones; or when the word opens with a high-class
  consonant and no syllable has a tone.

**Hindi: Latin letters, from the spelling and the `ipa` together** (`hindiReading.ts`): कमरा `kamrā`. The spelling gives
every letter but not which unwritten *a* is silent, nor whether a nasal sign is a consonant or colours the vowel. Every
way to read it is tried, and the one with the transcription's consonants between its vowels is kept.

- **Nothing** when none fits, when two do, or without an `ipa`.
- A borrowed sound is written as the headword spells it: खुश is `khuś`, and ख़ुश, with its dot, `xuś`.

**In an installed dictionary**, Wiktionary's own reading is shown for these six ([`dictionaries.md`](dictionaries.md),
"The artifact"). An Arabic, Persian or Hebrew entry is filed without vowels, so it reads out each word the spelling is: كتاب
`kitāb, kuttāb`.

### Every other language

Any other language's reading is shown as written. Compose writes a reading only for Chinese and
Japanese: a Japanese one is the whole word in hiragana, for a word with kanji, and a model that leaves it out
is passed over for the next. Compose's check drops one a model writes for any other language
([`capture.md`](capture.md), "Compose's checks"). Vietnamese spells its tones, and Spanish, Italian, Portuguese, French,
German and English need no more than their `ipa`.

## Other scripts

The app ships fonts for Latin, Cyrillic and phonetic letters. Every other script is drawn in the device's own font: Android,
macOS and iOS have one for each language the starters cover, and a Chinese or Japanese font is megabytes.

- **Everything written in a vocabulary's language says so with `lang`**: headwords, sentences, titles, the words under a
  title. Without it Android draws Japanese and Korean words in its Chinese font, where some characters have another shape.
- **So does a word quoted in prose of another language**: 暗い in an English note, a definition or a chat answer
  (`quoted.tsx`). Only Chinese, Japanese and Korean words are marked, because only they share characters and not shapes, and
  only in prose that is none of the three, where the letters say whose they are. The mark (`data-quoted`) is for the font
  alone: the sentence around it is still one block to read aloud and to look words up in.
- **A dictionary's entry says it too**, though none of it is Acervo's text ([`dictionaries.md`](dictionaries.md), "The language of an
  entry's text"). Its etymology quotes several languages, so each quoted word there is asked whose it is.
- **The stylesheet names no Chinese, Japanese or Korean font.** A named one is used whatever `lang` says: with a Chinese font in
  the list, Chrome on a Mac drew Japanese notes in it.
- **A sign the interface draws comes from the app's own fonts or is an icon**, because nothing says that a device's font has it. The
  fonts have `›`, `–` and `−`, and no arrow, `▸`, `⌘`, `⏎` or `⋮`: a path is "Settings › Loops", a key is named in letters, and the
  arrow before a translation is drawn. Signs inside a text (`e → ie` in a note) are the text's own.
- **Arabic, Persian, Hebrew and the other right-to-left languages read right to left**, by one rule on `lang`. The
  interface does not turn round, because its own text is English: a sentence starts at its own right edge, and a word or a
  title in a row stays beside its picture.
- **Display type is loosened for scripts it does not suit.** Tight letter spacing overlaps letters that join, tight lines
  run marks into the line above, and an italic the script does not have is only a slant.

The rules are one group at the end of `styles.css`, "scripts", and the Anki cards carry the same ones. The IPA letters and
marks are the exception to the device's fonts: Android lacks some, so the app ships its own.

## The document

**The YAML is a projection of the records, not a storage format.** Markdown and extended-article JSON
are not storage formats either; the records are. The document is how a word is edited and how it
travels in an export bundle, and `yaml.ts` is **the only place YAML is understood** — generated
documents arrive there on exactly the same footing as typed ones.

- **Both directions live in one module, through one library.** A hand-written serialiser paired with a
  parser drifts apart the first time someone adds a field to one of them.
- **It is lossless by test**: `parseArticle(yamlFor(article))` reproduces every editable field exactly.
  A field the serialiser forgets to write is a field the next save deletes, so this is the contract that
  makes editing safe.
- **Every record carries its id**, so a save is an exact diff rather than a guess: a record with an id
  is updated, one without is created, and one the document no longer mentions is tombstoned, a removed
  sense taking its examples and pictures with it. Ids are never recycled through an edit, which is what
  keeps the Anki join, derived ids and `createdAt` intact.
- **State is not in the document.** A picture's `attempts` and `failureReason` are facts
  about what the server did, like `revision`, not things a document can assert; a save carries them
  through untouched, so editing YAML cannot clear a refusal or reset the attempts. Study state is
  written as **comments** — visible where you would look for it, impossible to save back.
- **Topics are written as names**, because a rail label is what someone editing can actually see.

### Gloss lines, and quoting for the strictest reader

A gloss is written in flow style — `{lang: en, terms: [to itch]}` — because it reads far better on one
line. But a flow collection is where plain scalars are most constrained, and *how* constrained depends on
the reader: the `yaml` package speaks YAML 1.2, where `?` is an indicator only at the start of a token,
while PyYAML speaks 1.1 and refuses it anywhere in a flow scalar. So `terms: [who is calling?, on the
line]` round-tripped perfectly through Acervo and could not be opened by any Python tool — five of 1,481
real word files were unreadable that way, in a repository that is half Python.

**The rule is deliberately conservative**, not a transcription of either spec: a term is left plain only
when it is letters, digits, spaces and a few marks no reader treats specially, and quoted otherwise.
Over-quoting costs two characters; under-quoting costs a file one reader cannot open.

## The editor

The YAML editor is **CodeMirror 6**, themed onto Acervo's palette and its mono measure. **CodeMirror owns
the caret and the glyphs together, which is the whole reason it is here.** A hand-written editor — a
transparent `<textarea>` laid over a separately rendered, highlighted copy of the same text — needs two
independent layouts to agree pixel for pixel, and every way they can disagree is a visible bug: text
drawn over text, a selection that stops short, typing that lands somewhere else. Fixing symptoms one at
a time does not fix the cause. **Do not reintroduce an overlay.**

- **Wrapping and line numbers are per-device preferences**, set in Settings rather than as controls
  above the editor, where they were things to step over on the way to work. Wrapping is the default,
  because these documents are mostly prose; scrolling stays available because YAML indentation matters.
- **The editor's colours and the prototype's must change together.** The prototype has no bundler, so
  it paints a static picture of the same surface; `YamlPane.tsx`'s theme and the prototype's styles are
  the one place the application and `design/ui-prototype/` legitimately differ, and they are kept in
  step by hand.
- **In Add, YAML is the document of record.** The Article tab is derived from the editor text on every
  keystroke, so the preview and the editor cannot drift apart ([`capture.md`](capture.md)).

## Saving

**There is one writer: `saveArticle(parseArticle(text))`**, for a typed edit, a capture and an approved chat
proposal alike; an import sends the same parsed documents, a bundle's at once, to `POST /imports`, whose
records the server builds with the same code ([`export.md`](export.md), "Import"). A save is one round
trip to `POST /articles`, which diffs the parsed document
against the stored entry **on the server**, in one transaction, and returns the new revision. It sends
`base`, the revision this replica holds of each of the entry's records, so an edit made from a stale copy
is refused rather than laid over a newer one, and only records this device could have seen are
tombstoned ([`../architecture/sync.md`](../architecture/sync.md)).

- **A document that names no stored entry may carry ids its producer minted**, so records created
  together can reference each other; one editing a stored entry may not, and an unknown id there is
  refused. The exception is `minted`, an argument and not a field, so a hand-typed document cannot
  claim it: chat's lets an example drawn from a sentence you just supplied name its attestation in the
  same save, and an import's lets a new word carry the ids its pictures, recordings, stories and loops
  name it by.
- **Undo is the previous document saved again.** It works without special support because a removed
  child is tombstoned rather than erased, and naming a tombstoned id brings the record back.
- A save is online-only and all or nothing: a refusal leaves both the replica and the draft untouched.
