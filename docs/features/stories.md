# Stories · a handful of words told back as an illustrated tale

A story takes one to eight of the owner's words — three by default, from the words on screen (never one set
aside) or the ones marked by hand — and returns four to six parts, each a paragraph, its translation and a picture,
read aloud in one voice. It is read as a deck. The package is `src/acervo/stories/`, which stands
alone on `acervo.models` like `images/`; `services/stories.py` is the binding layer; the job is
`work/story.py`. Whether the pipeline holds its shape was settled in
[`experiments/story-quality/`](../../experiments/story-quality/README.md); whether the stories are
*good* is the open question in [`../plans/quality/story-quality.md`](../plans/quality/story-quality.md).

---

## Asked for by a route, made by a job

`POST /stories` takes the word ids, a **kind** and a **style**, and an optional note in the owner's own
words (the "Anything else?" box), writes the story row, and queues a `story` job. The kinds are
tracked config (`config/story-types.yaml` — funny, historical, science, mystery, everyday and the
rest), the styles are the picture style table, and both are ids stored **on the story**, so Try again
writes the story that was asked for rather than quietly becoming a different one. The note is sent to
the writer only when present, and outranks the kind's direction but never the prompt's rules.

**The dialog is the loop dialog's frame** (`StoryDialog.tsx` on `MakeDialog.tsx`): the words drawn and
shown before they are sent, the unused first, with the same orders and the selection
([`loops.md`](loops.md) §2.12); the count as segments, one to eight, because a story's handful is eight
values and not a range; then **Parts**, how many the story is told in — the server's range, four to
six, starting on its default and remembered per device; then **Kind of story** and **Picture style**
as the loop dialog's carousels ([`loops.md`](loops.md) §2.18), each with **All** above it for the
whole catalogue as a grid. Neither has a sentence under the chosen picture but Surprise me's and To
suit the story's: a kind's brief and a style's are long directions to a model, not descriptions. The
styles keep one order whatever the kind, because a row that re-ordered itself when the row above it
changed looked as if it had scrolled with it; what a kind suggests is said instead, under To suit the
story ("For Mystery: Film noir, …"), which is what picks from those styles.

**The number of parts is kept on the story** (`stories.parts`), for `guidance`'s reason: Try again
writes a story of the length that was asked for. The writer is told the number, and a reply of any
other length is an unusable answer, so the next model in the chain is asked and the call log says
"4 parts were asked for, and the story has 3". A
style's tile is a sample of that style — one subject drawn with the style's own brief — and a kind's is
a vignette; both are `web/src/art/`, drawn by `scripts/draw_dialog_art.py`, and an id with none yet
shows its emoji or its initial, so a kind or style added to config still appears. The note is one line
until it is written in.

**The job is five steps, so four good ones survive a fifth that fails:**

| Step | Calls | Lane |
|---|---|---|
| `story.write` | one text call, hot (temperature 1.0), the whole story | text |
| `story.translate` | one text call, cold, the **whole** story at once, so a pronoun or a recurring name is translated consistently | text |
| `story.brief` | one text call covering **every part**, so a character keeps the same coat across four pictures | text |
| `story.draw` | one image call per part, all in the story's style | image |
| `story.audio` | the narration, below | audio |

**Its state is derived**, like a loop's: no parts means never written, a part with no `imageRef` is not
drawn, a part with no passages is not recorded. **Each of the first three steps skips itself when its
work is already in the graph** (`is_written`, `is_translated`, `is_briefed`), because Try again queues
every step again and the commonest failure is the last one — without the check a retry would write the
story a second time beside the first.

**One number in the interface.** `ProgressStrip.stripOf` collapses a story job to
`63% · Drawing picture 2 of 4`: the percentage first, from step weights and from the count
`story.draw` reports through the `progress` callable it is handed (`services/` does not know jobs
exist). The count is over every briefed part, so a retry carries on from what is already drawn and the
figure never runs backwards.

