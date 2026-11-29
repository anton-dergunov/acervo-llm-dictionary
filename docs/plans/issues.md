# Issues

Small defects, each deleted once fixed.

- **A Wiktionary entry is filed under its first part of speech only.** `convert_wiktextract` merges
  every part of speech of a headword into one entry (`_kaikki_groups`, so a look-up sees `gratis` as
  adjective and adverb together) but labels it with the first record's `pos`. So `ask` in
  `kaikki-en-en` is one `verb` entry whose 17 senses include the noun's ("An asking price", "An eft;
  newt"), and a reader of the entry, or anything filtering by part of speech, takes noun senses for
  the verb's. Keeping a part of speech per sense, or one entry per part of speech, would fix it.
