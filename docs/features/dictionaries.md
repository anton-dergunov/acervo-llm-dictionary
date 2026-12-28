# External dictionaries · read where they lie

A published dictionary belongs in the same application — looking a word up and keeping a word you
chose are the same gesture two seconds apart. It does **not** belong in the same storage.

> **DECISION: external dictionaries are read-only files, read directly. They never enter the database
> or the replica.** The core's whole shape — small enough to hold on every device, synced in full,
> backed up as irreplaceable — is destroyed by a million entries you did not write and could
> re-download in an afternoon.

So a dictionary is a compiled file with a thin reader over it, exposing lookup and search. No
relational schema, no records, no revisions, no sync. **Offline availability is a file download**:
"this dictionary is on this device", chosen deliberately and stored whole.

| | Your words | An external dictionary |
|---|---|---|
| Origin | words you chose | everything the compiler included |
| Editable | yes, and through chat | **never** |
| Storage | the database and the full replica | a file, read in place |
| Backed up | as irreplaceable | re-downloaded |
| Carries | attestations, clips, pictures, study state | definitions |

An external entry is a **starting point, not an entry**: "Add to my words" makes it an ordinary word,
which then gains everything the personal store adds. The dictionary knows the language; the store
knows *you*. The source research — which dictionaries exist per language, their licences, and the
measurements that chose the format — is [`../research/external-dictionaries.md`](../research/external-dictionaries.md);
the apparatus is [`experiments/external-dictionaries/`](../../experiments/external-dictionaries).

---

## The catalogue

`dictionaries/catalogue.json` is tracked and holds the **list, never the data**: 71 rows across over twenty
languages — 59 offline, 2 online, 10 link-outs — each with id, name, kind, tier, format, languages,
source URL, licence, attribution, approximate size and a note, enough to render the Settings pane with
nothing fetched. It is a starting list, **not an allow-list**: a server can compile a dictionary nobody
wrote a row for, and an installed artifact carries its own name, licence and languages, so the pane and
the lookup work from the union of the catalogue and what is installed.

**Breadth comes from rows; cost comes from converters.** There is one converter per source *format
family*, never one per dictionary:

| Converter | Carries |
|---|---|
| `wiktextract` | ~20 Wiktionary editions and hundreds of languages — the load-bearing one |
| `cc-cedict` | CC-CEDICT and CC-Canto, whose Cantonese readings of the words it shares with Mandarin are a second file and a row of their own |
| `jmdict` | jmdict-simplified |
| `freedict-tei` | FreeDict's ~150 dictionaries, resolved through its own database so a version bump does not rot the row |
| `moedict` | 重編國語辭典, the monolingual Chinese answer |
| `pyglossary` | everything opaque — StarDict, slob, MDict, DSL, Zim, XDXF and Yomitan zips — with no per-source code |

Field-structured sources get a small converter and the `fields` tier; everything opaque goes through
PyGlossary to the `html` tier. **Do not route a field-structured source through PyGlossary**: every one
of its plugins emits presentational HTML and yields one entry per line with no headword grouping, so
`gratis` would arrive as separate adjective and adverb entries. PyGlossary is pinned with `lxml` as an
explicit dependency, because without it seven plugins — the CC-CEDICT reader among them — are disabled
with a warning, and a missing dependency looks like a source with no entries.

**All 21 `kaikki-*-en` rows read one file**, the raw data of the English Wiktionary: 3.1 GB compressed, every language in
it, and each row takes the records of its `langCode`. kaikki.org also has a file for each language, but only as material
for its own pages, and is removing them. Its `es-extract` and the like are not those: they are the *Spanish* edition, with
definitions in Spanish. The raw file loses nothing against the old ones
([`experiments/wiktextract-raw/`](../../experiments/wiktextract-raw/README.md)). A download is kept under the row's `filename`,
because every edition's file has the same name on the site.

Excluded on purpose: BKRS (the best `zh→ru` content and the murkiest provenance), any API needing a
key, and PanLex and Tatoeba (bare pairs and sentences, not entries). `build_dictionary.py verify --id`
compiles a sample into a throwaway directory, which is how a row is promoted from listed to trusted.