## Writing, and holding the writer to it

**The writer substitutes synonyms, and will report them as the word.** On the very first call, asked to
use `asombroso`, the model wrote a story without it and reported `sorprende` as the form it used. So the
forms it reports are verified against the text on the server, a word it could not work in is kept with
empty `forms` rather than dropped, and the prompt says so. `storyWords` records what the story was asked
to teach and the surface forms it actually used ([`../architecture/data-model.md`](../architecture/data-model.md)).

**Marks are found, not stored, in both languages.** `forms` are the surface forms the writer used, and
`translationForms` are the words of the translation that render each one, reported by the translator;
each is kept only where it is in what was written, and kept as the text spells it, so a stored form is
always verbatim in its text. `storySpans` searches for either.

**How a form is found.** Case, accents and the optional short vowels of Arabic and Hebrew (with
Arabic's tatweel) are left out of the comparison: the Arabic writer reported `عَائِلَة` for a text
saying `العائلة`, and an exact test lost the word. A Thai vowel or a Devanagari matra is spelling and
is compared. Only whole words are marked, so `pan` never lights up the middle of `panadería`, and the
browser's word segmenter (`Intl.Segmenter`) says where a word ends: a non-letter on both sides said
nothing in Thai, Chinese or Japanese, which are written without spaces, and marked none of the Japanese
and Chinese starters' words and 2 of the Thai's 18. A Korean word may be followed by its particle
(`고양이가`), and only the word is marked. An Arabic or Hebrew word may be preceded by what those
scripts write onto its front: the article `ال`, `و`, `ف`, `ب`, `ك`, `ل`, `س` (and `لل` for `ل` + `ال`),
or Hebrew's `ו ה ב כ ל מ ש`; the whole written word is marked, prefixes and all, because a bold run
starting inside an Arabic word breaks the joining of its letters. The Arabic starter's form `كلب`
stood in its stories mostly as `الكلب` and was not marked there. The segmenter's words are what count, so a one-character
Chinese word it joins to the next (`甜的`) goes unmarked, rather than marking `天` inside `今天`. The
server checks a form the same way as near as Python can without a segmenter (`stories/marks.py`): in a
script without spaces it finds a form wherever it is, so it accepts slightly more than the reader marks.
`write.is_form_of` also takes a word inflected at its front (Arabic `انتظر`, `ينتظر`). The second
is a garnish on a good translation, so `stories/translate.parse_reply` reads it leniently: a missing or
malformed field costs the mark and never the translation, which is not declared unusable and passed to
the next model over a highlight. Empty is ordinary and marks nothing.

The owner's standing rules (Settings ▸ Rules) are appended to the write, translate and brief prompts,
and not to narration, which may not change a word.

### What to expect from the writer

A story is as good as the text model that writes it. Acervo was developed on the free Gemini
Flash-Lite models, and its stories are usable. They do have faults worth knowing about, measured in
[`experiments/writer-faults/`](../../experiments/writer-faults/README.md):

- **A plot that does not quite add up.** A mystery's clue is never used, a character disappears, or it
  is morning in one part and night in the next. A heading may name something the part does not hold.
- **An ending that stops rather than lands**, or a moral that follows from nothing.
- **Phrasing a native would not use**, translated word by word from English, and now and then a word
  in the wrong form or in another of its senses.

Most of these make a weaker story, not wrong language: the sentences are still ones you can learn
from. Language slips are rarer in widely used languages such as English and Spanish.

**A stronger model halves them.** On the same words, Gemini Flash made about half of Flash-Lite's
faults, and Pro a little fewer still, in every one of twenty languages. A story costs a few cents on
either. Four rounds of prompt changes did not move the stories measurably on Flash-Lite, and the
last did nothing measurable on Flash or Pro either, so the story prompt was kept as it was: the model,
not the prompt, is the lever. Put the strongest text model you have first in the text order
([`../providers.md`](../providers.md), "Orders"). Whatever the model, read a story once, and ask the
chat to fix a line that sounds off.

## Pictures that keep their characters

**A story's later pictures are drawn from its earlier ones, chosen by who and where, never by position**
(`stories/continuity.py`). A small text call labels the stored briefs with the characters each puts in
frame and the one place it is set in, as ids. Part *k* is sent the **first** picture of each returning
character and the **last** of its place — at most **two**, characters before the place, and none when
nothing recurs.

- **The first picture of a character**, because anchoring a face to the latest picture lets it drift
  further with every part; **the last of a place**, because a place is meant to carry what happened to it.
- **Nothing when nothing recurs**, which is what keeps a story about two inventors from giving the second
  man the first man's face.
- **The labels are a separate call** over briefs already written, not more fields in the brief prompt:
  asked for ids as well, the brief writer stopped restating the cast, which a part drawn with no
  references depends on. The call is opportunistic — if it fails the story is drawn without references.
- **Whether a model can take references is its family's fact** (`image.references` in
  `models/families.py`); a pair without it is sent the plain brief. For Vertex Gemini, references go over LiteLLM's chat route, since
  `image_generation` takes no image there; Cloudflare's FLUX.2 klein takes up to four in its own multipart
  request, each shrunk under 512 pixels a side, the most it accepts. `prompts/acervo_story_reference.md` puts the
  picture first and the references second, because a conditioned photograph came out matching and
  stiffer the other way round.
