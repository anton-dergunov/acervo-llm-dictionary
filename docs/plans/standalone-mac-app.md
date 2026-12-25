# A standalone Mac app

**Goal.** Download, open, use. The vocabularies are kept on the Mac, and there is no server to set up and no sync. Someone who
wants sync, or Acervo on a phone, chooses the self-hosted version.

**Why.** It lets other people try Acervo. Today that takes a server, Docker and an evening
([`similar-projects.md`](../research/similar-projects.md), "Heavy to maintain, and hard for anyone else to run").

## The shape

**The app ships the existing Python server, starts it when it opens and stops it when it quits.** The interface and the API stay
as they are: a write is still a round trip to the server, which is now on the same machine. The server makes the calls to
the model providers, with keys added in Settings ▸ Providers.

This works because the server already runs without its companions. With no address set for the clip corpus, the loop
generator or Anki, each answers that it is not configured, and everything else carries on.

**It is a separate app**, installed beside the owner's own Acervo, which stays as it is. So it has its own name, a variant of the
icon, and its own bundle id, port and data directory. The port matters because the web view keeps its data per address, and
two apps on one port would share it.

## What is in it

| Included | Left out |
| --- | --- |
| Words: adding, reading and editing articles, chat | Finding clips, clip channels, indexing |
| Pictures, voices, stories | Making loops |
| Dictionaries, starter vocabularies | Anki |
| Playing the clips and loops a vocabulary already has | Photo capture: it is for a phone or a tablet |
| The meaning map, in the second step | Sync, and the nightly backup to git |

**What is left out is hidden**, not shown as broken. A feature the server says is not configured has no button, no tab and
no Settings page. This is right for a self-hosted server without that companion too, so it is one rule and not a mode of the
Mac app. Anki's part of it is in [`anki.md`](anki.md).

## Steps

1. **A trial.** Package the server into an app, start it, and open the existing interface against it. Measure the download
   size and the time from opening the app to a usable window. Nothing is designed before this answers whether both are acceptable.
2. **The design**, settling the questions below.
3. **The app**, without the map.
4. **The map**, through an embedding API.

## The map without PyTorch

The map turns each meaning into numbers with a language model that runs on the server, and that model brings PyTorch, which
is far too large to ship here. A provider's embedding API can do the same.

- `src/acervo/meaning/encoder.py` accepts anything that has a model name and an `encode` method, so an encoder that calls an API
  fits beside the local one. Stored results are kept per model, so the two never mix.
- It needs a new kind of model, embeddings, in `src/acervo/models/`, chosen in Settings like the others. A call goes through
  that package, as every model call does.
- With no such provider, there is no map.
- The layout still needs UMAP, and what that adds to the download is part of the measurement.
- The map's look was tuned on the local model's results, so look at a few real vocabularies with the new one before shipping it.

## To settle in the design

- **How Python is packaged**, and which of the server's parts are left out to keep the download small.
- **Signing in.** There is one user and no server, so the app should make its account itself and never show a password.
- **Quitting during work.** A story takes minutes. Does the app wait, ask, or carry on when it is next opened?
- **Backup.** Where the data is, that Time Machine covers it, and that an export is the way out, including to a self-hosted
  server later.
- **Updates.** A new version can change the database, and the shipped server refuses a database written by another version. The
  owner runs a converter by hand; other people cannot. This is the hardest question here.
- **Dictionaries**, which need installing from Settings ([`dictionaries.md`](dictionaries.md)).
- **Stories** check their narration with a speech recogniser of about 145 MB. Ship it, download it on first use, or go
  without?
- **Signing.** Today's app is signed only for the owner's own machine, so macOS would warn anybody else who opens it. Sharing it
  properly needs a paid Apple developer account.
- **The name.**