**Compiled artifacts never enter this public repository.** They reach a server in two ways: installed from Settings
(next section), or with a deploy, for whoever compiles their own. For the second, `package_acervo_server.sh` bundles
`data/dictionaries/out/` and `install.sh` publishes it, **merging rather than replacing**, so deploying
only the Spanish ones does not withdraw the Chinese ones. Build locally, check locally, deploy.

## The compiler

`src/acervo/dictionaries/`, driven by `scripts/build_dictionary.py` or `acervo-worker dictionary …` on
the server. `container.py` owns the on-disk format and nothing else; `converters.py` owns the source
formats and nothing else; `build.py` joins them, fetches with a cache, and takes a progress callback
rather than printing. It runs where the dictionaries are made, never on the server a person installs one on.
`forms.py` chooses the word forms shown for each language. `model.py` is the render-only entry, deliberately not
`ArticleDraft`.

It streams (the largest source is 26.6 GB unpacked and is never resident) and is **deterministic**: two runs
produce byte-identical `.dict` and `.idx`, with the build time kept in the `.json`. It records what it
dropped and which parts of speech it could not map. **Compiling happens once, at install time**, so the
server and every device hold byte-identical artifacts and run the same reader.

## Installing one

**Install in Settings ▸ Dictionaries has the server download a compiled file** from a GitHub release. Someone with no
shell can have a dictionary this way, and it is the only way for Acervo Desktop.

**Compiled files are published, rather than compiled where they are used**, because the sources cannot be relied on:

- They are large. Any language of the English Wiktionary is a 3.1 GB download to compile, and Spanish is 24 MB compiled.
- They move and disappear: kaikki.org is removing the per-language files it had. An installed Acervo would stop being
  able to install anything.
- MDBG, which publishes CC-CEDICT, prohibits scripted access to its site.
- PyGlossary is under the GPL, which Acervo Desktop does not carry.

**What is published is what its licence lets anyone pass on**: the sources under Creative Commons
Attribution-ShareAlike, 43 dictionaries. `scripts/release_dictionaries.py` decides it. Each zip holds the three files
and a `LICENCE.txt` with whose work it is, where it came from, that it was changed, and the same licence. Left out:

| Not published | Why |
|---|---|
| `moedict-zh` | Its licence (CC BY-ND) forbids passing on a changed copy |
| `freedict-*` | GPL, with terms that differ from one dictionary to the next |
| `ecdict-en-zh` | Built partly from other sources, whose terms nobody has checked |
| `wty-*` | The same Wiktionary data as `kaikki-*`, in a layout nothing can be checked against |
| `kaikki-zh-ru` | It has no entries |

They stay in the catalogue for whoever compiles them. Settings lists a dictionary only if someone holds it or it is
published, since any other row would have nothing to press.

**`dictionaries/release.json` is the whole list**: the release's tag, and each file's size and SHA-256. It ships with the
server and in the interface. So a dictionary always fits the version that reads it, a client sends an id and never an address,
and a newer release arrives with a newer Acervo.

- **It is a job, `dictionary.install`** (`work/dictionaries.py` over `services/dictionaries/install.py`). The runner does
  one job at a time, so a download stands aside every 20 seconds for whatever is waiting, and goes on with a `Range`
  request. Try again after a failure continues the same way. Cancel throws away what had come.
- **Nothing is used before its digest agrees**, and the disk must have room for it before anything is fetched. The files are
  moved into place with the `.json` last, and an old one's `.json` goes first, because a dictionary is there when its
  `.json` is. So nobody reads one version's index with another's entries.
- **Settings removes and updates only what Settings installed.** Such a dictionary says `fromRelease` in its `.json`. One that
  came with a deploy does not, and is left to whoever compiled it. A deploy that sends its own copy takes the place of
  an installed one.
- **On a computer that runs its own server there is nothing to store.** The interface sees it in the server's address
  (`serverIsHere`), and shows Install and Remove only.
- **One is offered where a vocabulary arrives**: in Settings ▸ Vocabularies, and after an import. It is offered while the server
  has no `fields` dictionary of the vocabulary's language, since without one the checks on a model's answer say nothing. The ones
  offered are written in English, which has the fullest, or in a language the vocabulary is defined in or translated into.
  This is worked out from what is there, so nothing has to be dismissed.

## The artifact