- **Settings ▸ Stories** chooses `all` (the default), `artwork` (every style not marked
  `photographic: true`), or `off`. Measured blind in
  [`experiments/story-picture-reference/`](../../experiments/story-picture-reference/): references won
  8–0 in drawn and painted styles and lost 4–0 in the photoreal one on the first run, and with the
  reference prompt reordered won 7–0 with 3 ties in photographic styles on the second.
- **The pair that drew a story's first picture is moved to the head of the chain** for the rest, read
  back off the graph, and stepped over like a pinned voice when it is busy.

## Read aloud in one voice, one file to a passage

The recording is columns on `storyParts` — the voice that read it and a list of passages — rather than a
`pronunciations` row, for the reason a picture is not one: a pronunciation must name a word, and a part
is not a word. No passages is *not recorded*.

**With a directed voice**, one text call per part (`stories/narrate.py`, `prompts/acervo_story_narrate.md`)
cuts it into passages with a direction each, and one call to the voice per passage
(`prompts/acervo_pronounce_story.md`: a narrator, not "in the moment"). **With a clear voice**, one
passage covers the whole part, so the shape is the same either way and there is simply nothing to tap
below it. A directed story is read by whoever reads the expressive order, which is only voices that take a
direction — the rule every spoken thing follows
([`pronunciation.md`](pronunciation.md)), not one of the story's own. Where none can be reached, the
part is read whole in one call and no segmentation call is made: passages exist to carry a direction,
and four plain calls would cost four times one. If the directed voices run out partway through a part,
the passages still to record are read by the plain order one at a time, keeping their breaks and
carrying no direction; that is simpler than throwing the passages away and re-reading the part.

- **The model is never trusted with the words.** `narrate.tile` finds each returned passage in the
  original, in order, and whatever it left out, changed or reworded stays in the story as a passage with
  no direction — so what is spoken always joins back to the text exactly. A punctuation mark matches
  any other, one for one, because the words are what is checked and the text's own mark is what is
  spoken: Flash Lite ended every Hindi sentence with `。` where the text had `।`, and every passage of
  a Hindi part went unfound until it did.
  [`experiments/story-audio-segmentation/`](../../experiments/story-audio-segmentation/) measured 25 clean
  answers in 25; `tile` is why the 26th would not be a wrong sentence.
