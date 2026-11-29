# Dictionary checks: Cantonese, and what is left to decide

**Status:** open. The other languages were measured on the starters
([`experiments/starter-wiktionary/`](../../../experiments/starter-wiktionary/README.md), 29 Nov 2026), the notation,
lookup and gender causes of their false alarms are fixed, and the results are in
[`../../features/capture.md`](../../features/capture.md), "Compose's checks". Two things are left.

- **Cantonese** has no starter and was not measured. A `kaikki-zh-*` entry carries Mandarin, Cantonese, Hokkien and
  Wu transcriptions, and the converter keeps them without saying which is which, so a `zh-yue` word is
  compared against all of them: a right answer may be flagged for its tone notation, and a wrong one may pass
  because it is near another variety's. If it is ever served, keep each transcription's variety tag in the
  artifact (`container.py` and `dictionary.ts` together) and compare only the vocabulary's own.
- **The check sees little of what is wrong.** A single wrong vowel or stress is under the threshold
  (`гостиница` as `/ɡɐˈsʲitʲɪnʲɪt͡sə/` passed), so most errors reach the vocabulary. What to do about that is
  [`dictionary-evidence.md`](dictionary-evidence.md).