```
<id>.dict   payloads in index order, raw DEFLATE, in frames of 256 entries
<id>.idx    header, then five varint sections: frame lengths, per-frame payload offsets,
            per-entry payload lengths, restart offsets, front-coded keys
<id>.json   name, source, licence, attribution, counts, what was dropped, checksums
```

**A packed blob plus a sidecar index, not SQLite**, which measured 1.53× larger; DEFLATE in frames of
256, because grouping is worth 57% over per-entry compression; read with `fflate`, already a
dependency, with no wasm. The whole Spanish Wiktionary is **32.3 MiB** — 834,245 entries and 865,202
lookup keys — with a lookup at ~0.2 ms and one decoded frame, ~65 KiB, of memory.

- **Restart points.** Front-coding destroys the random access a binary search needs, so every 16th key
  is stored whole; a lookup binary-searches the restarts and scans one bucket of at most 16.
- **Per-frame offsets into the payload lengths.** Without them locating an entry means holding every
  entry's length, ~2 MiB a dictionary. With them the Spanish artifact is **499 KiB resident**, and one
  lookup reads **12.6 KiB**; ten dictionaries open at once cost about 5 MiB.
- **Byte-wise UTF-8 ordering**, not locale collation: JavaScript compares UTF-16 code units, which
  disagrees with UTF-8 byte order above the BMP.
- **An entry may have a reading and no meaning.** `cc-canto-readings` says how 104,000 words are said in
  Cantonese and nothing else. Its search row and its section show the reading. A reader gets an empty
  list of senses, which the payload leaves out.
- **Aliases are free.** Every key carries an explicit entry index, so the other spelling of a Chinese
  headword (filed in simplified characters for Mandarin and traditional for Cantonese, by the script
  CLDR gives the language), or a case-folded spelling of an accented one, costs one key.
- **A headword can hold several articles.** CC-CEDICT writes one line per reading, so 行 arrives as
  *háng*, *héng* and *xíng*; the payload is always a JSON array, and the metadata reports how many
  entries were folded together — keeping only the first loses 3% of that dictionary silently.
- **A wiktextract headword has one article per part of speech**, in the source's order, so `ask` is a
  verb and a noun, and *record* is transcribed differently as each. An article's transcriptions, genders
  and register come from its own part of speech's records and are never borrowed from another's; a check
  that wants them all takes them over the headword's articles together. Etymologies of one part of
  speech share an article.
- **The payload is JSON, not YAML.** An external entry cannot go through `parseArticle` — it carries the
  source's own part of speech as free text in `posLabel`, which that parser rejects — so YAML would buy
  no reuse and cost a parser call per lookup. `definitionLang` is hoisted to the entry, and senses carry
  no `order`, since an array is ordered.
- **A wiktextract entry keeps every transcription and the noun's genders.** `ipa` is the one shown;
  `ipas` lists every transcription when there is more than one, because Wiktionary gives one per
  variety without saying which (`calle` is `/ˈkaʝe/`, `/ˈkaʎe/`, `/ˈkaʃe/`…), so a transcription in
  any variety counts as attested. A plural's transcription is left out where its record also gives
  the headword's: Russian Wiktionary tags a noun's singular and plural side by side (`arena`
  `[aˈɾe.na]`, `[aˈɾe.nas]`), German Wiktionary tags only the plural, and a plural-only noun keeps its
  own. A letterless placeholder (`[-]`, German Wiktionary's `[…]`) is not a transcription. `genders`
  comes from wiktextract's gender tags, or from the headword line where it tagged none (Russian in the
  English edition tags 5% of nouns). It is a list because homographs differ: French `livre` is
  masculine as a book and feminine as a pound. The external article shows the genders after the part
  of speech, and the text sent to a conversation about the entry carries them. An artifact built before these fields has neither, and shows nothing.
- **A wiktextract entry keeps the reading of six languages** ([`articles.md`](articles.md), "Readings"): a Korean word as it is
  said, when that is not how it is spelled, and of several pronunciations the one closest to the spelling; Thai in Paiboon;
  Hindi's romanisation; and for Arabic, Persian and Hebrew up to three, because an unvowelled spelling is several words (كتاب
  `kitāb, kuttāb`),
  leaving out records that are only a verb's forms. Where an entry has none, the interface works one out from the word.
