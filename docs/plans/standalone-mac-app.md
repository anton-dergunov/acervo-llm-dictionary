# Acervo Desktop: what may come

The Mac app that carries its own server is built: [`../desktop.md`](../desktop.md) is its reader's page,
[`../operations/deployment.md`](../operations/deployment.md) ("Acervo Desktop") is how it is built, and
[`../architecture/server.md`](../architecture/server.md) ("Standalone") is how it starts and stops.

**Goal.** Download, open, use. Someone who wants sync, or Acervo on a phone, chooses the self-hosted version.

## Perhaps

- **A small catalogue of clips**, ready-made, in place of the corpus.
- **Ready-made loops.** Those that come with a starter vocabulary already play.
- **Installing an update from inside the app.** It says that there is one and opens the download page. The
  self-hosted Mac app downloads and replaces itself (`macos/Sources/UpdateService.swift`), which could be shared.
- **Anki**, by connecting to a server somewhere else.

Photo capture stays out: it is for a phone or a tablet.
