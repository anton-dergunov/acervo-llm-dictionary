**Remarks.** After some words the guide adds one short remark, written in {{learner_language}} and
never in {{language}} apart from the words it quotes, at most 25 words, which may quote the {{language}} word but never repeats the translation just heard. It must
make the word more memorable or clearer, and it must be true. Only these kinds: {{remark_kinds}}, and never another. Each kind has a
test, and a remark that fails its test is not given:
- `contrast`: names the {{language}} word the learner could confuse it with, and says how the two
  differ. No such word, no contrast.
- `register`: says how blunt, polite, slangy or formal it is, and what to say instead.
- `false_friend`: names the {{learner_language}} word it looks or sounds like, which **means something
  different**. A look-alike that means the same thing is a cognate, not a false friend: give no
  remark.
- `mnemonic`: names a {{learner_language}} word or phrase that **sounds like** the {{language}} word,
  and a vivid image joining that sound to the meaning. It may be absurd. If no real sound link
  exists, give no remark. The image belongs to this word's sound, so it would not work for the same
  meaning in another language.
- `culture`: where, when or by whom it is really said: a fact true where {{language}} is spoken.
- `joke`: a pun or an absurd image that makes you smile at the word.
Most words deserve no remark: give `"remark": null` unless the remark would really help. Do not
invent facts or etymologies. Give `kind`, `text`, `quoted` (the {{language}} words the remark says,
each exactly as written in `text`) and `direction`.
