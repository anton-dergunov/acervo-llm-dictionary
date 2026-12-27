# Map embeddings: which provider models can draw the meaning map

Serves the meaning map ([`docs/features/meaning-map.md`](../../docs/features/meaning-map.md)): Acervo Desktop cannot carry
the server's own encoder, because it needs PyTorch, and a self-hosted server should be able to choose a provider too.

## The question

Which embedding model should each provider offer for the map, is it good enough, and what does drawing one map cost in
time and allowance? The server's `multilingual-e5-small` marks the minimum: its map is the one the owner has used and
found good enough. It was not assumed to be the best.

## Method

Six starters (Spanish, English, Chinese, Russian, Japanese, Arabic; 677–806 meanings each) and the owner's 1,547 Spanish
meanings, embedded as the application does it (`meaning/text.sense_text`) and laid out by its own `meaning/layout.py`.
The starters share one set of 16 topics, which are the labels, so no model's answer is taken as right.

**The score**: of the ten closest meanings of other words, how many share a subject with this one, on the map
(`mapSubject`) and between the vectors (`nearSubject`). It is averaged over words, with a bootstrap over words.

**The score was corrected once, after looking at the maps.** Some topics are not subjects: "Actions" holds the verbs,
"Describing" the adjectives, and "Misc" anything. Counting them rewards a map for sorting words by grammar, which put
Gemini far ahead for islands of verbs and nouns. The two scores without them are what the choice rests on. The first
version stays in `scores.json` (`near`, `map`), beside `grammar`: how many of the ten closest are the same part of speech.

```bash
.venv/bin/python experiments/map-embeddings/probe.py free|limits|same
.venv/bin/python experiments/map-embeddings/embed.py ARM [VOCABULARY …]
.venv/bin/python experiments/map-embeddings/score.py     # scores.json
.venv/bin/python experiments/map-embeddings/choose.py    # choices.json: the pairs compared directly
.venv/bin/python experiments/map-embeddings/page.py      # out/maps.html, the maps side by side
```

## Results (27 Dec 2026)

Of the ten closest on the map, the share with the same subject (`mapSubject`):

| | own Spanish | es-ES | en-US | zh-CN | ru | ja-JP | ar |
|---|---|---|---|---|---|---|---|
| chance | 0.12 | 0.09 | 0.09 | 0.09 | 0.10 | 0.09 | 0.10 |
| `multilingual-e5-small`, on the server | 0.36 | 0.58 | 0.59 | 0.67 | 0.60 | 0.65 | 0.58 |
| **`qwen3-embedding-0.6b`**, Cloudflare, told the task | 0.51 | 0.64 | 0.66 | 0.76 | 0.69 | 0.70 | 0.72 |
| the same, told nothing | 0.34 | 0.57 | 0.61 | 0.64 | 0.59 | 0.60 | 0.40 |
| `bge-m3`, Cloudflare | 0.35 | 0.55 | 0.59 | 0.65 | 0.63 | 0.60 | 0.46 |
| **`gemini-embedding-2`**, told the same task | 0.47 | 0.67 | 0.69 | 0.74 | 0.72 | 0.73 | 0.72 |
| the same, Google's "clustering" | 0.54 | 0.63 | 0.68 | 0.67 | 0.73 | 0.66 | 0.68 |
| `gemini-embedding-001`, "clustering" | 0.43 | 0.66 | 0.66 | 0.68 | 0.71 | 0.68 | 0.68 |

- **Saying what the task is matters more than which model it is.** Told to identify the topic or theme, Qwen3 goes from
  no better than the server's encoder to clearly better in every vocabulary.
- **The two chosen models are about equal**: 0.01 apart on average, each ahead somewhere.
- **`bge-m3` and untold Qwen3 drop sharply in Arabic**, well below the server's encoder.
- **Gemini sorts more by grammar**: in the starters about 90% of the closest are the same part of speech, against 70–76%
  for Qwen3 and 78–90% for the server's encoder.
- **768 numbers do as well as 3,072** for Gemini, and are a quarter of the storage.
- The wording was tried once, not tuned. It names the topic, which is close to what the score counts, and both models
  were given the same one.

### What a map costs

| | A starter (~750 meanings) | Limits met |
|---|---|---|
| Cloudflare | 3–6 s, 100 meanings to a request | none |
| Vertex | 6–7 s, about $0.006 | `gemini-embedding-2` takes one meaning to a request and answers only at `global`; `-001` takes 250, whatever its page says |
| Gemini API, free key | about 8 minutes, by the limit | **100 a minute and 1,000 a day count meanings, not requests**: 100 in one request spent the minute |

- One model gives the same vectors on Vertex and on the Gemini API (cosine 1.0), so the free key was only probed.
- `text-multilingual-embedding-002` was left after two starters: Vertex refused it again and again at one request at a time.
- The whole experiment spent $0.16.

## Files

| File | What it is |
|---|---|
| `scores.json` | Every arm and vocabulary, with intervals, alone and against the server's encoder |
| `choices.json` | The pairs compared directly on the same words |
| `timings.json` | Seconds, requests and tokens of every run |
| `out/` | Ignored: vectors, layouts, the page, and the private vocabulary, of which only totals are committed |
