# Acervo Desktop: what is left

The Mac app that carries its own server is built: [`../desktop.md`](../desktop.md) is its reader's page,
[`../operations/deployment.md`](../operations/deployment.md) ("Acervo Desktop") is how it is built, and
[`../architecture/server.md`](../architecture/server.md) ("Standalone") is how it starts and stops.

**Goal.** Download, open, use. Someone who wants sync, or Acervo on a phone, chooses the self-hosted version.

## 1 · Dictionaries

Settings offers only the dictionaries looked up on the web. Installing one from Settings is
[`dictionaries.md`](dictionaries.md) §3. Without one, a language also loses the checks on what a model wrote.

## 2 · The map, without PyTorch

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

- **A small catalogue of clips**, ready-made, in place of the corpus.
- **Ready-made loops.** Those that come with a starter vocabulary already play.
- **Installing an update from inside the app.** It says that there is one and opens the download page. The
  self-hosted Mac app downloads and replaces itself (`macos/Sources/UpdateService.swift`), which could be shared.
- **Anki**, by connecting to a server somewhere else.

Photo capture stays out: it is for a phone or a tablet.