- **Each passage is its own file, and nothing is ever seeked.** A browser seeks a compressed stream to a
  page boundary — a second, in the Ogg that libsndfile writes — and reports the position that was asked
  for rather than the one it gave, so a passage inside a joined file starts a word or two late or early
  with no way to detect it. A file that begins where the passage begins cannot be wrong, and playing from
  a passage to the end of a part is a queue of files.
- **The voice is fixed per story.** `services/story_audio` pins the first recorded part's (provider,
  model, voice), because a story that changed speaker between paragraphs would be worse than one that
  failed. But **a pinned voice is a preference, not a cage**: a pair that refuses for a reason that passes
  — a quota, an outage, a dropped connection — is stepped over and the next records the rest, since
  insisting cost a real story three silent parts on a free row whose allowance had gone. A rejected
  credential is raised instead.
- **A passage already paid for is never bought twice.** Masters go into the same content-addressed take
  store a loop uses, and a retry probes it for every pair the order offers, because a part is written
  only once all its passages exist and a tier of ten calls a day cannot afford to record the first two
  again.
- **A passage sent a direction is listened to before it is kept**, by the server's Whisper
  (`acervo.hearing`, `added`): three words heard outside its own stretch, or six characters in a script
  written without spaces, and it said more than it was given. A voice that takes a direction is a
  language model, and it does this two ways: it finished the fragment «Sin mostrar ningún temor,» with a
  sentence of its own once, and the fallback voice, `gemini-2.5-flash-tts`, read its direction aloud on
  that fragment in 8 takes of 10 and on a whole sentence in 3 of 10. Such a take is **recorded once more**
  by the same voice; if that one says too much as well, the passage is **joined to the next** (the last,
  to the one before) in the first one's direction and recorded as one passage and one file, so the part
  still plays each sentence once; if even that says too much it is kept, because a word too many is
  better than a silent part. Each step is a `story-audio … result=said-more remedy=…` line in
  `admin log --failed`. The voice prompt is not reworded for it: of five templates tried on both voices,
  none beat the one shipped, and with no accent chosen the fallback fails the fragment in 9 or 10 of 10
  under each of the three tried, while whole sentences mostly come through — the fragment is the trigger, which is why
  joining is the remedy. What the check does not catch is a direction said *instead of* a passage's first
  words («Tenso y dramático, y vio…», 1 take in 40 on the fallback with no accent): a rule for missing
  words fired as often on lines Whisper simply could not follow. The segmenter is not told to stop cutting a sentence at a comma: seven of the
  eight passages it cut mid-sentence were read correctly, and a rule about punctuation would hold for
  some scripts and not others. A take found in the take store is heard like a new one, so recording a
  part again replaces a bad passage rather than reusing it
  ([`experiments/story-fragments/`](../../experiments/story-fragments/README.md)).
  A transcript in a script the passage does not use cannot be compared with it, so the check counts as
  not run (`result=unchecked check=OtherScript: …`) and the take is kept: Whisper, told Hindi, writes
  what it hears in Urdu's script, and every Hindi passage was otherwise "said more" and recorded three
  times.
- The job step and `POST /stories/{id}/parts/{part}/audio` are the **same function** (`narrate_part`):
  the step reads the `stories` switch in the pronunciation settings (on by default) and the route is
  what runs when it is off. Settings ▸ Stories writes the stories delivery order and that switch.
- **A part's words are corrected by hand** with `PUT /stories/{id}/parts/{part}`
  (`services/stories.edit_part`): its text, translation and headings, as a new revision stating the
  one it was edited from, refused while the story's job runs. The picture and the recording are left
  alone; the passages no longer join to the new text, so the reader shows the part unrecorded until
  `POST …/audio` reads it again, which keeps the story's voice and records only the passages that
  changed. Marks follow the text as long as a word's form is still in it; a correction that changes
  the form sends the new one in `forms` (it must be where the reader would mark it), and a word that
  lost its mark is answered as `unmarked`. A sent form is trusted, not checked for a shared stem as the
  writer's are: that check catches a model naming a synonym, and its known misses (a hollow verb,
  `طَارَ` → `تَطِيرُ`; a short stem, `πετώ` → `πετά`) are where hand corrections land. No interface sends it
  yet: the starters' corrections do ([`starter-vocabularies.md`](starter-vocabularies.md)).
