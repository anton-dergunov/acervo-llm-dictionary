# Dictionaries · before the sources go

The design as built is [`../features/dictionaries.md`](../features/dictionaries.md). Finding better sources is the owner's
task, in [`for-me/better-dictionaries.md`](for-me/better-dictionaries.md).

## Read kaikki.org's raw files

21 of the 30 Wiktionary rows (`kaikki-*-en`) are compiled from kaikki.org's per-language files, such as
`kaikki.org-dictionary-Spanish.jsonl`. The site marks them "DEPRECATED, will be removed in the near future", and points to the
raw files, which are also far smaller to download (98 MB compressed for Spanish, instead of 1 GB).

Nobody who has Acervo is affected, because Settings installs compiled files. **The next release of the dictionaries
is**: once the old files are gone, those 21 can be compiled only from the copies kept in `data/dictionaries/src/`, which get older.

1. Change the rows' addresses in `dictionaries/catalogue.json` to the raw files.
2. Compile each row from both, and compare: entries, transcriptions, genders, forms, synonyms. The raw files are not
   post-processed, so expect differences, and settle them in `converters.py`.
3. Compile, and publish a release ([`../operations/deployment.md`](../operations/deployment.md), "Publishing the dictionaries").
