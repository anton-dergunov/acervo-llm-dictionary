# Correct the text for Mandarin zh, ch, sh and r

**Status:** ready to build. Small: texts only, no design. Found on 29 Dec 2026 while the same sounds were described for
another app.

## What is wrong

In `web/src/ipa/symbols.json` the four pinyin rows `zh`, `ch`, `sh` and `r` say that the tip of the tongue is "curled
back". In Mandarin it is not. The tip is raised to just behind the gum ridge, and the sounds are called retroflex by
tradition:

- [Li, Chen & Xiong 2017](https://doi.org/10.1017/S0025100317000287) on Tianjin Mandarin, after Lee & Zee and Ladefoged
  & Wu: apical post-alveolar.
- [Wikipedia, Standard Chinese phonology](https://en.wikipedia.org/wiki/Standard_Chinese_phonology): apical, not
  subapical, "and so are considered by some authors not to be truly retroflex".

Some teaching pages do say "curls back a bit", which is where the wording comes from. A learner who follows it literally
puts the tongue too far back.

## What to write

| Row | New `how` |
| --- | --- |
| `zh` | Like "j" in "judge" with the tongue tip raised to just behind the gum ridge, not curled over. No puff of air. |
| `ch` | Like "ch" in "church" with the tongue tip raised to just behind the gum ridge, not curled over, and a strong puff of air. |
| `sh` | Like "sh" in "shoe" with the tongue tip raised to just behind the gum ridge, not curled over, which makes it sound darker. |
| `r` | Like "sh" with the voice on: the tongue tip raised to just behind the gum ridge, touching nothing, the lips not rounded. Some speakers let it buzz like the "s" in "measure". |

The rows of the IPA symbols keep "curled back": that is right for the symbols in general (`ʈ ɖ ɳ ɽ ɭ`, and `ʂ ʐ ʈʂ ɻ` in
other languages). But the panel shows the last four for Mandarin words too. Where their `heard` line names Mandarin, add
that the tip is only raised there. Example for `ʂ`: "Mandarin sh, as in 书 shū (book), with the tip only raised; Russian
ш, as in шар (ball)."

## Done when

- The four rows and the four `heard` lines are changed.
- `tests/unit/test_ipa_table.py` passes.
- "Fact-check" in `experiments/ipa-sounds/README.md` names the correction and its sources.