- `python -m acervo.admin stories show <id>` prints a story's parts, passages and directions — the one
  way to see whether a passage carries its direction or an empty one.

## Carried in a bundle

A story travels in an export bundle beside the words it was made from — its text, its pictures and
its passages, one file each — and an import writes it back whole, in the same transaction as the
words it was made from (`services/story_import`), with no job and no model call. The format and the rules are
[`export.md`](export.md) ("What a bundle holds", "Import"); it is how the starter vocabularies carry
theirs ([`starter-vocabularies.md`](starter-vocabularies.md)).

## The list

The stories list is the loops list ([`loops.md`](loops.md) §2.20): the word list's head with the orders
— Recent, Hardest, Rarest, Least played — starred stories first and archived ones folded at the foot,
the top bar's search searching the words in the stories, and the top bar's Add making one. A row keeps
the story's emoji as its badge and says how often it was read; a read is an opening that reaches the
second part. The reader's top line carries the star.

## The reader

**A story is read as a deck**, the same deck a word's cards are (`deck.tsx`): a native scroll-snap track,
so a swipe follows the finger and a trackpad scrolls it with no gesture code of its own; arrows beside the
column when the margin measures at least 100 px and under it otherwise; the arrow keys; the ivy leaf. The
layout follows the deck's own width (`@container deck`), never the window's: wide puts the picture beside
the words, narrow puts it above them with the free space split 1 : 1.618. The last page lists the words
the story was asked to teach, as the word list draws them, with the ones it could not work in dimmed
rather than dropped. The translation is hidden until asked for, and travels with the part, since a reveal
that waited on the network would not be a reveal.

**Playback** is `storyAudio.ts`, the third audio element, registered with the others so they stop each
other. The use it is designed for is a phone in a pocket: one tap, and it reads to the end.

- **A story plays part after part.** Each part's passages in turn, then the next part's; a part with
  no recording yet is recorded on demand on the way, as a tap on it always was. While a part plays the
  next part's passages are read too, so a locked phone goes on without asking the network for anything.
- **At the end, the loop player's two switches**, in its order: read it again, else **go on to the next
  story** in the list it was started from (in the order shown, archived ones left out), else rest with it
  still loaded, so play reads it again. Both are off by default and remembered on the device.
- **Pause is pause, and leaving is not stop.** Going back to the list, opening a word, locking the
  screen — none of them stops it, any more than they stop a loop; the bar, the rail's card and the lock
  screen are what it reads behind ([`loops.md`](loops.md) §2.13). It used to be "leaving is stop", which
  made the pocket impossible.
- **The reader follows the voice, and a swipe moves it.** The deck goes to the part being read, and to
  the next story when it begins; a swipe while it reads moves the voice to that part.
- **The controls are a footer**, the loop player's shape so the thing reached for never moves: a
  segment per part filling as it is read and a tap on one going there, the part before and the next,
  play, and the two switches. There is no scrubber: a passage is never seeked.
- **The lock screen** names the story and the part, with the part's picture as artwork; Previous and
  Next there move a part at a time, and Next from the last part goes on to the next story.

**A tap on a word looks it up and plays nothing** ([`look-up.md`](look-up.md)); the passage it is in is
the sheet's button, and a tap on anything else in a passage plays it. A passage touched while nothing of
the story sounds is played alone, and is not a read; touched while it sounds, the voice moves there and
reads on. `segmentSpans` cuts the marks at the passages and refuses passages that do not join to the
text, so a recording made from words since changed paints nothing. The sounding passage is tinted with a
background, never padding, weight or size. Recordings are kept on the device with the other clips, so a
story plays on a plane.
