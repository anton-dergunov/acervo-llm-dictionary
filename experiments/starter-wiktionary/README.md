# The starters against Wiktionary

**Question.** After the corrections, how often does a starter's IPA, gender or reading disagree with
Wiktionary, and when it does, who is right? Which of those disagreements may be replaced mechanically,
and what does compose's own check make of the languages it was never measured on?

**Status:** measured and applied 29 Nov 2026 (both halves of the starters' Wiktionary pass,
[`docs/features/starter-vocabularies.md`](../../docs/features/starter-vocabularies.md)). The sections below
are the first measurement; **"Rounds 2 and 3, and what was applied" is the outcome** and supersedes its numbers where they differ. Rounds 4 and 5 are the last sections.

## Method

Free: no model was called in the measurement. Six subagents read a blind sample of 652 items; labels are by Claude, a different family from the composer (Gemini) and the judge
(Argon), and the labellers saw only A and B, never which was the draft's.

- `extract.py` streams each cached English-Wiktionary file once and keeps the records of every key a
  starter word is looked up under, with sounds, tags, vowelled forms and etymologies.
- `measure.py` compares each of the 10,177 drafts four ways. **A**: compose's own check
  (`dictionary_check`), over the served artifacts and the ten compiled for the judge; `disagreement()` is
  asserted to agree with it on every draft. **B**: A's articles of the same part of speech. **C**: the raw
  records of that part of speech and the vocabulary's variety (`varieties.json`; an Arabic record only
  when its vowelled spelling is the word's; gender narrows homographs). **D**: C with notation evened out
  by generic steps. **E**: C with the vocabulary's own regular correspondences learnt and taken out
  (`residual.py`; tr `a`/`ɑ`, pl `ɨ`/`ɘ`), leaving the words that are unusual for that language.
- `tones.py`: vi's tone from the spelling (exact), th's from Wiktionary; `side.py`: kana, Chinese
  readings, Dutch gender, fill potential, the judge's effect.