- **Persian and Hebrew are given as they are spoken now.** Wiktionary lists the Classical Persian pronunciation and
  romanisation first and the Iranian one after it (`kitāb`, `ketâb`): the Classical transcriptions are left out, Iran's
  comes first and Dari's and Tajik's after it. Of Hebrew's only the modern Israeli ones are kept, so that a check of a
  model's `ipa` cannot match a biblical reading; where Wiktionary says which word of the spelling a sound is of, the
  other words' are left out.

- **Synonyms and antonyms are kept on the meaning they are of.** The English edition gives most of them there, and the rest
  for the whole word with a short label (Dutch *vel*: `huid`, "skin"), which is of the one meaning whose text has it word for
  word. The others list them for the whole word with the number of the meaning. One that matches no meaning, or several, stays on the entry. At most
  eight, those an editor put beside the meaning before those of a whole thesaurus page, each with what the source says of it
  (`für lau (colloquial)`), and none the source calls obsolete, dated or rare.
- **An etymology is prose, once for each origin.** The tree of ancestors some entries draw before it says the same and is cut,
  and an entry that is only a form of another word has none.

**The format is described twice**, in `container.py` (which also holds the server's reader) and
`web/src/dictionary.ts`, so a change to either is a change to both: `tests/unit/dictionaries/test_fixture.py` builds a small artifact and
`web/src/dictionary.test.ts` opens those same bytes with the real reader.

## Word forms

A verb's conjugation, a noun's cases, or the three forms of an English verb, from the dictionary and never from a model: a
learner cannot check a table a model wrote.

**The tables are named for each language, in `forms.py`, and never worked out from the source's tags.** Wiktionary gives 302
forms of *picar*; a learner reads the main tenses by person. A form goes into a cell only when its tags are exactly the
cell's, a compound or obsolete form goes nowhere, and a table missing much of itself is left out. A language nobody wrote
a table for shows what the headword line says plainly (a plural, a past, a comparative).

- **The source's labels are sometimes wrong**, so a table is added only after a check. Wiktionary files most forms as entries of
  their own, with their own tags, and the two are compared: 97 to 100 % of the cells agree for Spanish, Portuguese,
  French, Italian, German, Russian, Polish, Greek, Dutch, Hindi and Turkish nouns, and what is left is mostly one
  spelling being two forms. Turkish *verbs* fail it (*gelirim*, "I come", is tagged third person), so they show only the form on the headword line (*gelir*).
  Korean has too few such entries to compare, and its table was read by eye.
- **What is the same for every word is left out**, because the tables are most of what a dictionary of an inflected language
  grew by: the cases of Russian adjectives, the Russian future with *буду*, and the cases of names. Even so
  they add between a quarter and a third to the payloads of Polish, Turkish, Italian and Greek, which is 0.6 to 3.2 MB,
  and less than a quarter to the rest.
- **Only the English edition's rows have them** (`kaikki-*-en`). The other editions tag forms differently, French without the
  person, and one good table of a word is enough.
- **Spanish has a row for *vos***, which repeats *tú*'s form in the tenses where it has none of its own. An Italian verb is
  written without the teaching accents of the source's table (`parlo`, not `pàrlo`). Of a German noun the old dative
  (*dem Hause*) is left out.
- **On a word of your own they are a fold, Forms**, drawn from the first dictionary that has the word as the same part of
  speech. A dictionary on this device is asked when the article opens, and with no forms there is no fold. When only
  the server has a dictionary with forms (`formsFor` in its metadata names the parts of speech), the fold is there and
  opening it reads them, so an article never waits on the network.
- **A word is not found by its forms on purpose.** The Wiktionary dictionaries already hold most forms as entries (*piqué*,
  "inflection of picar"), and keys for the rest would add megabytes to every dictionary.

## On the device and the server

**Resolution order: this device, then the server, then an online source.** A dictionary the device
does not hold is still usable when the server has it and is reachable. It is the one place Acervo reads
through the network on purpose, and it does not contradict online-only sync: a dictionary is not the
replica, so a failure degrades a reference surface rather than losing data.

- **The server reads an artifact only to check what a model wrote** (`services/dictionaries/lookup.py`
  over `container.Artifact`: the blob memory-mapped, the index parsed once per build). Only `fields`
  artifacts whose `sourceLang` has the word's primary subtag are read, under the headword, then the
  headword without its first word (`el asco` → `asco`), then the lemma. With no dictionary installed,
  an unreadable one or no entry, the answer is empty, and an unreadable artifact writes one
  `dictionary_unreadable` activity line. No route exposes it.
- **There is no server-side lookup route.** The artifact is served as a static file that answers byte
  ranges (`GET /api/acervo/dictionaries/{file}`, behind bearer auth), so a dictionary the device has not
  stored is read by the *same* reader over an HTTP byte source. A lookup route would be a second
  implementation of the format in another language. `GET /dictionaries` lists what the server has
  compiled; `DELETE /dictionaries/{id}` takes away one installed from Settings; `GET /dictionaries/online/{source}` carries
  the two online connectors.
- **`dictionaryStore.ts` is a separate IndexedDB database from the replica**, so neither wipe touches the
  other, and it stores **whole files as Blobs, not entries** — three records per dictionary. That is the
  one place a wrong storage shape would silently undo the container decision: per-record overhead
  834,245 times. Measured on real devices, storage overhead is 1.00× and a 64 KiB `Blob.slice` from a
  40 MiB Blob costs 0.00–1.40 ms, so the stored Blob behaves like the random-access file the format was
  designed against. OPFS is available but not used: its fast path needs a worker, and IndexedDB needs
  none.
- **WebKit reports storage usage lazily**, unchanged after a 40 MiB write, so the pane never quotes a
  usage figure below what it knows it holds; it reports headroom, which is the number someone deciding
  whether to download actually wants.
- **A stored copy is replaced only when asked.** The server's copy is newer when its `builtAt` differs from the stored one's; the
  row in Settings then says so and offers Update, which downloads it whole before the old one goes.
- `dictionary.ts` is the reader, pure, over a `ByteSource`; `dictionaries.ts` owns the catalogue, the
  transports, the per-device preferences, the resolution order, the cache and the rate floor, the way
  `sync.ts` owns the graph transport; `DictionaryPanel.tsx` is Settings ▸ Dictionaries,
  and `dictionaryInstall.tsx` is what installs one there and offers one elsewhere.

## Reading them

The rule: **your own words answer first, always, and external results sit below a rule and say whose
they are.** This is a personal store that can consult a dictionary, not a dictionary browser that
remembers some words. External results carry no emoji, no sense count and no strength bars, because
they have none of those things.

**Search runs at three speeds**, because the tiers cost different amounts:

| Tier | When it runs | Why |
|---|---|---|
| your words | every keystroke | in memory |
| dictionaries on this device | 120 ms debounce | sub-millisecond reads |
| dictionaries on the server | 450 ms debounce | a prefix search is ~17 sequential range reads |
| online sources | **Enter only** | a rate limit should not be spent on a word someone was passing through |

A per-source cache and a one-second floor between calls to one online source live in `dictionaries.ts`,
with the transport, never in the interface. A dictionary is searched **unless it has been switched
off**, so anything Acervo can reach is on until someone says otherwise, and the search section says
*why* a tier is empty — no vocabulary yet and so no language to search in, switched off, unreachable, or genuinely not holding the word.

- **Lookup takes the `lemma` as well as the headword.** Acervo stores `la azafata` because that is how a
  learner needs to see the word; a dictionary is keyed on `azafata`, and `lemma` is defined as the
  dictionary form.
- **Both the typed spelling and its case-folded form are searched**, each with the full result budget,
  because a phone capitalises the first letter of everything typed into a search box. The word actually
  typed leads a trimmed pool, and results are deduplicated by entry, not by spelling.
- **An Arabic or Hebrew word is also looked up and searched without its vowel marks.** Acervo writes headwords
  fully vowelled (`حَقِيبَة`) and Wiktionary files them bare (`حقيبة`), so the exact spelling alone finds
  almost nothing and looks like a dictionary that lacks the word. The rule (`unvowelled`) drops
  U+064B–U+065F, U+0670, the tatweel and Hebrew's points after composing, so a separately typed hamza stays on its letter.
  It is by character rather than by language, always comes after the spelling as written, and is not a
  key in the artifact. It is written twice, in `dictionary.ts` and in `dictionary_check.py`. An online
  source is asked for it too, when the spelling as written has no entry.
- **Results merge by word, not by dictionary.** Three dictionaries holding `casa` is one row naming
  three sources. Opening it gives one page with a section per source in resolution order and sticky jump
  chips between them, since comparing two dictionaries is most of the reason for having two. The list
  shows the closest twelve and says how many matched; each shown row is described, since a row with no
  meaning reads as a search that found nothing. A row's gloss is taken from a mapped source first.

A source with several articles of the word says each one's part of speech and gender, its transcription
where it differs from the masthead's, and the headword only where the articles' headwords or readings
differ. Synonyms and antonyms are under their meaning. The forms and the etymology are folds, as in the dictionaries that arrive as
markup, and an origin that two articles share is said once. A conversation about the entry gets what is unfolded:
the synonyms, and neither the forms nor the etymology. The masthead names every part of speech of the first source that gives any.

**`externalEntries.ts` is pure**, the way `selectors.ts` is: it merges, ranks, builds the article model
and cleans what the sources carry — duplicate senses merge (on a key that ignores Russian stress marks),
a domain written into a definition becomes a domain, wiki-link syntax goes, a list of one stops being a
list, a nested level counts `a. b. c.`, a section says only what the masthead has not, and numbered
pinyin is rendered as pinyin (`pinyin.ts`) without guessing where words join. **Removals and promotions
only**: a thin dictionary should look plain, never broken and never dressed up.

**`externalHtml.ts` is the only place an `html`-tier payload is trusted.** It rebuilds the markup from an
allow-list onto Acervo's own marks, so a restyled fragment and a mapped entry land on one page looking
like one thing. It reads three source shapes: PyGlossary-style markup, where position is the only signal
of what a `<div>` is (one that begins its block, with more after it, is the part of speech; every other is a translation); Yomitan-derived markup, where every node's `content=` attribute names what it is;
and ECDICT's preformatted text, split into lines. It is tested against real payloads from five
dictionaries (`web/src/testFixtures/dictionaryHtml.json`), because synthetic fixtures passed every bug
that real entries found. `ExternalArticle.tsx` renders both tiers through `LexemeArticle.tsx`'s classes.

### The language of an entry's text

Every text of an entry carries `lang`, as an article's does: for the device's choice of font, for a tap and for reading aloud. The labels
do not (a part of speech, a tag, a fold's title).

- **A `fields` entry says most of it itself** (`definitionLang`, `textLang`). What it leaves out is the catalogue's `sourceLang` and
  `targetLang`, which is all an online source has.
- **An `html` payload says nothing**, so `externalHtml.ts` goes by the shape. WikDict sets the definition loose, in the word's language,
  and each translation in a `<div>` of its own; the other two shapes are in the reader's language but for Yomitan's examples.
- **A Chinese, Japanese or Korean word quoted in the prose is marked with its own language** (`dictionaryRuns` in `quoted.tsx`). The
  letters decide where they can: kana, hangul, the kana a kanji is read in, `直(なお)`, the hanja of a Korean word. In an etymology the
  language the sentence named last decides next, so in "from Middle Chinese 角" the character is Chinese. Otherwise it is the entry's own.
  A definition is not read for names: "Chinese equivalent of 中納言" is about a Japanese word.
- **A search row's line says its language too** (`glossLang`, beside `gloss`), and the words quoted in it are marked the same way. A line
  in two languages, a WikDict definition with its translation, is marked as neither, and so is one that is only a reading: a wrong
  mark is worse than none. A row leaves out the entry's example sentences and its folds, which are in other languages and are not its meaning, and
  the transcriptions a WikDict entry opens with, which can fill the whole line.

So inside one of your own articles **a tap looks up a word** of a dictionary's example, synonym or definition in the language being
learned, as it does in the article, and Add keeps that sentence as where the word was met. A selection is read aloud part by
part, each in its language, and a closed fold is not read.

## "Add to my words" is a capture

One press sends **the word and the language being searched in** to the ordinary capture route, and the proposal opens for
review. The entry itself is not sent, because it makes the article worse ([`capture.md`](capture.md), "A dictionary's entry is not
sent"); the language is, because a bare word can belong to several. An external entry stays render-only: it never meets Acervo's
part-of-speech enum, and nothing turns it into a record except that capture and an ordinary save. The one text of an entry that can be
kept is the sentence a word was looked up in.
