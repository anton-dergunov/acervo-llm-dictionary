# Issues

Small defects, each deleted once fixed.

- **Russian Wiktionary's plural transcriptions count as the headword's.** It gives a noun's singular
  and plural side by side (`arena`: `[aˈɾe.na]` tagged `singular`, `[aˈɾe.nas]` tagged `plural`), and
  `_ipas_of` drops the tags, so compose's check accepts a plural's transcription for the singular. It
  affects the `kaikki-*-ru` artifacts (8,100 of the 25,665 Spanish records with a transcription).
  Leaving out a transcription tagged `plural` when one beside it is tagged `singular` would fix it.
- **`build.py revet` undoes corrections.** It rewrites `headword`, `reading`, `ipa`, `gender`, `emotion`,
  `primaryGloss` and `emoji` from the model's stored reply, and sets aside an article whose *reply* the checks
  now refuse, with nothing to tell a corrected article from an untouched one. A run today would revert the
  judge's corrections and the Wiktionary pass, so **do not run it** until this is fixed. It must leave alone an
  article with `corrected`, and also the 22 articles fixed by hand that have none, so a hand fix needs a
  mark of its own in the compose file (`experiments/starter-wiktionary/results/fixes.json` lists them,
  гостиница included, and six more were fixed in the commit before it: 安全, 蛋糕, 可能, 尴尬, *de rekening*, हमेशा). The owner agreed to the fix. Test: a
  corrected article, a hand-fixed one and an untouched one through `revetted` and `revet`.
