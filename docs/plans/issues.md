# Issues

Small defects, each deleted once fixed.

- **Russian Wiktionary's plural transcriptions count as the headword's.** It gives a noun's singular
  and plural side by side (`arena`: `[aˈɾe.na]` tagged `singular`, `[aˈɾe.nas]` tagged `plural`), and
  `_ipas_of` drops the tags, so compose's check accepts a plural's transcription for the singular. It
  affects the `kaikki-*-ru` artifacts (8,100 of the 25,665 Spanish records with a transcription).
  Leaving out a transcription tagged `plural` when one beside it is tagged `singular` would fix it.
