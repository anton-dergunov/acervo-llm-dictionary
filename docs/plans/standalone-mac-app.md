# Acervo Desktop: what is left

The Mac app that carries its own server is built: [`../desktop.md`](../desktop.md) is its reader's page,
[`../operations/deployment.md`](../operations/deployment.md) ("Acervo Desktop") is how it is built, and
[`../architecture/server.md`](../architecture/server.md) ("Standalone") is how it starts and stops.

**Goal.** Download, open, use. Someone who wants sync, or Acervo on a phone, chooses the self-hosted version.

## 1 · Updates

**Settle this before a second version that changes the database.** A new version can change the schema, and the server
refuses a database written under another one. The owner runs a converter by hand; other people cannot. Until this is
settled, their way through is an export before the update and an import after it.

- **Carrying the words across.** The converter for one transition is a throwaway script outside the application
  today. An app that opens the words of an earlier version by itself would need them inside, which the rule
  against compatibility code forbids. An export made by the old version at its last opening, imported by the new
  one, might do instead.
- **Finding out that there is a new version**, and installing it. The self-hosted Mac app has an updater that reads
  its own server; here the source would be the releases page.

## 2 · Dictionaries

Settings offers only the dictionaries looked up on the web. Installing one from Settings is
[`dictionaries.md`](dictionaries.md) §3. Without one, a language also loses the checks on what a model wrote.

## 3 · The map, without PyTorch

The map turns each meaning into numbers with a language model that runs on the server, and that model brings PyTorch, which
is far too large to ship here. A provider's embedding API can do the same.

- `src/acervo/meaning/encoder.py` accepts anything that has a model name and an `encode` method, so an encoder that calls an API
  fits beside the local one. Stored results are kept per model, so the two never mix.
- It needs a new kind of model, embeddings, in `src/acervo/models/`, chosen in Settings like the others. A call goes through
  that package, as every model call does.
- With no such provider, there is no map. `/health` then has to say so for a reason other than a missing library.
- The layout still needs UMAP, which adds to the download.
- The map's look was tuned on the local model's results, so look at a few real vocabularies with the new one before shipping it.

## Perhaps

- **A paid Apple developer account.** It removes the "Open Anyway" step. The build already accepts an identity; what is
  missing is notarisation, and checking that Python runs under the hardened runtime it requires.
- **A small catalogue of clips**, ready-made, in place of the corpus.
- **Ready-made loops.** Those that come with a starter vocabulary already play.
- **Anki**, by connecting to a server somewhere else.

Photo capture stays out: it is for a phone or a tablet.
