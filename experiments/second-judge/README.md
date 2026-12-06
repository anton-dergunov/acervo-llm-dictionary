# Second judge: how often was the first judge wrong?

**Question.** The starters' first judge (Gemini Argon, [`../compose-judge/`](../compose-judge/README.md))
raised 3,613 severity-3 claims and corrected the articles itself. It is the same model family as the
composer, and whoever corrects should not also judge the corrections
([`docs/plans/quality/article-quality.md`](../../docs/plans/quality/article-quality.md) §5). How many
of its serious claims, or the corrections made for them, are wrong?

**Answer (3 Dec 2026).** Very few. A judge from another family (Claude Sonnet 5.5) agreed with
**190 of 200** sampled claims. The session read the 10 disagreements, and only **2** are real errors of
the first judge (1%, roughly 0.1–3.6% at 95%). The second judge was itself wrong on about half of its
disagreements. A full run over every claim would not pay for itself, so none was made.

## Method

- **Sample** (`sample.py`): 10 claims per vocabulary, at random, from the 2,563 non-IPA severity-3
  claims in corrected articles. IPA claims (1,048) are left out because the Wiktionary and eSpeak NG
  pass checked those fields after the judge ran
  ([`../starter-wiktionary/`](../starter-wiktionary/README.md)). A packet holds the claim, the
  original part from the compose file's `draftBefore`, and what the correction made of it (a sense
  is followed through its `was`). `packets.jsonl` has all 200.
- **Judge** (`prompt.md`, `run.py`): per claim, one of `right`, `not_true` (the original stands),
  `fixed_wrongly` (with the right text) or `unsure`. Batches of 25 go through `claude -p` on a
  subscription, using the minimum context: no tools, no MCP, no setting sources, an empty working
  directory, and `prompt.md` as the whole system prompt. 8 calls, 69k tokens in and 31k out, about
  $0.57 at API prices. Each call also makes an ~8k-token Haiku call of Claude Code's own (about 1%
  of the cost). A 25-claim pilot was read first, and the prompt stayed as it was.
- **Read** (`report.py --full`): the session read every disagreement and judged it itself. Spanish,
  English, Russian, French, Italian, Portuguese and German are within its reach; the rest were
  checked against what the claim and reply cite.

## Results

| Verdict | n | Weighted share of the 2,563 claims |
| --- | ---: | ---: |
| right | 190 | |
| not_true | 4 | 1.9% |
| fixed_wrongly | 3 | 1.5% |
| unsure | 3 | 1.5% |

Weighting is by each vocabulary's share of the claims. No category or vocabulary stands out:
note.false 5 of 74, sense.wrong 3 of 33, example.unnatural 0 of 26, sense.missing 0 of 16, pt-BR 3 of
10 (none of them a first-judge error, below), every other vocabulary 0 or 1 of 10.

**The 10 disagreements, as the session reads them:**

| Article | Second judge | Session |
| --- | --- | --- |
| ko-KR 열쇠, note | fixed wrongly: [열쎼] is not a pronunciation | **First judge wrong.** Fixed: [열쐬] or [열쒜] (`fixes.json`) |
| el-GR κάθομαι, sense "to live" | not true: *Πού κάθεσαι;* is "where do you live?" | **First judge wrong.** The colloquial sense was removed. Restored by hand (`handFixed` in its compose file), matched to the concept *live* |
| nl-NL vergeten, note | fixed wrongly: no zijn/hebben distinction | First judge right: the correction follows the standard grammar (zijn for memory, either for leaving behind) |
| pt-BR estar, note | fixed wrongly: fixed places take estar | First judge right: Portuguese says *Onde é / fica o banco?* |
| pt-BR rico, sense "tasty" | not true | First judge right: "tasty" is *gostoso*; *rico* is "rich" in food |
| pt-BR pesado, note | unsure | First judge right enough: "annoying" is *chato* |
| hi-IN पहनना, translation | not true | Either way: the corrected example (*पहनी है*) is right |
| ru до свидания, note | not true: свидаться exists | Either way: the new note is right, and the old one was not wrong |
| tr-TR tuvalet, sense "grooming" | unsure | Either way: the dictionary sense is dated; removing it is fine for A2 |
| zh-CN 土豆, reading | unsure | Either way: dictionaries give *tǔdòu*, speech says *tǔdou* |

## What it means

- The first judge's serious corrections can stand as they are. Two errors in 200 means about 25 among
  the 2,563 claims, scattered with no pattern a rule could catch. Finding them would mean reading
  every claim, at a cost far beyond their worth for an unreviewed A2 starter.
- A second judge disagreeing is no evidence by itself: half of its disagreements were its own
  mistakes. A cross-family check is only useful with a reader who can settle the disagreements.
- Running Claude through `claude -p` on a subscription works for a batch judge. It needs the
  context cut down by hand (`run.py`), because `--bare` accepts only API keys.

## Files

`sample.py`, `prompt.md`, `run.py`, `report.py`: the apparatus. `packets.jsonl` (the sample),
`replies.jsonl` (raw replies with usage), `verdicts.jsonl`, `run.log`, `fixes.json` (the 열쇠 fix,
applied with `../starter-wiktionary/fixes.py`'s `apply`, which marks it `handFixed`).
