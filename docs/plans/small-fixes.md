# Small fixes

A small defect found later is added here, and each is deleted once fixed.

## Remove a clip channel

**Now.** A channel can be added and switched off, but not removed.

**Wanted.** Remove, on each channel, after a confirmation. It deletes the channel's downloaded captions from the server, because
it was asked for by hand. Clips already saved on words stay. A channel that is only missing from a list keeps its downloads.

**Waits for version 0.8.0 of `spoken-usage-retrieval`.** The route is written there: `DELETE /channels/{language}/{id}`, and
`removeChannel` in its client. The pin needs the checksums of the published release.

**What is left, here**

1. Pin 0.8.0 in `deploy/acervo/speech/pin.json` and `web/package.json` with its lock file, from the release's `SHA256SUMS`, then run
   `./scripts/fetch_speech.sh`.
2. Add the `DELETE` route to the allow-list in `src/acervo/api/routes/speech.py`, with the operator token, and its tests in
   `tests/unit/server/test_speech_proxy.py`. Add `removeChannel` to `web/src/clips.ts`.
3. Add a Remove button to each channel in `web/src/settings/ClipPanel.tsx`. It asks in place: "Remove Easy Spanish? Its downloaded
   captions are deleted. Clips saved on your words stay."
4. While an update runs, the corpus refuses with 409 `corpus_busy` and a sentence. Cause it, and check that the page and
   `admin log --failed` both show that sentence.
5. Change [`spoken-clips.md`](../features/spoken-clips.md) §10, and the line in [`deployment.md`](../operations/deployment.md) that says
   `data/speech-cache` is never deleted.

**Deploying it.** Coming from 0.6.1, the server also needs the steps of 0.7.0: rebuild the index at once, since clip search is
unavailable until that ends, then press Update now in Settings ▸ Clips.

```bash
docker exec acervo-speech-retrieval-1 speech-retrieval reindex
```