- `sample.py` draws up to 30 disagreements a vocabulary (E's mismatch, close, stress), 8 controls, and
  every tone and gender disagreement, blind. `score.py` joins the labels; `signatures.py` groups them by
  kind of edit. `labelling.md` is the protocol; `reread.json` holds my one override (44 "both" labels
  re-read at random, all 8 English draft/Wiktionary labels checked by hand).

Results are in [`results/`](results/): [`report.md`](results/report.md) (every arm),
[`scores.md`](results/scores.md) (labels joined, estimates, compose's precision),
[`signatures.md`](results/signatures.md), `confirmed-errors.jsonl`, and the blind sample, key and labels.
`results/records/` and `rows.jsonl` are rebuilt, not committed. Wiktionary's text is CC BY-SA 4.0.

## What was found

**1. Most disagreements are notation.** Arm C compares 8,392 of the 9,582 words with an IPA (zh is not compared), and 987 of them have an edit left
after correspondences and notation. Of 472 read, Wiktionary alone was right in 64, the draft alone in 22,
381 were both acceptable (notation, narrow or broad, free variants) and 5 unsure. Scaled by stratum
that is roughly **108 wrong transcriptions of 8,392 (1.3%)**, spread as below. The "8 controls" check the
other direction: 2 of 152 words that matched Wiktionary were still judged wrong by the labeller (ar
*بَنَى* stress, th *ห้องนั่งเล่น* vowel length), so the disagreement-based figure is a floor.

| vocabulary | disagreements | read | draft wrong (read) | draft wrong, scaled | what the errors are |
| --- | --- | --- | --- | --- | --- |
| ru | 65 | 31 | 10 | ~21 | pretonic `ə` for `ɐ` (5 of 5 read); hard т (бутерброд, отвечать); сл. voicing |
| ko-KR | 60 | 30 | 8 | ~16 | `n`→`ŋ` place assimilation; geminate ㄹㄹ; 스웨터 without ɯ |
| pt-BR | 79 | 31 | 5 | ~11 | open/closed e, o (abelha, jaqueta, pobre); ruim stress |
| vi-VN | 166 | 30 | 2 | ~11 | ʔ-onset narrow notation is not an error; muối and kẹp have the wrong tone |
| it-IT | 23 | 23 | 9 | 9 | open/closed e, o (stella, bicicletta, corto…); gemination |
| nl-NL | 30 | 30 | 8 | 8 | -ig is əx, not ɪx; tot ziens, grootvader devoicing; verpleegkundige stress |
| pl-PL | 58 | 32 | 4 | ~6 | penultimate stress (ponieważ, posiłek); pieniądze transcribed as singular |
| tr-TR | 83 | 30 | 2 | ~5 | stress: teyze, üniversite (*belki*, *yumurta*, *burada* are Wiktionary's) |
| id-ID, th-TH | 82, 11 | 31, 11 | 2, 4 | ~4, ~4 | telepon (é, not ə); th e/ɛ, tone |
| de, hi, el, es-MX, fr, en | 91, 49, 18, 20, 6, 36 | | 1, 2, 3, 2, 1, 1 | ~3, ~3, ~3, ~2, ~1, ~1 | Geburtstag uː; el synizesis; es-MX *pantalones* transcribed as singular |
| ar, es-ES, ja | 10, 19, 81 | 10, 19, 30 | 0 | 0 | — |

**2. Wiktionary is often the one that is wrong, or only narrower.** The draft alone was right in 22 read items: Wiktionary gave the other vowelling (ar *خُبْز*), a fragment (`[ˈɡaː.-]`), a homograph (*medo* "Median"),
Indian-English *photo*, or a wrong stress. **Taking Wiktionary wherever the two disagree would change about
987 words to fix about 108**, and would replace broad transcriptions with narrow ones in ja, ko, vi.

**3. The corrections already did most of the work.** Of the IPAs the judge changed, far more moved closer
to Wiktionary than away: vi 152 against 8, ru 75/3, pt 106/0, it 65/2, nl 75/1, tr 77/10, pl 69/6
(`report.md`, last table). The judge's fault rates in the plan (vi 43%, th 17%) describe the drafts
*before* correction. Today vi has **7 tone problems in 492 words** (5 wrong, 2 missing, 19 with no IPA) and
th 9 (5 wrong, 4 missing, 14 weak syllables unmarked by convention, 34 with no IPA).

**4. Compose's own check, where it was never measured.** Share of compared words it flags (PER over 0.2,
any variant): ru 2.2%, de 0.4%, fr 0.2%, it 0.2%, pt 0%, es 0%, en 0.4%, el 1.3%, nl 4.3%, hi 4.3%, ko
4.6%, id 3.5%, pl 2.6%, th 1.1%, vi 2.3%, **ja 18.5%, tr 16.5%** (narrow `[inɯ̟]`, `a`/`ɑ`). Among the 64
flagged items that were read, 10 were real errors and 54 were not (ja 13, tr 11, ko 6, hi 6 of them).
Most real errors are *below* the
threshold: 56 of the 66 wrong drafts read (two of them controls) were not flagged. So the check is a
weak filter for these languages. This covers ru, de, fr, it, pt and ja, which
[`dictionary-checks/`](../dictionary-checks/README.md) did not measure.

**5. Compose's lookup has gaps**, found on the way; the fixes belong to compose, not the starters:

- French and Italian `l'…`: 57 and 50 words are never compared (`l'abeille` is one word, `keys_for` finds
  the lemma, and the shipped code treats it as another form).
- Keys are case-folded, so `de baan` finds the hamlet *De Baan* (neuter) before `baan`: 16 Dutch, 9 Spanish
  each, 25 French, 4 Italian words found under a proper name; only Dutch is flagged by it.
- A Dutch noun of common gender (what compose coerces to) is flagged against `masculine` / `feminine`:
  179 of 304 nouns flag, 169 of them for this reason. The fix is one clause (`common` answers for m or f).
- Dropping a phrase's first word finds unrelated entries (*com medo* → *medo* "Median").
- `pinyin_syllables` reads `kěnéng` as kěn+éng and `gāngà` as gāng+à. Standard Pinyin writes an apostrophe
  before a syllable that opens with a vowel, so an unmarked cut there is wrong. The IPA is derived from the cut
  and the reading is drawn from it, so this is a product bug in `pinyin.py` and its twin `pinyin.ts`, not only a
  false alarm. 2 of the 430 readings written without spaces.

**6. Isolated defects, fixed in place 29 Nov 2026** (drafts and the four bundles): ru *отель* held the judge's
reasoning as its IPA; zh *安全* was `ānguán` and *蛋糕* `dànygāo`; zh *可能* and *尴尬* had a wrong IPA, derived
through the Pinyin parser's wrong cut (their readings are now written with a space, as 90 others are); nl *de
rekening* had the lemma "recounting" and hi *हमेशा* the lemma "hamesha". The first three were right before the
judge's correction and were broken by it.

**7. Other tables.** Coverage: Wiktionary has nothing usable for 2–24% of words a vocabulary (el 103 have
no transcription, tr 77, ar 92 of 507, en 30 only of another variety); es-ES and es-MX are complete but
for ~10. Missing IPA that Wiktionary could fill: th 31 and id 5 and hi 3 broad, vi 15 (Hanoi, narrow), ko
200 and ja 274 (narrow only). Japanese readings: all 394 JMdict holds match; 81 are not in JMdict (loans,
kana words, phrases) and 42 have no draft reading because they are written in kana. Chinese readings: 509
match, 4 neutral-tone, 3 others (one a real typo, two the parser), 1 unparsed, 2 not held. Gender: de, el, fr, es, it, pt, pl, ru
disagree with nothing; ar 3, hi 10, nl 10 real (above). In Hindi the labellers judged the draft right in 6
of 10, but Hindi is a language they read poorly.

## Decisions for the owner

Each is a recommendation; the number is how many starter words it changes. Rules 1–3 cover every real error
read, and everything not in them is left as it is.

1. **Replace the 77 read-and-confirmed cases** (`results/confirmed-errors.jsonl`, 74 distinct words, the
   Wiktionary value or, where it is a narrow form, the broad equivalent). Small, checked, no rule to get wrong.
2. **Class rules, for words of the same kind not read:** (a) it: the edit is only `e`/`ɛ`, `o`/`ɔ` or a
   missing `t` (11 words, all read; 9 were real, 1 draft right, 1 both); (b) ru: the edit is only `ə`/`ɐ`
   (6 words, 4 read, 4 real; a 5th real one has it with another edit); (c) ko: the edit is only `n`/`ŋ` (4 words, 3 read, 3 real). **Recommended: yes for (b) and (c)**: they add only the few
   words not read (2 in ru, 1 in ko), since (a)'s are all read and stand under rule 1.
3. **Everything else: leave.** Not worth a rule: de, el, en, es, fr, hi, id, ja, pl, pt, tr, vi differences are
   notation in 80–100% of reads, and pt's e/ɛ is mixed (2 right, 1 wrong). Do not take Wiktionary where
   it merely differs.
4. **Tones.** vi: require the spelling's tone on every syllable (5 wrong, 2 missing, 19 no IPA to fill); th:
   take Wiktionary's tone for the 9 wrong or missing, and leave the 14 weak syllables. **Recommended: yes.**
   ~14 words, plus the fills in 5.
5. **Fill missing IPA** for th (31), id (5), hi (3), vi (15): Wiktionary has a broad or Hanoi form.
   **Recommended: yes**, these are missing rather than wrong. For ja (274) and ko (200) Wiktionary has only
   a narrow form: **recommended: no**, leave them empty, unless you want narrow IPA in those two.
6. **Variety:** es-ES takes the θ form, es-MX the seseo form (both drop ʎ, ʃ, ʒ); pt-BR `Brazil` (Rio, São
   Paulo and regional tags excluded); en-US `General-American` or `US` (30 words Wiktionary gives only in another
   variety, left alone); ko Seoul, vi `Hà-Nội`. Broad over narrow where both exist. See `varieties.json`.
7. **Hindi gender, Arabic gender:** no change; a Hindi-speaking check is the language audit's (6).
8. **Compose, proposals only, each a separate change with its measurement here:** the `l'…` lookup, the
   `common` gender clause, the case-fold order, and the Pinyin split (all false alarms, 4 causes); the
   `marks` step in `phones` (advanced, retracted and similar diacritics: mismatches fall hi 18→13, ja 33→13,
   id 16→13, ko 15→10, about nothing elsewhere). **Not recommended:** comparing within the part of speech (arm A to B changes 8 words outside zh) and lowering the 0.2 threshold (the misses are phone-level, not distance).
   Japanese: either the `marks` step or no IPA check, since 18.5% of words flag.

## Corrections to this report

- **Two "confirmed" cases are not errors.** Compose's contract is that `ipa` transcribes the *lemma*
  (`prompts/acervo_compose.md`), and the labellers were not told. es-MX *los pantalones* (`pantalón`) and pl
  *pieniądze* (`pieniądz`) follow it. Do not apply those two. The drafts themselves are mixed: 94 nouns have a
  headword that is another form than the lemma, and most transcribe the headword (es-ES *los pantalones*
  `/pantaˈlones/`, it *i capelli* `/kaˈpel.li/`), a few the lemma (es *las escaleras*, `/eskaˈleɾa/`). The owner
  decides which it should be.
- **Compose's check is not live for ten of these languages.** Arms A and B use the dictionaries compiled for the
  judge for ar, el, hi, id, ko, nl, pl, th, tr and vi, which are not served. So tr's 16.5%, nl's common gender
  and the like are what would happen if one were installed. ja's 18.5% is served today.
- **"108 wrong" is not the total.** It is the disagreements only. Applying the read cases would leave an estimated
  46 in the 515 disagreements nobody has read; 2 of 152 matching controls were judged wrong (Wilson interval 0.4–4.7%
  of 7,405 words); 671 words have no Wiktionary transcription to compare and 594 no IPA.
- **Wiktionary's side was wrong in an estimated 44** disagreements. Of the 22 read, about 12 are *selection*:
  a fragment (`[ˈɡaː.-]`, 3), another variety left in because it carries no tag I exclude (5), a homograph
  or second reading (2), a vowelling the record gives besides the word's (2). About 10 look like Wiktionary's own
  (el *συνάδελφος* with a plain d, tr *belki*). One label is doubtful: tr *yumurta*, whose stress I would have
  put on the last syllable, as Wiktionary does.
- **The corrections also made things worse**: 109 of the changed IPAs moved away from Wiktionary (ar 28, hi 22,
  id 11, tr 10), 46 into `close` or `mismatch`, such as ru *бутерброд* and *кофе*. Read these first.

## What the labels are worth

Labels are one model's, in 19 languages, with no human second reading. Weakest: **ar, hi, th, vi, ko** and
the fine points of pt-BR e/o, nl vowel length, pl ŋ. The owner can check es, en and ru (132 items, controls included). Sample
size is ≤ 30 per vocabulary: "~21 in ru" is 10 of 31 read, scaled; read it as tens, not a count. The
estimates scale each stratum by its population. Not covered: zh IPA (derived), de/en/fr disagreement in
stress-only classes beyond the sampled words, and the 671 words with an IPA that Wiktionary has no usable transcription for (nothing here checked them), and
the 594 with no IPA (zh left out of both). Because the drafts were corrected, these rates say how the
*starters* are today, not how good the composer is.

## Run

```
nice -n 15 .venv/bin/python experiments/starter-wiktionary/extract.py    # ~1 min, from data/dictionaries/src
.venv/bin/python experiments/starter-wiktionary/measure.py               # ~1 min
.venv/bin/python experiments/starter-wiktionary/side.py
.venv/bin/python experiments/starter-wiktionary/sample.py                # rewrites the blind sample: relabel if you run it
.venv/bin/python experiments/starter-wiktionary/score.py && .venv/bin/python experiments/starter-wiktionary/signatures.py
```

## Rounds 2 and 3, and what was applied

Round 2 (`sample2.py`, 919 items): every disagreement round 1 had not read, every correction that moved an IPA away from
Wiktionary into disagreement, every noun whose headword is a form other than its lemma, and 304 new matching
controls, read by **two** blind readers with the rule that `ipa` transcribes the headword (which
compose's prompt now says, the owner's decision). Round 3 (`sample3.py`, 166 items) gave a second reader every
round-1 item that was not "both", hidden among 60 that were. Agreed errors are in `results/agreed-errors*.jsonl`, scores in `scores2.md`.

- Round 2: readers agree on 97.3% (kappa 0.83). Both are one model: steadiness, not correctness. 37 agreed errors. Of
  the 43 regressions read, 1 is a real error: the judge mostly changed notation. Of 304 controls, 2 were judged
  wrong by both readers (Wilson 0.2–2.4%): a floor for the 7,405 words that agree with Wiktionary.
- Round 3: 64 of the 73 errors round 1 marked were confirmed, 9 were not and are left alone, as are 2 the second
  reader alone found; all 60 hidden items came back "both" again.
- Applied (`fixes.py`, `results/fixes.json`, 148 changes, each asserted on its old value): the 97 agreed errors, 44 missing
  transcriptions filled for th, vi and id (only where Wiktionary's value covers the whole headword: a phrase is also
  looked up without its first word, so a naive fill would have given *anh họ* the sound of *họ*), three plural
  headwords transcribed as singulars, and broken lemmas. Fills are from Wiktionary, CC BY-SA 4.0.
- **Not applied:** the disagreements called both, splits, the ja and ko missing transcriptions (narrow only), the fills for
  11 phrases, and 14 unmarked weak Thai syllables (notation by convention).
- **Still unknown** (the first two are round 4's, below): 671 words with an IPA and no transcription to compare, the 594 without one (about 550 then), and the
  false alarms and misses of readers who are one model. A reader that knows a language would change that most.

The compose check's causes of false alarms (6) are fixed in the same change: gender 192 → 13 flagged,
IPA 223 → 112 flagged with 105 more words compared, catches 9 → 10 of the round-1 errors before the a/ɑ merge,
and 3 fewer accidental ones after it.

## Round 4: eSpeak NG, the words with nothing to compare

**Question.** 671 words had an IPA and no Wiktionary transcription to compare (672 by the time of this round, with
the one article written since), and 19 of th, vi, id and hi had none. Does a rule-based pronouncer find what is wrong
with them? eSpeak NG 1.52, a laptop tool (GPL, never shipped); free, no model called. Outcome: **13 errors and 14 fills
applied**, 5 words still without an IPA, and eSpeak shown to be a weak detector where stress or reduced vowels matter.

- **Method.** `pronounce.py` says every headword (its kana for ja). `espeak_notation.json` evens out eSpeak's spelling, for
  notation only. `measure4.py` learns, per vocabulary, the phone *pairs* it and eSpeak write as one sound from half of the words that match
  Wiktionary. It does not merge them into classes as `residual.py` does, because a merge is transitive and would make
  tr `y` and `ø` one sound. The other half gives the noise, the share of words that match Wiktionary but not eSpeak; the same words with one phone broken
  give detection.
- **The gate was fixed before the residue was drawn:** noise at most 20%, detection and confusable detection at least 50%. Thai fails
  (98.8% noise; its eSpeak is wrong at the syllable level), so its 41 words stay unchecked. ko and nl pass at 19.7%, close to the limit; pt, ru and de are 16–19%.
- **The gate is not proof.** Detection near 100% is nearly given by construction, since a swapped phone shows unless it is a
  learnt pair, so the honest number is the wrong values rounds 1 to 3 replaced. eSpeak flagged 41 of 91 of them
  in the vocabularies that pass, and not the right value with them (`report4.md`): it 7 of 9, pt 8 of 9, but **tr 1 of 11, ru 4 of 17, id 0 of 4**. Those errors were themselves found by comparing with
  Wiktionary, so the sample is biased and the share is a rough guide.
- **What it cannot see** (the pairs it learnt, listed per vocabulary in `report4.md`): id ə/ɛ, tr vowel quality of e, i, o, u, y (not stress either),
  ru reduced vowels, pt rhotics, ar emphatics. tr and id stress, and length in several vocabularies, are compared only where eSpeak's are as good as its phones.
  A word eSpeak agrees with is not cleared of these.
- **Result.** Of the 672: 469 agree with eSpeak, 162 are the residue, 41 (th) cannot be checked. The residue was read blind by
  two readers (`labelling4.md`; a pair is the draft and the draft with eSpeak's phone put in, so nothing shows whose is whose).
  Agreement on the 166 read items is 91.6% (kappa 0.86). Of the 162, both say the draft is wrong in 13, right in 78, both fine in
  58, unsure in 1; 12 are split. The errors are in vi (3), hi (2), pt (2: t and d before i), nl (2), el (2), ar (1) and tr (1,
  `hiçbir` with the IPA sound `ç` for its affricate).
- **Planted errors:** of 36, both readers kept the true word in 30. Four of the six misses are plants that were not errors (el, es, pl e/ɛ or o/ɔ, ko ㅐ/ㅔ, which do not contrast), one reader called
  the intervocalic voicing of ko narrow detail, and one (id *sibuk*) is a slip of the letter: the reader's own `right` is the other side.
  Every other verdict was checked against its `right`, and none of the 13 is affected.
- **The fills.** Each was put together from the words of the headword in Wiktionary (`fills4.json`), and taken where eSpeak's reading agrees (12) or both
  readers do (hi *पढ़ाई करना*, vi *khách du lịch*). vi tones match the spelling. Not filled: id *orang dewasa* and *rekan
  kerja* (readers split on e against ə) and th's three (no second source).
- **Applied:** 27 changes (`fixes4.py`, `results/fixes4.json`), each asserted on its old value, in 27 articles; the seven
  vocabularies were bundled again. Compose's check over each changed draft flags nothing new.
- **Rebuilt reports will differ** now that the drafts are corrected: do not re-run `measure4.py` and `sample4.py` over the labels.

**Seven phrases are transcribed only in part** (found on the way, not applied, the owner's decision; the readers passed them because `labelling.md` lets a
phrase show only its last word): de *im Ausland* `/ˈaʊ̯slant/`, el *στο εξωτερικό*, es-MX *al extranjero*, pt *no exterior*, vi *cơn đau*
`/ɗaw/`, fr *se réveiller* (reflexive pronoun), it *a volte* (written as one word, `/avˈvɔlte/`, and probably right).

## Round 5: the words with no reading

The app works a Thai word's reading out from its `ipa`, and an Arabic word's from its vowelled spelling, and shows none where
that is incomplete ([`computed-readings`](../computed-readings/README.md)). 23 Thai words and one Arabic one had none, so the
unmarked weak syllables round 2 left as notation became errors: Wiktionary marks their tone, and the reading needs it.

- **Applied** (`fixes5.py`, `results/fixes5.json`): 28 changes in 24 articles, each asserted on its old value.
- **18 Thai words** take Wiktionary's transcription. Where it has two readings, พยาบาล takes the one with a tone on its first syllable and
  ภรรยา the one with the three syllables its draft had.
- **5 Thai words Wiktionary does not have** are put together from their parts there (สีฟ้า, สีเขียว, สีเหลือง, หัวมุมถนน), or taken from its
  other spelling (พาสต้า from พาสตา). No second source or speaker has checked these. Two of them were among round 4's 41 unchecked
  words, so 39 are left.
- **لَكِنْ is now لٰكِنْ**, with the mark for its long ā, in its headword, lemma, notes and example. Both were recorded again.
- Checked by running the app's own rule over both starters: every one of the 514 Thai and 507 Arabic words has a reading.
