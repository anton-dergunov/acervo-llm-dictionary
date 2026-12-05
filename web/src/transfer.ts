/**
 * Export and import of a whole vocabulary as a bundle of files.
 *
 * Three needs, one mechanism: surviving a schema change without losing curation, mirroring the
 * vocabulary into Obsidian (`docs/features/export.md`), and handing a vocabulary to someone else.
 * All three want the same thing — the words as files, in a representation that outlives the
 * database that produced them.
 *
 * A word file is exactly the document `yaml.ts` already writes, with its ids stripped. There is no
 * second format and no second parser: a bundle is read back through `parseArticle` and written
 * through `repository.saveArticle`, which is the one write path with the diffing, validation and
 * atomicity every other caller gets.
 *
 * Export is built from the replica alone, so it works with the server unreachable, like every other
 * read. Import is a sequence of ordinary writes, so it is online-only and fails loudly, like every
 * other write.
 */

import { Document, isScalar, isSeq, parse, Scalar, visit } from "yaml";
import { SCHEMA_VERSION } from "./api";
import { CEFR_LEVELS, type CefrLevel, type Lexeme, type Loop, type PronunciationTarget, type Story, type TopicInput, type Vocabulary, type VocabularyGraph, type VocabularyInput } from "./domain";
import { newId } from "./ids";
import { markdownFor } from "./markdown";
import type { AcervoRepository } from "./repository";
import { glossLanguagesFor, languageName, notesLanguageFor, presentationOf } from "./languages";
import { articleReader, lexemesIn, sensesOf, vocabularies } from "./selectors";
import { draftFor, parseArticle, yamlForDraft, YamlProblems, type ArticleDraft } from "./yaml";

/**
 * The layout: which files exist and what they are called. Versioned separately from
 * `schemaVersion`, which versions the records inside them, so a directory rename and a field rename
 * never have to be disentangled from one number.
 */
export const BUNDLE_FORMAT = "acervo-export/1";

export const MANIFEST_FILE = "acervo.yaml";
export const VOCABULARIES_FILE = "vocabularies.yaml";
export const TOPICS_FILE = "topics.yaml";
export const MARKDOWN_DIRECTORY = "markdown";
export const MEDIA_DIRECTORY = "media";
export const AUDIO_DIRECTORY = "audio";
export const CLIPS_FILE = "clips.yaml";
export const STORIES_DIRECTORY = "stories";
export const STORY_FILE = "story.yaml";
export const LOOPS_DIRECTORY = "loops";

const RESERVED = [MANIFEST_FILE, VOCABULARIES_FILE, TOPICS_FILE];

export interface BundleFile {
  path: string;
  text: string;
}

export interface ExportOptions {
  /** A vocabulary's id, or every vocabulary the replica holds. */
  vocabularyId: string | "all";
  markdown: boolean;
  /**
   * Whether to carry the picture files as well as the records that name them.
   *
   * Off by default and deliberately so. A bundle is a text archive you can read, and pictures are
   * regenerable by design — what must not be lost is the brief that produced one, and that is in
   * the word file either way. It is also the one export that is not offline-capable: the bytes come
   * from the server, or from this device's cache if it happens to hold them.
   */
  images: boolean;
  /**
   * Whether to carry the pronunciation clips, with who recorded each one.
   *
   * On by default, unlike pictures: a clip is a few kilobytes, and a voice you have listened to for
   * a month is worth keeping even though it could be recorded again. Like pictures, the bytes come
   * from this device where it has them and from the server where it does not.
   */
  pronunciations: boolean;
  /**
   * Whether to carry the stories made from these words, whole: the text, every part's picture and
   * every passage read aloud.
   *
   * On by default although a story is megabytes: it was written at temperature 1.0, so the same
   * story cannot be asked for twice, which makes it curation like a word rather than something
   * regenerable like a picture (`docs/features/export.md`, "What a bundle holds").
   */
  stories: boolean;
  /**
   * Whether to carry the loops made from these words: their records, the rendered track and what the
   * writer wrote for them.
   *
   * On by default, as stories are, though a loop is megabytes: a render took minutes and the
   * owner's voice allowance, a written format's lines cannot be had again, and a starter's loops must
   * play on a server without the generator's samples (`docs/features/export.md`, "What a bundle holds").
   */
  loops: boolean;
}

/* ── filenames ──────────────────────────────────────────────────────────
   The headword is the name, because a directory of ids is a directory nobody can read. */

const CYRILLIC: Record<string, string> = {
  а: "a", б: "b", в: "v", г: "g", д: "d", е: "e", ё: "e", ж: "zh", з: "z", и: "i", й: "y",
  к: "k", л: "l", м: "m", н: "n", о: "o", п: "p", р: "r", с: "s", т: "t", у: "u", ф: "f",
  х: "kh", ц: "ts", ч: "ch", ш: "sh", щ: "shch", ъ: "", ы: "y", ь: "", э: "e", ю: "yu", я: "ya"
};

function latinise(value: string): string {
  return value
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .split("")
    .map((character) => CYRILLIC[character] ?? character)
    .join("")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60)
    .replace(/-+$/, "");
}

/**
 * `la balsa` → `balsa`, `ponerse malo` → `ponerse-malo`, `суматоха` → `sumatokha`, `麻烦` → `mafan`.
 *
 * Named after the lemma rather than the headword, because the lemma is the dictionary form and the
 * headword carries the article — a directory named from headwords files half a Spanish vocabulary
 * under `el-` and `la-`. The parser already defaults the lemma to the headword, so it is always
 * there.
 *
 * A script with no Latin form falls back to the reading, which Chinese lexemes are already required
 * to carry and which is the pinyin — so the hardest case needs no dictionary and no guessing. One
 * with neither keeps the lemma in its own script (`약하다`, `正しい`, `سعيد`): a filename can hold
 * any letter, and a directory of `word-1` … `word-516` is the directory of ids this naming exists
 * to avoid.
 */
export function slugFor(lexeme: Pick<Lexeme, "headword" | "lemma" | "reading">): string {
  return latinise(lexeme.lemma) || latinise(lexeme.headword) || latinise(lexeme.reading ?? "")
    || ownScript(lexeme.lemma) || ownScript(lexeme.headword) || "word";
}

/** Letters, marks and digits in whatever script, everything else a hyphen. Marks stay: in Devanagari
 *  or Thai a vowel sign is part of the spelling, not an accent to strip. */
function ownScript(value: string): string {
  const kept = value
    .normalize("NFC")
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}]+/gu, "-")
    .replace(/^-+|-+$/g, "");
  return Array.from(kept).slice(0, 60).join("").replace(/-+$/, "");
}

/** What naming a word's files needs to know about it. */
export type NamedWord = Pick<Lexeme, "id" | "headword" | "lemma" | "reading">;

/**
 * One language's words in the order a bundle writes them, each with the base name of its files.
 *
 * Sorted before naming, so which of two colliding slugs gets the suffix never depends on the order
 * the words were stored in; deterministic, so re-exports are stable. Every file a bundle names after
 * its word — the word file, its pictures, its clips — takes the name from here.
 */
export function namedWords<T extends NamedWord>(lexemes: T[]): Array<{ lexeme: T; name: string }> {
  const taken = new Map<string, number>();
  return lexemes
    .slice()
    .sort((left, right) => left.lemma.localeCompare(right.lemma) || left.id.localeCompare(right.id))
    .map((lexeme) => {
      const base = slugFor(lexeme);
      const seen = taken.get(base) ?? 0;
      taken.set(base, seen + 1);
      return { lexeme, name: seen === 0 ? base : `${base}-${seen + 1}` };
    });
}

/** `spanish/picar.yaml`: a word file, in its vocabulary's directory (`BundleVocabulary.directory`). */
export const wordPath = (directory: string, name: string) => `${directory}/${name}.yaml`;

/** `media/spanish/picar-2.webp`: the picture of the second sense of `spanish/picar.yaml`. */
export const picturePath = (directory: string, name: string, senseIndex: number) =>
  `${MEDIA_DIRECTORY}/${directory}/${name}-${senseIndex + 1}.webp`;

/**
 * A vocabulary as a bundle carries it: its record, and the directory its words are filed under.
 * Named rather than numbered, so an archive opened in Finder says what is in it — `spanish/`,
 * `spanish-mexico-everyday-words/` — and two vocabularies of one language never share one.
 */
export type BundleVocabulary = VocabularyInput & { directory: string };

/**
 * Each vocabulary's directory: its name as a slug, numbered when two names make the same one. A name
 * with no Latin form keeps its own script, as a word's file name does (`slugFor`).
 */
export function directoriesFor(entries: Pick<Vocabulary, "language" | "displayName">[]): string[] {
  const taken = new Map<string, number>();
  return entries.map((entry) => {
    const name = entry.displayName ?? presentationOf({ ...entry, flag: null, region: null } as Vocabulary).name;
    const base = latinise(name) || ownScript(name) || latinise(entry.language) || "vocabulary";
    const seen = taken.get(base) ?? 0;
    taken.set(base, seen + 1);
    return seen === 0 ? base : `${base}-${seen + 1}`;
  });
}

/* ── writing ────────────────────────────────────────────────────────────*/

/** An instant must survive as the string it is, never as a parsed date. */
function quoted(value: string): Scalar {
  const node = new Scalar(value);
  node.type = Scalar.QUOTE_DOUBLE;
  return node;
}

function document(value: unknown): string {
  const node = new Document(value);
  // Short lists of plain values read better on one line, the way the article documents already
  // write `topics: [Food]`. Anything holding records keeps its block form.
  visit(node, (_key, item) => {
    if (isSeq(item) && item.items.length <= 8 && item.items.every(isScalar)) item.flow = true;
  });
  return node.toString({ lineWidth: 0, singleQuote: false, flowCollectionPadding: false });
}

/**
 * Ids leave, except the ones that mean something.
 *
 * Two kinds of id survive, and they are the same kind: a reference between two records **in this
 * file**. An example drawn from a sentence the owner supplied names its attestation, and a picture
 * names the example whose scene it draws. Drop either id and the lineage is gone, so both stay and
 * `remintIds` re-mints them on the way in — which is what keeps a bundle from depending on the
 * account it came from. Every other id is the database's private business: dropping them is what
 * lets a file be read as a new word, in any account, including a rebuilt one, where a stated lexeme
 * id would be refused.
 *
 * `imageRef` goes with the ids and is not a reference at all: it is a path on the server that drew
 * the picture, embedding a lexeme id that will not exist after import — keeping it imported a
 * live-looking reference to a file nobody has.
 *
 * `imageModelId` **stays**, and the distinction is worth stating: it is not a path, it is the name
 * of the model that drew this picture, which is a fact about the past exactly as an example's
 * `origin` and `modelId` are. Provenance travels in a bundle; server paths do not. `remintIds`
 * drops it again on the way in, because a row cannot name a rendering model with nothing rendered —
 * it is handed to the step that supplies the bytes instead.
 */
export function stripIds(draft: ArticleDraft): ArticleDraft {
  const forget = (image: ArticleDraft["images"][number]) => ({
    ...image, id: null, imageRef: null
  });
  return {
    ...draft,
    id: null,
    // A photo is a server path to a file the bundle does not carry, so it goes like a picture's
    // `imageRef` does — and an attestation that was only a photo, a sign with no sentence, has
    // nothing left to say without it.
    attestations: draft.attestations
      .filter((attestation) => attestation.text.trim())
      .map((attestation) => ({ ...attestation, photoRef: null, photoRegion: null })),
    senses: draft.senses.map((sense) => ({
      ...sense,
      id: null,
      images: sense.images.map(forget)
    })),
    images: draft.images.map(forget)
  };
}

/** The vocabularies an export carries, each with its directory, in the owner's order. */
function exported(graph: VocabularyGraph, options: Pick<ExportOptions, "vocabularyId">): Array<{ vocabulary: Vocabulary; directory: string }> {
  const all = vocabularies(graph);
  const directories = directoriesFor(all);
  return all
    .map((vocabulary, index) => ({ vocabulary, directory: directories[index] }))
    .filter(({ vocabulary }) => options.vocabularyId === "all" || vocabulary.id === options.vocabularyId);
}

function vocabularyContent(chosen: Array<{ vocabulary: Vocabulary; directory: string }>): BundleVocabulary[] {
  return chosen
    .map(({ vocabulary: entry, directory }) => ({
      directory,
      language: entry.language,
      definitionLang: entry.definitionLang,
      glossLangs: entry.glossLangs,
      notesLang: entry.notesLang,
      displayName: entry.displayName,
      flag: entry.flag,
      region: entry.region,
      level: entry.level,
      learnerNote: entry.learnerNote,
      order: entry.order
    }));
}

/**
 * Every topic, not only the ones this language uses. Topics are global in the model, and inventing
 * a per-language topic list here would invent a relationship the records do not have — a full
 * backup would also quietly lose the empty topics the owner deliberately created.
 */
function topicContent(graph: VocabularyGraph): TopicInput[] {
  return graph.topics
    .filter((topic) => !topic.deleted)
    .slice()
    .sort((left, right) => left.order - right.order || left.name.localeCompare(right.name))
    .map((topic) => ({ name: topic.name, icon: topic.icon, order: topic.order }));
}

/** One picture to carry: where it goes in the bundle, and the reference it comes from. */
export interface BundlePicture {
  path: string;
  reference: string;
}

/**
 * Which pictures a bundle would carry, named after the word file they belong to.
 *
 * Named rather than fetched, because this module has no transport and should not grow one:
 * `TransferPanel.tsx` owns the zip and the browser's file handling, and the bytes are its business.
 * The name pairs by eye with the word file — `es/picar.yaml` and `media/es/picar-1.webp` — which is
 * what makes an archive you can open in Finder worth having.
 *
 * Suffixed by sense order rather than by prompt id: a bundle carries no ids a human can use, and
 * "the second sense of picar" is a thing you can find in the word file.
 */
export function picturesIn(graph: VocabularyGraph, options: ExportOptions): BundlePicture[] {
  const articleOf = articleReader(graph);
  const pictures: BundlePicture[] = [];
  exported(graph, options).forEach(({ vocabulary, directory }) => {
    namedWords(lexemesIn(graph, vocabulary.id)).forEach(({ lexeme, name }) => {
      const article = articleOf(lexeme.id);
      if (!article) return;
      article.senses.forEach((entry, index) => {
        entry.images.forEach((image) => {
          if (!image.imageRef) return;
          pictures.push({ path: picturePath(directory, name, index), reference: image.imageRef });
        });
      });
    });
  });
  return pictures;
}

/** One clip to carry: where it goes in the bundle, and the reference its bytes come from. */
export interface BundleClip {
  path: string;
  reference: string;
}

/**
 * What a bundle says about one clip, beside the file. `target` and `text` are how it finds its
 * record again: a clip of a sentence belongs to whichever record says that sentence.
 */
export interface ClipEntry {
  file: string;
  target: PronunciationTarget;
  text: string;
  lang: string;
  emotion: string | null;
  providerId: string;
  modelId: string;
  voice: string | null;
}

const extensionOf = (reference: string) => reference.split(".").pop() || "mp3";

/** One thing a word says aloud, and the name its clip takes in a bundle. */
export interface SpokenField {
  target: PronunciationTarget;
  /** The record's id; null in a draft that names no stored entry. */
  id: string | null;
  text: string;
  name: string;
}

/** A word as far as its recordings go: what a stored article and a draft both say. */
export interface SpokenWord {
  id: string | null;
  headword: string;
  senses: Array<{ id: string | null; definition: string; examples: Array<{ id: string | null; text: string }> }>;
  attestations: Array<{ id: string | null; text: string }>;
}

/**
 * What a word says aloud, in its order, each under the name its clip takes — `headword`,
 * `definition-2`, `example-2-1`, `attestation-1` — so the directory can be browsed and played by ear.
 * Senses as given: an article's are already in order, and a draft's are sorted by the caller.
 */
export function spokenFields(word: SpokenWord): SpokenField[] {
  return [
    { target: "lexeme", id: word.id, text: word.headword, name: "headword" },
    ...word.senses.flatMap((sense, index): SpokenField[] => [
      { target: "sense", id: sense.id, text: sense.definition, name: `definition-${index + 1}` },
      ...sense.examples.map((example, position): SpokenField =>
        ({ target: "example", id: example.id, text: example.text, name: `example-${index + 1}-${position + 1}` }))
    ]),
    ...word.attestations.map((attestation, index): SpokenField =>
      ({ target: "attestation", id: attestation.id, text: attestation.text, name: `attestation-${index + 1}` }))
  ];
}

/** A recording to carry: where its bytes come from, and who made it. */
export type HeldClip = { reference: string } & Pick<ClipEntry, "lang" | "emotion" | "providerId" | "modelId" | "voice">;

/**
 * One word's clips and its `clips.yaml`, under `audio/<directory>/<slug>/` beside the word file of the
 * same slug. `find` answers the recording of a field's words, or nothing: only a clip that still says
 * what its record says is carried, since a stale one would import as current.
 */
export function wordClips(home: string, name: string, fields: SpokenField[],
                          find: (field: SpokenField) => HeldClip | undefined): { files: BundleFile[]; clips: BundleClip[] } {
  const directory = `${AUDIO_DIRECTORY}/${home}/${name}`;
  const clips: BundleClip[] = [];
  const entries: ClipEntry[] = [];
  fields.forEach((field) => {
    const clip = find(field);
    if (!clip) return;
    const file = `${field.name}.${extensionOf(clip.reference)}`;
    clips.push({ path: `${directory}/${file}`, reference: clip.reference });
    entries.push({
      file, target: field.target, text: field.text, lang: clip.lang, emotion: clip.emotion,
      providerId: clip.providerId, modelId: clip.modelId, voice: clip.voice
    });
  });
  return { files: entries.length ? [{ path: `${directory}/${CLIPS_FILE}`, text: document(entries) }] : [], clips };
}

/** Which clips a bundle would carry, and the per-word `clips.yaml` that describes them (`wordClips`). */
export function pronunciationsIn(graph: VocabularyGraph, options: ExportOptions): { files: BundleFile[]; clips: BundleClip[] } {
  const articleOf = articleReader(graph);
  const files: BundleFile[] = [];
  const clips: BundleClip[] = [];
  const live = graph.pronunciations.filter((clip) => !clip.deleted);

  exported(graph, options).forEach(({ vocabulary, directory: home }) => {
    namedWords(lexemesIn(graph, vocabulary.id)).forEach(({ lexeme, name }) => {
      const article = articleOf(lexeme.id);
      if (!article) return;
      const fields = spokenFields({
        id: lexeme.id, headword: lexeme.headword, attestations: article.attestations,
        senses: article.senses.map(({ sense, examples }) => ({ id: sense.id, definition: sense.definition, examples }))
      });
      const word = wordClips(home, name, fields, (field) => {
        const clip = live.find((one) => one.targetKind === field.target && one.targetId === field.id && one.text === field.text);
        return clip ? { ...clip, reference: clip.audioRef } : undefined;
      });
      files.push(...word.files);
      clips.push(...word.clips);
    });
  });
  return { files, clips };
}

/* ── stories ────────────────────────────────────────────────────────────
   A story is a directory beside the words it was made from: `stories/es/el-mercado/story.yaml`, its
   pictures `part-1.webp` and its passages `part-1-1.ogg` — a book that can be opened in Finder. */

/** One passage read aloud, as a bundle carries it: its words, the direction it was read with, its file. */
export interface BundlePassage {
  text: string;
  direction: string;
  file: string;
  durationSeconds: number;
}

/** One part of a story, as `story.yaml` writes it: the record's own fields, with file names for its media. */
export interface BundleStoryPart {
  heading: string | null;
  headingTranslation: string | null;
  text: string;
  translation: string;
  imagePrompt: string | null;
  /** The picture's file beside `story.yaml`, or null for a part never drawn. */
  picture: string | null;
  imageModelId: string | null;
  audioProviderId: string | null;
  audioModelId: string | null;
  audioVoice: string | null;
  passages: BundlePassage[];
}

/**
 * One word a story was asked to teach. `word` is the path of its word file in the same bundle, which
 * is how an import finds the word again; null when the bundle does not carry it (the word was deleted
 * after the story was written), and such a word is left out on the way in.
 */
export interface BundleStoryWord {
  word: string | null;
  sourceText: string;
  forms: string[];
  translationForms: string[];
}

/** A story as `story.yaml` holds it. No ids and no server paths; its number of parts is its list's. */
export interface BundleStory {
  title: string | null;
  titleTranslation: string | null;
  emoji: string | null;
  typeId: string | null;
  styleId: string | null;
  guidance: string | null;
  modelId: string | null;
  starred: boolean;
  archived: boolean;
  words: BundleStoryWord[];
  parts: BundleStoryPart[];
}

/** `stories/es/el-mercado/part-1.webp`: a file of a story, beside its `story.yaml`. */
export const storyPath = (directory: string, name: string, file: string) =>
  `${STORIES_DIRECTORY}/${directory}/${name}/${file}`;

/** Each story with the name of its directory: its title as a slug, numbered when two make the same one. */
export function namedStories<T extends Pick<Story, "id" | "title">>(stories: T[]): Array<{ story: T; name: string }> {
  const taken = new Map<string, number>();
  return stories
    .slice()
    .sort((left, right) => (left.title ?? "").localeCompare(right.title ?? "") || left.id.localeCompare(right.id))
    .map((story) => {
      const title = story.title ?? "";
      const base = latinise(title) || ownScript(title) || "story";
      const seen = taken.get(base) ?? 0;
      taken.set(base, seen + 1);
      return { story, name: seen === 0 ? base : `${base}-${seen + 1}` };
    });
}

/**
 * The stories a bundle carries, and the media to fetch for them. A story never written has nothing to
 * carry; one partly drawn or read carries what it has, and arrives that way.
 */
export function storiesIn(graph: VocabularyGraph, options: Pick<ExportOptions, "vocabularyId">): {
  stories: NonNullable<BundleContent["stories"]>;
  media: BundleClip[];
} {
  const stories: NonNullable<BundleContent["stories"]> = [];
  const media: BundleClip[] = [];
  exported(graph, options).forEach(({ vocabulary, directory }) => {
    const wordFiles = new Map(namedWords(lexemesIn(graph, vocabulary.id))
      .map(({ lexeme, name }) => [lexeme.id, wordPath(directory, name)]));
    const held = graph.stories.filter((story) => !story.deleted && story.vocabularyId === vocabulary.id);
    namedStories(held).forEach(({ story, name }) => {
      const parts = graph.storyParts
        .filter((part) => !part.deleted && part.storyId === story.id)
        .sort((left, right) => left.position - right.position);
      if (!parts.length) return;
      const words = graph.storyWords
        .filter((word) => !word.deleted && word.storyId === story.id)
        .sort((left, right) => left.position - right.position);
      stories.push({
        directory, name,
        story: {
          title: story.title, titleTranslation: story.titleTranslation, emoji: story.emoji,
          typeId: story.typeId, styleId: story.styleId, guidance: story.guidance, modelId: story.modelId,
          starred: story.starred, archived: story.archived,
          words: words.map((word) => ({
            word: wordFiles.get(word.lexemeId) ?? null, sourceText: word.sourceText,
            forms: word.forms, translationForms: word.translationForms
          })),
          parts: parts.map((part, index) => {
            const picture = part.imageRef ? `part-${index + 1}.${extensionOf(part.imageRef)}` : null;
            if (picture) media.push({ path: storyPath(directory, name, picture), reference: part.imageRef! });
            return {
              heading: part.heading, headingTranslation: part.headingTranslation, text: part.text,
              translation: part.translation, imagePrompt: part.imagePrompt, picture,
              imageModelId: picture ? part.imageModelId : null,
              audioProviderId: part.audioProviderId, audioModelId: part.audioModelId, audioVoice: part.audioVoice,
              passages: part.audioSegments.map((passage, position) => {
                const file = `part-${index + 1}-${position + 1}.${extensionOf(passage.audioRef)}`;
                media.push({ path: storyPath(directory, name, file), reference: passage.audioRef });
                return { text: passage.text, direction: passage.direction, file, durationSeconds: passage.durationSeconds };
              })
            };
          })
        }
      });
    });
  });
  return { stories, media };
}

/* ── loops ──────────────────────────────────────────────────────────────
   A loop is two files beside each other: `loops/es/comer-beber-dormir.yaml` and the track it
   describes, `comer-beber-dormir.mp3`, exactly as the render wrote it. */

/** One word of a loop and when its block is heard. `word` is its word file's path, as a story's is. */
export interface BundleLoopItem {
  word: string | null;
  sourceText: string;
  targetText: string;
  emotion: string | null;
  startSeconds: number;
  sourceRevealSeconds: number | null;
  targetRevealSeconds: number | null;
  endSeconds: number;
}

/** One line of a loop, in the order heard. `item` is the index of the word it belongs to, or null. */
export interface BundleLoopCue {
  group: number;
  kind: string;
  section: string;
  item: number | null;
  side: "source" | "target" | null;
  role: "native" | "guide";
  language: string;
  text: string;
  take: number;
  startSeconds: number;
  endSeconds: number;
}

/**
 * A loop as its `.yaml` holds it: the records' own fields with no ids and no server paths, the track
 * by file name, and the writer's script for a format that has one — so New music on the imported
 * loop says the same lines and asks no writer (`docs/features/loops.md` §2.18).
 */
export interface BundleLoop {
  format: string;
  switches: Record<string, boolean | string>;
  fallbackFrom: string | null;
  styleId: string | null;
  seed: number;
  engineVersion: string | null;
  bedFingerprint: string | null;
  track: string;
  durationSeconds: number | null;
  starred: boolean;
  archived: boolean;
  items: BundleLoopItem[];
  cues: BundleLoopCue[];
  script: Record<string, unknown> | null;
}

/** `loops/es/comer-beber-dormir.yaml`: a file of a loop, in its vocabulary's directory. */
export const loopPath = (directory: string, file: string) => `${LOOPS_DIRECTORY}/${directory}/${file}`;

/**
 * Each loop with the name its two files take: its first three words latinised and joined, as its
 * title starts, numbered when two make the same one.
 */
export function namedLoops<T extends Pick<Loop, "id">>(
  loops: T[], wordsOf: (loop: T) => string[]
): Array<{ loop: T; name: string }> {
  const taken = new Map<string, number>();
  return loops
    .map((loop) => {
      const words = wordsOf(loop).slice(0, 3).map((word) => latinise(word) || ownScript(word)).filter(Boolean);
      return { loop, base: words.join("-") || "loop" };
    })
    .sort((left, right) => left.base.localeCompare(right.base) || left.loop.id.localeCompare(right.loop.id))
    .map(({ loop, base }) => {
      const seen = taken.get(base) ?? 0;
      taken.set(base, seen + 1);
      return { loop, name: seen === 0 ? base : `${base}-${seen + 1}` };
    });
}

/** What the writer wrote for each loop, by its id: null for a format with no writer. */
export type LoopScripts = ReadonlyMap<string, Record<string, unknown> | null>;

/**
 * The loops a bundle carries, and their tracks to fetch. A loop never rendered has nothing to carry
 * and is left out, and so is one whose script could not be read (it is absent from `scripts`): a
 * loop carried without the lines it says would come back as one that asks the writer for others.
 */
export function loopsIn(graph: VocabularyGraph, options: Pick<ExportOptions, "vocabularyId">, scripts: LoopScripts): {
  loops: NonNullable<BundleContent["loops"]>;
  media: BundleClip[];
} {
  const loops: NonNullable<BundleContent["loops"]> = [];
  const media: BundleClip[] = [];
  exported(graph, options).forEach(({ vocabulary, directory }) => {
    const wordFiles = new Map(namedWords(lexemesIn(graph, vocabulary.id))
      .map(({ lexeme, name }) => [lexeme.id, wordPath(directory, name)]));
    const itemsOf = (loopId: string) => graph.loopItems
      .filter((item) => !item.deleted && item.loopId === loopId)
      .sort((left, right) => left.position - right.position || left.id.localeCompare(right.id));
    const held = graph.loops.filter((loop) => !loop.deleted && loop.vocabularyId === vocabulary.id
      && loop.audioRef && scripts.has(loop.id) && itemsOf(loop.id).length > 0);
    namedLoops(held, (loop) => itemsOf(loop.id).map((item) => item.sourceText)).forEach(({ loop, name }) => {
      const items = itemsOf(loop.id);
      const index = new Map(items.map((item, position) => [item.id, position]));
      const track = `${name}.${extensionOf(loop.audioRef!)}`;
      media.push({ path: loopPath(directory, track), reference: loop.audioRef! });
      loops.push({
        directory, name,
        loop: {
          format: loop.format, switches: loop.switches, fallbackFrom: loop.fallbackFrom, styleId: loop.styleId,
          seed: loop.seed, engineVersion: loop.engineVersion, bedFingerprint: loop.bedFingerprint,
          track, durationSeconds: loop.durationSeconds, starred: loop.starred, archived: loop.archived,
          items: items.map((item) => ({
            word: wordFiles.get(item.lexemeId) ?? null, sourceText: item.sourceText, targetText: item.targetText,
            emotion: item.emotion, startSeconds: item.startSeconds, sourceRevealSeconds: item.sourceRevealSeconds,
            targetRevealSeconds: item.targetRevealSeconds, endSeconds: item.endSeconds
          })),
          cues: graph.loopCues
            .filter((cue) => !cue.deleted && cue.loopId === loop.id)
            .sort((left, right) => left.position - right.position)
            .map((cue) => ({
              group: cue.group, kind: cue.kind, section: cue.section,
              item: cue.loopItemId ? index.get(cue.loopItemId) ?? null : null,
              side: cue.side, role: cue.role, language: cue.language, text: cue.text, take: cue.take,
              startSeconds: cue.startSeconds, endSeconds: cue.endSeconds
            })),
          script: scripts.get(loop.id) ?? null
        }
      });
    });
  });
  return { loops, media };
}

/**
 * What a bundle says, before it is files: its vocabularies and topics, and each word's document under
 * its vocabulary's directory and the name its files take (`namedWords`).
 *
 * Export fills it from the replica. The starter vocabularies fill it from the drafts their builder
 * composed (`web/scripts/starter-bundle.ts`), so a starter is byte for byte the bundle an export of
 * the same words would be, with no second writer of the layout.
 */
export interface BundleContent {
  exportedAt: string;
  vocabularies: BundleVocabulary[];
  topics: TopicInput[];
  words: Array<{ directory: string; name: string; draft: ArticleDraft }>;
  /** Each story under its vocabulary's directory and the name of its own (`storiesIn`). */
  stories?: Array<{ directory: string; name: string; story: BundleStory }>;
  /** Each loop under its vocabulary's directory and the name of its two files (`loopsIn`). */
  loops?: Array<{ directory: string; name: string; loop: BundleLoop }>;
}

/** The manifest, the vocabulary and topic records, and one file per word. */
export function bundleFiles(content: BundleContent): BundleFile[] {
  return [
    {
      path: MANIFEST_FILE,
      // No ownerId, no datasetId, no cursor: a bundle is not a replica, and a shared vocabulary
      // must not carry the account it came from.
      text: document({
        format: BUNDLE_FORMAT,
        schemaVersion: SCHEMA_VERSION,
        exportedAt: quoted(content.exportedAt),
        languages: [...new Set(content.vocabularies.map((entry) => entry.language))],
        counts: {
          vocabularies: content.vocabularies.length,
          topics: content.topics.length,
          lexemes: content.words.length,
          stories: content.stories?.length ?? 0,
          loops: content.loops?.length ?? 0
        }
      })
    },
    { path: VOCABULARIES_FILE, text: document(content.vocabularies) },
    { path: TOPICS_FILE, text: document(content.topics) },
    ...content.words.map(({ directory, name, draft }) => ({
      path: wordPath(directory, name),
      text: yamlForDraft(stripIds(draft))
    })),
    ...(content.stories ?? []).map(({ directory, name, story }) => ({
      path: storyPath(directory, name, STORY_FILE),
      text: document(story)
    })),
    ...(content.loops ?? []).map(({ directory, name, loop }) => ({
      path: loopPath(directory, `${name}.yaml`),
      text: document(loop)
    }))
  ];
}

/**
 * The bundle's text files. `scripts` holds what the writer wrote for each loop, read from the server
 * beforehand since no device keeps it; a loop it does not name is left out.
 */
export function exportBundle(
  graph: VocabularyGraph, options: ExportOptions, exportedAt: string, scripts: LoopScripts = new Map()
): BundleFile[] {
  const articleOf = articleReader(graph);
  const chosen = exported(graph, options);

  // No study state: review history is irreplaceable but it is not vocabulary, and it is backed up
  // with the Anki collection it belongs to (`docs/plans/backups.md`).
  const words = chosen.flatMap(({ vocabulary, directory }) =>
    namedWords(lexemesIn(graph, vocabulary.id)).flatMap(({ lexeme, name }) => {
      const article = articleOf(lexeme.id);
      return article ? [{ directory, name, draft: draftFor(article) }] : [];
    }));
  const markdown = options.markdown
    ? chosen.flatMap(({ vocabulary }) => markdownFor(graph, vocabulary, exportedAt)
      .map((file) => ({ path: `${MARKDOWN_DIRECTORY}/${file.path}`, text: file.text })))
    : [];

  return [
    ...bundleFiles({
      exportedAt,
      vocabularies: vocabularyContent(chosen),
      topics: topicContent(graph),
      words,
      stories: options.stories ? storiesIn(graph, options).stories : [],
      loops: options.loops ? loopsIn(graph, options, scripts).loops : []
    }),
    ...markdown,
    ...(options.pronunciations ? pronunciationsIn(graph, options).files : [])
  ];
}

/** `acervo-spanish-2026-11-20.zip`, or `acervo-all-…` for every vocabulary. */
export function bundleName(graph: VocabularyGraph, vocabularyId: string | "all", exportedAt: string): string {
  const chosen = vocabularyId === "all" ? null : exported(graph, { vocabularyId })[0];
  return `acervo-${chosen?.directory ?? "all"}-${exportedAt.slice(0, 10)}.zip`;
}

/* ── reading ────────────────────────────────────────────────────────────*/

export interface BundleProblem {
  path: string;
  message: string;
}

export interface BundlePlan {
  schemaVersion: number;
  vocabularies: BundleVocabulary[];
  topics: TopicInput[];
  /** Each word file, with the directory that says which of `vocabularies` it is in. */
  articles: { path: string; directory: string; draft: ArticleDraft }[];
  /** Word file path (`es/picar.yaml`) → the clips its `clips.yaml` describes. */
  clips: Map<string, ClipEntry[]>;
  /** Each `story.yaml`, with the directory that says which of `vocabularies` it is in. */
  stories: { path: string; directory: string; story: BundleStory }[];
  /** Each loop's `.yaml`, with the directory that says which of `vocabularies` it is in. */
  loops: { path: string; directory: string; loop: BundleLoop }[];
  problems: BundleProblem[];
}

/**
 * The only compatibility step in Acervo, and a deliberate exception to the rule against them.
 *
 * Everywhere else the current model simply replaces the old one, because there is nothing to
 * protect. A bundle is different: it is a file that has left the application and outlived the
 * schema it was written under, which is the entire reason it exists. So an easy adaptation — a
 * renamed field, a new one with a sensible default, an enum value that maps cleanly — belongs here,
 * in one function, rewriting the text before `parseArticle` ever sees it. Anything that is not easy
 * is refused and converted outside the application, and this function must never grow into a second
 * pipeline.
 *
 * Version 6 is readable as it stands. Version 7 added optional keys to a picture — the example it
 * anchors on, and the state the server keeps about drawing it — and a version 6 word file simply
 * does not carry them, which `readPrompt` already reads as "none" and "nothing attempted". Version
 * 8 added optional keys to an example — a clip's channel, its end, and the corpus segment it names
 * — and neither an older word file carries them, which `readExample` already reads as absent.
 * Nothing was renamed and nothing was removed in either step, so there is no text to rewrite: these
 * are versions being *accepted*, which is the cheapest form the exception takes and the one to
 * prefer.
 *
 * Version 9 added an optional `emoji` to a sense, which an older file simply lacks, and removed an
 * example's `approved`, which every older file carries and the reader now refuses as unknown. That
 * is the one rewrite here: the line is dropped from each word file. It carried no information —
 * nothing ever set it true — so there is nothing to carry forward.
 *
 * Version 10 added an optional `emotion` to an example, which an older file simply lacks, and removed
 * an example's `audioRef`, a pasted reference nothing ever generated. That line is dropped the way
 * `approved` is; a clip is its own record now, carried under `audio/` rather than in the word file.
 *
 * `clipsSearchedAt` is deliberately not in the format at all. It is state the server keeps, like a
 * picture's attempt counter, so an imported word arrives never-consulted. An import queues no
 * enrichment, so the clips are searched only if the owner later asks for that word.
 *
 * Note what is not here. A version 6 bundle carries no example ids, so a picture in one cannot name
 * the sentence it illustrates and does not get an anchor invented for it — matching by position or
 * by text would be a guess, and a wrong anchor puts the picture under the wrong sentence.
 */
const READABLE = new Set([SCHEMA_VERSION, 25, 24, 21, 20, 19, 14, 9, 8, 7, 6]);

/**
 * Version 15 gave a story part a recording. A story is not in a bundle and no word file changed, so
 * a version 14 bundle is read exactly as it stands — accepted, with nothing to rewrite, which is the
 * form of this exception to prefer. Without this line every bundle exported the day before would
 * have been refused for a change that has nothing to do with it.
 */
/*
 * Version 20 gave a vocabulary an accent. A version 19 bundle names none, and a vocabulary without
 * one is exactly what an absent `region` reads as, so it too is accepted as it stands.
 *
 * Version 21 gave a vocabulary a level and a note about its learner, and the same holds: a version
 * 20 bundle states neither, which is what an absent `level` and `learnerNote` read as.
 *
 * Version 22 folded a word's `learned`, `retired` and `suppressed` into one status, `aside`: each
 * meant the owner had put the word out of the way, so each reads as it.
 *
 * Version 25 let several vocabularies share a language, so a vocabulary names the directory its words
 * are under. Before it a bundle held at most one vocabulary per language, with its words under the
 * language's code, so each is given `directory: <its language>` — a new field whose value is certain,
 * not guessed.
 *
 * Version 26 added parts of speech (`pron`, `det`, `num`, `prep`, `conj`, `particle`). A version 25
 * bundle uses none of them, so it is read as it stands.
 */
function upgradeBundle(files: BundleFile[], from: number): BundleFile[] {
  if (from === SCHEMA_VERSION) return files;
  if (READABLE.has(from)) {
    const stripped = from <= 9;
    return files.map((file) => file.path === VOCABULARIES_FILE ? { ...file, text: withDirectories(file.text) }
      : isWordFile(file.path)
      ? {
          ...file,
          text: (stripped
            ? file.text
              .replace(/^[ \t]*approved:[ \t]*(?:true|false)[ \t]*\r?\n/gm, "")
              .replace(/^[ \t]*audioRef:.*\r?\n/gm, "")
            : file.text)
            .replace(/^status:[ \t]*["']?(?:learned|retired|suppressed)["']?[ \t]*$/gm, "status: aside")
        }
      : file);
  }
  throw new Error(
    `This bundle was exported from schema version ${from} and Acervo now uses version ${SCHEMA_VERSION}. `
    + "Convert its YAML files to the current shape and import it again."
  );
}

/** Version 25's adaptation: each vocabulary under the directory named for its language. Text that
 *  does not read as a list of records is left as it is, for `readRecords` to report. */
function withDirectories(text: string): string {
  let parsed: unknown;
  try { parsed = parse(text); } catch { return text; }
  if (!Array.isArray(parsed)) return text;
  return document(parsed.map((entry) => entry && typeof entry === "object" && !Array.isArray(entry)
    && typeof (entry as Record<string, unknown>).language === "string" && !("directory" in entry)
    ? { directory: (entry as Record<string, unknown>).language, ...entry }
    : entry));
}

/** macOS zips a folder as a folder. Strip the wrapper so a re-zipped export still reads. */
function unwrap(files: BundleFile[]): BundleFile[] {
  const roots = new Set(files.map((file) => file.path.split("/")[0]));
  if (roots.size !== 1) return files;
  const [root] = [...roots];
  if (files.some((file) => file.path === root)) return files;
  return files.map((file) => ({ ...file, path: file.path.slice(root.length + 1) }));
}

function isWordFile(path: string): boolean {
  if (RESERVED.includes(path)) return false;
  if (path.startsWith(`${MARKDOWN_DIRECTORY}/`)) return false;
  if (path.startsWith(`${MEDIA_DIRECTORY}/`)) return false;
  if (path.startsWith(`${AUDIO_DIRECTORY}/`)) return false;
  if (path.startsWith(`${STORIES_DIRECTORY}/`)) return false;
  if (path.startsWith(`${LOOPS_DIRECTORY}/`)) return false;
  if (!/\.ya?ml$/i.test(path)) return false;
  return path.split("/").length <= 2;
}

function readRecords<T>(
  files: BundleFile[], path: string, problems: BundleProblem[], read: (raw: Record<string, unknown>) => T
): T[] {
  const file = files.find((candidate) => candidate.path === path);
  if (!file) return [];
  let parsed: unknown;
  try { parsed = parse(file.text); }
  catch (error) {
    problems.push({ path, message: error instanceof Error ? error.message : "could not be read." });
    return [];
  }
  if (parsed === null || parsed === undefined) return [];
  if (!Array.isArray(parsed)) {
    problems.push({ path, message: "expected a list of records." });
    return [];
  }
  return parsed.flatMap((raw, index) => {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      problems.push({ path, message: `entry ${index + 1} is not a block of fields.` });
      return [];
    }
    try { return [read(raw as Record<string, unknown>)]; }
    catch (error) {
      problems.push({ path, message: `entry ${index + 1} ${error instanceof Error ? error.message : "is invalid."}` });
      return [];
    }
  });
}

const text = (value: unknown): string | null =>
  typeof value === "string" && value.trim() ? value.trim() : null;

/** A CEFR level as a bundle states it, or null for none or one that is not a level. */
const cefrLevel = (value: string | null): CefrLevel | null => {
  const level = value?.toUpperCase() ?? null;
  return level && (CEFR_LEVELS as readonly string[]).includes(level) ? level as CefrLevel : null;
};

const optional = (value: unknown): string | null => typeof value === "string" ? value : null;
const strings = (value: unknown): string[] =>
  Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
const records = (value: unknown): Record<string, unknown>[] =>
  Array.isArray(value) ? value.filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === "object" && !Array.isArray(item)) : [];

/** One `story.yaml`, or an error saying what it lacks. Lenient about what a story may lack, strict about its text. */
function readStory(source: string): BundleStory {
  const raw = parse(source) as unknown;
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new Error("is not a story.");
  const story = raw as Record<string, unknown>;
  const parts = records(story.parts).map((part, index): BundleStoryPart => {
    if (typeof part.text !== "string" || !part.text.trim()) throw new Error(`part ${index + 1} has no text.`);
    return {
      heading: optional(part.heading), headingTranslation: optional(part.headingTranslation), text: part.text,
      translation: optional(part.translation) ?? "", imagePrompt: optional(part.imagePrompt),
      picture: text(part.picture), imageModelId: optional(part.imageModelId),
      audioProviderId: optional(part.audioProviderId), audioModelId: optional(part.audioModelId),
      audioVoice: optional(part.audioVoice),
      passages: records(part.passages).flatMap((passage) => typeof passage.text === "string" && text(passage.file)
        ? [{ text: passage.text, direction: optional(passage.direction) ?? "", file: text(passage.file)!,
            durationSeconds: typeof passage.durationSeconds === "number" ? passage.durationSeconds : 0 }]
        : [])
    };
  });
  if (!parts.length) throw new Error("has no parts.");
  return {
    title: optional(story.title), titleTranslation: optional(story.titleTranslation), emoji: optional(story.emoji),
    typeId: optional(story.typeId), styleId: optional(story.styleId), guidance: optional(story.guidance),
    modelId: optional(story.modelId), starred: story.starred === true, archived: story.archived === true,
    words: records(story.words).map((word) => ({
      word: text(word.word), sourceText: optional(word.sourceText) ?? "",
      forms: strings(word.forms), translationForms: strings(word.translationForms)
    })),
    parts
  };
}

/** `stories/<directory>/<name>/story.yaml`, and nothing deeper or shallower. */
const isStoryFile = (path: string) => {
  const segments = path.split("/");
  return segments.length === 4 && segments[0] === STORIES_DIRECTORY && segments[3] === STORY_FILE;
};

const number = (value: unknown): number | null => typeof value === "number" && Number.isFinite(value) ? value : null;

/**
 * One loop's `.yaml`, or an error saying what it lacks. Strict about what playing it needs — a track,
 * a format, words with times — since a loop is stored as it was rendered and nothing fills a gap later.
 */
function readLoop(source: string): BundleLoop {
  const raw = parse(source) as unknown;
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new Error("is not a loop.");
  const loop = raw as Record<string, unknown>;
  const track = text(loop.track);
  if (!track) throw new Error("names no track.");
  const format = text(loop.format);
  if (!format) throw new Error("names no format.");
  const seed = number(loop.seed);
  if (seed === null) throw new Error("has no seed.");
  const items = records(loop.items).map((item, index): BundleLoopItem => {
    const start = number(item.startSeconds);
    const end = number(item.endSeconds);
    if (typeof item.sourceText !== "string" || start === null || end === null) {
      throw new Error(`word ${index + 1} has no text or no times.`);
    }
    return {
      word: text(item.word), sourceText: item.sourceText, targetText: optional(item.targetText) ?? "",
      emotion: optional(item.emotion), startSeconds: start, sourceRevealSeconds: number(item.sourceRevealSeconds),
      targetRevealSeconds: number(item.targetRevealSeconds), endSeconds: end
    };
  });
  if (!items.length) throw new Error("has no words.");
  const switches = loop.switches && typeof loop.switches === "object" && !Array.isArray(loop.switches)
    ? Object.fromEntries(Object.entries(loop.switches as Record<string, unknown>)
      .filter((entry): entry is [string, boolean | string] => typeof entry[1] === "boolean" || typeof entry[1] === "string"))
    : {};
  const script = loop.script && typeof loop.script === "object" && !Array.isArray(loop.script)
    ? loop.script as Record<string, unknown> : null;
  return {
    format, switches, fallbackFrom: optional(loop.fallbackFrom), styleId: optional(loop.styleId), seed,
    engineVersion: optional(loop.engineVersion), bedFingerprint: optional(loop.bedFingerprint), track,
    durationSeconds: number(loop.durationSeconds), starred: loop.starred === true, archived: loop.archived === true,
    items,
    cues: records(loop.cues).map((cue) => ({
      group: number(cue.group) ?? 0, kind: optional(cue.kind) ?? "", section: optional(cue.section) ?? "",
      item: number(cue.item), side: cue.side === "source" || cue.side === "target" ? cue.side : null,
      role: cue.role === "guide" ? "guide" : "native", language: optional(cue.language) ?? "",
      text: optional(cue.text) ?? "", take: number(cue.take) ?? 0,
      startSeconds: number(cue.startSeconds) ?? 0, endSeconds: number(cue.endSeconds) ?? 0
    })),
    script
  };
}

/** `loops/<directory>/<name>.yaml`, and nothing deeper or shallower. */
const isLoopFile = (path: string) => {
  const segments = path.split("/");
  return segments.length === 3 && segments[0] === LOOPS_DIRECTORY && /\.ya?ml$/i.test(segments[2]);
};

export function readBundle(input: BundleFile[]): BundlePlan {
  const problems: BundleProblem[] = [];
  const unwrapped = unwrap(input);

  const manifestFile = unwrapped.find((file) => file.path === MANIFEST_FILE);
  let schemaVersion = SCHEMA_VERSION;
  if (manifestFile) {
    const manifest = parse(manifestFile.text) as Record<string, unknown> | null;
    const format = text(manifest?.format);
    if (format && format !== BUNDLE_FORMAT) {
      throw new Error(
        `This bundle uses the ${format} layout and Acervo reads ${BUNDLE_FORMAT}. It cannot be imported as it is.`
      );
    }
    if (typeof manifest?.schemaVersion === "number") schemaVersion = manifest.schemaVersion;
  } else if (!unwrapped.some((file) => isWordFile(file.path))) {
    throw new Error(`This file does not look like an Acervo export — it has no ${MANIFEST_FILE} and no entries.`);
  }

  const files = upgradeBundle(unwrapped, schemaVersion);

  const vocabularyRecords = readRecords<BundleVocabulary>(files, VOCABULARIES_FILE, problems, (raw) => {
    const language = text(raw.language);
    if (!language) throw new Error("has no language.");
    const directory = text(raw.directory);
    if (!directory || directory.includes("/")) throw new Error("names no directory for its words.");
    const glossLangs = Array.isArray(raw.glossLangs)
      ? raw.glossLangs.filter((item): item is string => typeof item === "string" && item.trim().length > 0)
      : [];
    if (!glossLangs.length) throw new Error("has no gloss languages.");
    return {
      directory,
      language,
      definitionLang: text(raw.definitionLang) ?? language,
      glossLangs,
      notesLang: text(raw.notesLang) ?? glossLangs[0],
      displayName: text(raw.displayName),
      flag: text(raw.flag),
      region: text(raw.region)?.toUpperCase() ?? null,
      level: cefrLevel(text(raw.level)),
      learnerNote: text(raw.learnerNote),
      order: typeof raw.order === "number" ? raw.order : 0
    };
  });

  const topicRecords = readRecords<TopicInput>(files, TOPICS_FILE, problems, (raw) => {
    const name = text(raw.name);
    if (!name) throw new Error("has no name.");
    return { name, icon: text(raw.icon), order: typeof raw.order === "number" ? raw.order : 0 };
  });

  /* Word documents with no vocabulary list beside them — one handed over on its own — each go by
     their own language: the directory a word is in names nothing then. */
  const listed = files.some((file) => file.path === VOCABULARIES_FILE);
  const directories = new Set(vocabularyRecords.map((entry) => entry.directory));
  const articles = files
    .filter((file) => isWordFile(file.path))
    .sort((left, right) => left.path.localeCompare(right.path))
    .flatMap(({ path, text: source }) => {
      const directory = path.includes("/") ? path.split("/")[0] : "";
      if (listed && !directories.has(directory)) {
        problems.push({ path, message: `is in no vocabulary: ${VOCABULARIES_FILE} names no directory ${directory || "for words outside one"}.` });
        return [];
      }
      try {
        const draft = parseArticle(source);
        return [{ path, directory: listed ? directory : draft.language, draft }];
      }
      catch (error) {
        const message = error instanceof YamlProblems
          ? error.problems.map((problem) => problem.message).join("; ")
          : error instanceof Error ? error.message : "could not be read.";
        problems.push({ path, message });
        return [];
      }
    });

  const clips = new Map<string, ClipEntry[]>();
  files
    .filter((file) => file.path.startsWith(`${AUDIO_DIRECTORY}/`) && file.path.endsWith(`/${CLIPS_FILE}`))
    .forEach((file) => {
      const word = `${file.path.slice(AUDIO_DIRECTORY.length + 1, -(CLIPS_FILE.length + 1))}.yaml`;
      const entries = readRecords<ClipEntry>(files, file.path, problems, (raw) => {
        const target = text(raw.target) as PronunciationTarget | null;
        const said = typeof raw.text === "string" ? raw.text : null;
        const [fileName, lang, providerId, modelId] = [text(raw.file), text(raw.lang), text(raw.providerId), text(raw.modelId)];
        if (!fileName || !target || !["lexeme", "sense", "example", "attestation"].includes(target) || !said || !lang || !providerId || !modelId) {
          throw new Error("does not say which file, record, words and model it is.");
        }
        return { file: fileName, target, text: said, lang, emotion: text(raw.emotion), providerId, modelId, voice: text(raw.voice) };
      });
      if (entries.length) clips.set(word, entries);
    });

  /* Unlisted words stand for a vocabulary of their language with that language's defaults: the
     owner's own of it by default (`defaultTargets`), or a new one where they keep none. */
  const vocabularies = listed ? vocabularyRecords : [...new Set(articles.map((article) => article.directory))]
    .map((language, order): BundleVocabulary => ({
      directory: language, language, definitionLang: language, glossLangs: glossLanguagesFor(null, language),
      notesLang: notesLanguageFor(null, language), displayName: null, flag: null, region: null, level: null,
      learnerNote: null, order
    }));

  const stories = files
    .filter((file) => isStoryFile(file.path))
    .sort((left, right) => left.path.localeCompare(right.path))
    .flatMap(({ path, text: source }) => {
      const directory = path.split("/")[1];
      if (!vocabularies.some((entry) => entry.directory === directory)) {
        problems.push({ path, message: `is in no vocabulary: ${VOCABULARIES_FILE} names no directory ${directory}.` });
        return [];
      }
      try { return [{ path, directory, story: readStory(source) }]; }
      catch (error) {
        problems.push({ path, message: error instanceof Error ? error.message : "could not be read." });
        return [];
      }
    });

  const loops = files
    .filter((file) => isLoopFile(file.path))
    .sort((left, right) => left.path.localeCompare(right.path))
    .flatMap(({ path, text: source }) => {
      const directory = path.split("/")[1];
      if (!vocabularies.some((entry) => entry.directory === directory)) {
        problems.push({ path, message: `is in no vocabulary: ${VOCABULARIES_FILE} names no directory ${directory}.` });
        return [];
      }
      try { return [{ path, directory, loop: readLoop(source) }]; }
      catch (error) {
        problems.push({ path, message: error instanceof Error ? error.message : "could not be read." });
        return [];
      }
    });

  return { schemaVersion, vocabularies, topics: topicRecords, articles, clips, stories, loops, problems };
}

/* ── importing ──────────────────────────────────────────────────────────*/

/**
 * Where one of a bundle's vocabularies goes: a new vocabulary under `name`, or one the owner already
 * keeps in the same language, whose name it then takes (`docs/features/export.md`, "Import").
 */
export type ImportTarget =
  | { kind: "new"; name: string }
  | { kind: "existing"; vocabularyId: string };

/** What one of a bundle's vocabularies is called: its own name, else its language's. */
export function bundledName(entry: Pick<BundleVocabulary, "displayName" | "language">): string {
  return entry.displayName?.trim() || languageName(entry.language);
}

/**
 * Where each of a bundle's vocabularies goes until the owner says otherwise, by its directory: in as
 * a new vocabulary, named as the bundle names it. A starter arrives beside the owner's own words;
 * adding it to theirs is the other choice, always offered (`intoChoices`).
 */
export function defaultTargets(plan: Pick<BundlePlan, "vocabularies">): Map<string, ImportTarget> {
  return new Map(plan.vocabularies.map((entry) => [entry.directory, { kind: "new", name: bundledName(entry) }]));
}

/** The owner's vocabularies a bundle's vocabulary may be added to: those of its language. */
export function intoChoices(graph: VocabularyGraph, entry: Pick<BundleVocabulary, "language">): Vocabulary[] {
  return vocabularies(graph).filter((one) => one.language === entry.language);
}

/**
 * Why the choices made for a bundle cannot be imported, by directory; empty when they can.
 *
 * A new vocabulary may not take a name another one shows — one the owner keeps, or another the same
 * import adds — because two vocabularies of a language are told apart by nothing else. An interface
 * check, since a replicated collection carries no uniqueness rule, and asked of both transports
 * (`importBundle` refuses what this refuses).
 */
export function targetProblems(
  graph: VocabularyGraph, plan: Pick<BundlePlan, "vocabularies">, targets: ReadonlyMap<string, ImportTarget>
): Map<string, string> {
  const problems = new Map<string, string>();
  const kept = vocabularies(graph);
  const shown = new Map(kept.map((one) => [presentationOf(one).name.toLocaleLowerCase(), one]));
  const claimed = new Set<string>();
  plan.vocabularies.forEach((entry) => {
    const target = targets.get(entry.directory) ?? defaultTargets({ vocabularies: [entry] }).get(entry.directory)!;
    if (target.kind === "existing") {
      const into = kept.find((one) => one.id === target.vocabularyId);
      if (!into) problems.set(entry.directory, "The vocabulary chosen for it is no longer there. Choose another.");
      else if (into.language !== entry.language) {
        problems.set(entry.directory, `${presentationOf(into).name} is in ${languageName(into.language)}, and these words are in ${languageName(entry.language)}.`);
      }
      return;
    }
    const name = target.name.trim();
    const folded = name.toLocaleLowerCase();
    const owned = shown.get(folded);
    if (!name) problems.set(entry.directory, "Give the new vocabulary a name.");
    else if (owned) {
      problems.set(entry.directory, `You already have a vocabulary called ${presentationOf(owned).name}. `
        + (intoChoices(graph, entry).length ? "Give this one another name, or add it to yours." : "Give this one another name."));
    } else if (claimed.has(folded)) {
      problems.set(entry.directory, `Another vocabulary in this file is to be called ${name} too. Give this one another name.`);
    }
    claimed.add(folded);
  });
  return problems;
}

export interface ImportReport {
  vocabulariesAdded: number;
  topicsAdded: number;
  added: number;
  /** Pictures put back from the bundle's `media/` directory. */
  picturesRestored: number;
  /** Pronunciations put back from the bundle's `audio/` directory. */
  pronunciationsRestored: number;
  /** Stories put back from the bundle's `stories/` directory, and those the vocabulary already held. */
  storiesAdded: number;
  storiesSkipped: number;
  /** Loops put back from the bundle's `loops/` directory, and those the vocabulary already held. */
  loopsAdded: number;
  loopsSkipped: number;
  /** Words left out because the vocabulary they went in already held them, with that vocabulary's name. */
  skipped: { vocabulary: string; headword: string }[];
  failed: BundleProblem[];
  /** True when the run stopped early: the server went away, or the owner cancelled. */
  aborted: boolean;
}

export interface ImportSignal { cancelled: boolean }

/**
 * The bytes of one picture, and the model that drew it, on their way back into a word.
 *
 * A callback rather than a transport, so this module keeps holding neither: `TransferPanel.tsx`
 * owns the zip and the browser's file handling, and putting a picture back is the same act — and
 * the same route — as attaching one by hand.
 */
export type RestorePicture = (
  senseId: string,
  bytes: Uint8Array,
  drawnBy: string | null
) => Promise<void>;

/** `media/<language>/<slug>-<sense number>.webp` -> its bytes, as the zip holds them. */
export type BundlePictures = ReadonlyMap<string, Uint8Array>;

/** Put one clip back on the record it reads, with who recorded it. The same callback shape as a picture. */
export type RestoreClip = (target: PronunciationTarget, id: string, bytes: Uint8Array, entry: ClipEntry) => Promise<void>;

/** The bundle's clip files by path, and how to put one back — or nothing, when that was switched off. */
export interface BundleRecordings {
  files: ReadonlyMap<string, Uint8Array>;
  restore: RestoreClip;
}

/**
 * A finished story on its way to the server, with its words' ids in this account and its media as
 * bytes: what `POST /stories/import` takes, written there whole, rows and files together.
 */
export interface StoryUpload {
  vocabularyId: string;
  typeId: string | null;
  styleId: string | null;
  title: string | null;
  titleTranslation: string | null;
  emoji: string | null;
  modelId: string | null;
  guidance: string | null;
  starred: boolean;
  archived: boolean;
  words: Array<{ lexemeId: string; sourceText: string; forms: string[]; translationForms: string[] }>;
  parts: Array<Omit<BundleStoryPart, "picture" | "passages"> & {
    picture: Uint8Array | null;
    passages: Array<{ text: string; direction: string; audio: Uint8Array }>;
  }>;
}

/** Put one story back. The same callback shape as a picture or a clip. */
export type RestoreStory = (story: StoryUpload) => Promise<void>;

/** The bundle's story files by path, and how to put a story back. */
export interface BundleStories {
  media: ReadonlyMap<string, Uint8Array>;
  restore: RestoreStory;
}

/**
 * A finished loop on its way to the server, its words by their ids in this account and its track as
 * bytes: what `POST /loops/import` takes, written there whole, rows, track and script together.
 */
export type LoopUpload = Omit<BundleLoop, "track" | "items"> & {
  vocabularyId: string;
  items: Array<Omit<BundleLoopItem, "word"> & { lexemeId: string }>;
  track: Uint8Array;
};

/** Put one loop back. The same callback shape as a story. */
export type RestoreLoop = (loop: LoopUpload) => Promise<void>;

/** The bundle's tracks by path, and how to put a loop back. */
export interface BundleLoops {
  media: ReadonlyMap<string, Uint8Array>;
  restore: RestoreLoop;
}

const DISCONNECTED = "not connected to the server";

/**
 * Every id in a document is re-minted on the way in.
 *
 * An imported bundle must not depend on where it came from, and re-importing the same file twice
 * must not collide with what the first import created. Nulling the article id is also what makes
 * the document mean "a new word" to `saveArticle`, which is the only thing it can honestly mean in
 * a database that has never seen it.
 */
export function remintIds(draft: ArticleDraft): ArticleDraft {
  const minted = new Map<string, string>();
  const mint = (id: string | null) => {
    if (id) minted.set(id, newId());
  };
  draft.attestations.forEach((attestation) => mint(attestation.id));
  // A clip is the exception: its id is derived from its sense and the segment it quotes, so minting
  // a random one here would hand the destination account a row the clip search then writes again
  // under the derived id — one sense, one segment, two examples, and nothing failing. Leaving it
  // null lets `saveArticle` derive it against the sense this account just created.
  draft.senses.forEach((sense) => sense.examples.forEach((example) => {
    if (!example.clipRef) mint(example.id);
  }));
  // A reference to an id this file never stated cannot be honoured, so it becomes none rather than
  // pointing at whatever happens to hold that id in the destination account.
  const remap = (id: string | null) => (id ? minted.get(id) ?? null : null);

  const stripped = stripIds(draft);
  return {
    ...stripped,
    attestations: draft.attestations.map((attestation) => ({
      ...attestation,
      id: remap(attestation.id)
    })),
    senses: draft.senses.map((sense, index) => ({
      ...sense,
      id: null,
      examples: sense.examples.map((example) => ({
        ...example,
        id: remap(example.id),
        sourceAttestationId: remap(example.sourceAttestationId)
      })),
      images: stripped.senses[index].images.map((image) => ({
        ...image,
        exampleId: remap(image.exampleId),
        // The validator refuses a rendering model with nothing rendered, and the picture arrives
        // separately — so this is carried by `restoredPictures` and written with the bytes.
        imageModelId: null
      }))
    }))
  };
}

/**
 * An imported word is filed, never left in the Inbox.
 *
 * The Inbox holds what arrived without anyone reading it, which is why only unattended capture puts
 * a word there. A bundle is chosen from a file picker and applied on a button press, so nothing in
 * it arrived unread — and the bundles that exist were written when every captured word carried
 * `status: inbox`, so honouring the line files a whole vocabulary into a room it has to be emptied
 * out of one word at a time.
 *
 * Only `inbox` is rewritten. `aside` is curation the owner did, and a bundle is a backup of that; the
 * export still writes all three, and the asymmetry is the point — the file records what a word
 * *was*, this decides what it *becomes*.
 */
export function filed(draft: ArticleDraft): ArticleDraft {
  return draft.status === "inbox" ? { ...draft, status: "active" } : draft;
}

const key = (vocabularyId: string, headword: string) => `${vocabularyId}\n${headword.trim().toLowerCase()}`;

/**
 * Which of a bundle's words of one headword the vocabulary already holds. Homographs are words of
 * their own — *watch* the noun and *watch* the verb, or two verbs written 是 — so each word held
 * accounts for one in the bundle: one of its part of speech first, else whichever is left, since the
 * owner may have corrected the part of speech of a word they imported. What nothing accounts for is new.
 */
function accountedFor<T extends { pos: string | null }>(
  wanted: readonly T[], held: readonly { id: string; pos: string | null }[]
): Map<T, string> {
  const left = [...held];
  const found = new Map<T, string>();
  for (const word of wanted) {
    const same = left.findIndex((lexeme) => lexeme.pos === word.pos);
    if (same >= 0) found.set(word, left.splice(same, 1)[0].id);
  }
  for (const word of wanted) {
    const other = found.has(word) ? undefined : left.pop();
    if (other) found.set(word, other.id);
  }
  return found;
}

/**
 * Applies a bundle, one word at a time, through the one write path.
 *
 * A word already in the vocabulary it goes into is skipped rather than merged or duplicated: an import must
 * never cost you curation you did after the export, and the report says exactly what it left alone.
 * A word that fails is reported by file and the run continues — during the phase where the schema
 * moves, knowing which three of four hundred entries were refused is the whole value.
 *
 * **One run at a time in a window, and "already held" is asked of the replica at each word.** The
 * replicated collections carry no uniqueness constraint, so nothing on the server stops a second
 * copy. A run outlives the Settings window that started it, so reopening Settings could start a
 * second, and two runs deciding from lists taken when they started would each add every word. A
 * second run is refused, and the per-word check also skips what another tab's run has saved once a
 * pull has brought it in.
 */
export async function importBundle(...args: Parameters<typeof importOnce>): Promise<ImportReport> {
  if (importing) throw new Error(IMPORT_RUNNING);
  const [repository, plan, targets] = args;
  const [problem] = targetProblems(repository.snapshot(), plan, targets).values();
  if (problem) throw new Error(problem);
  importing = true;
  try {
    return await importOnce(...args);
  } finally {
    importing = false;
  }
}

export const IMPORT_RUNNING = "An import is already running in this window.";
let importing = false;

async function importOnce(
  repository: AcervoRepository,
  plan: BundlePlan,
  /** Where each of the bundle's vocabularies goes, by its directory (`defaultTargets`). */
  targets: ReadonlyMap<string, ImportTarget>,
  onProgress: (done: number, total: number) => void = () => {},
  signal: ImportSignal = { cancelled: false },
  pictures: BundlePictures = new Map(),
  restore: RestorePicture | null = null,
  recordings: BundleRecordings | null = null,
  stories: BundleStories | null = null,
  loops: BundleLoops | null = null
): Promise<ImportReport> {
  const report: ImportReport = {
    vocabulariesAdded: 0, topicsAdded: 0, added: 0, picturesRestored: 0, pronunciationsRestored: 0,
    storiesAdded: 0, storiesSkipped: 0, loopsAdded: 0, loopsSkipped: 0, skipped: [], failed: [], aborted: false
  };

  const snapshot = repository.snapshot();
  const live = <T extends { deleted: boolean }>(records: T[]) => records.filter((record) => !record.deleted);
  const kept = new Set(live(snapshot.vocabularies).map((entry) => entry.id));
  let order = Math.max(-1, ...live(snapshot.vocabularies).map((entry) => entry.order)) + 1;
  const topics = new Set(live(snapshot.topics).map((topic) => topic.name.trim().toLowerCase()));
  /** Each bundle directory's vocabulary in this account, once it has one. */
  const into = new Map<string, string>();
  /* Asked of the replica as it is now, never of the snapshot above: this run's own saves and
     whatever a pull brought in since it started both count. */
  const held = (identity: string) => repository.snapshot().lexemes
    .filter((lexeme) => !lexeme.deleted && key(lexeme.vocabularyId, lexeme.headword) === identity);

  const total = plan.vocabularies.length + plan.topics.length + plan.articles.length + plan.stories.length
    + plan.loops.length;
  let done = 0;
  const step = () => onProgress((done += 1), total);

  /** Only a lost server stops the run; a refused record is this record's problem, not the batch's. */
  const disconnected = (error: unknown) => error instanceof Error && error.message.includes(DISCONNECTED);
  const messageOf = (error: unknown) => error instanceof Error ? error.message : String(error);

  // Vocabularies and topics first: `saveArticle` resolves topics by name and refuses one it does
  // not hold, so a bundle would otherwise fail on every word that carries a new topic.
  for (const { directory, ...vocabulary } of plan.vocabularies) {
    if (signal.cancelled) return { ...report, aborted: true };
    const target = targets.get(directory) ?? { kind: "new", name: bundledName(vocabulary) };
    if (target.kind === "existing" && kept.has(target.vocabularyId)) {
      into.set(directory, target.vocabularyId);
    } else {
      try {
        const name = target.kind === "new" ? target.name.trim() || vocabulary.displayName : vocabulary.displayName;
        // Last in the owner's order, whatever order it had where it came from.
        const saved = await repository.saveVocabulary({ ...vocabulary, displayName: name, order: order++ });
        into.set(directory, saved.id);
        report.vocabulariesAdded += 1;
      } catch (error) {
        report.failed.push({ path: VOCABULARIES_FILE, message: `${vocabulary.displayName ?? vocabulary.language}: ${messageOf(error)}` });
        if (disconnected(error)) return { ...report, aborted: true };
      }
    }
    step();
  }

  for (const topic of plan.topics) {
    if (signal.cancelled) return { ...report, aborted: true };
    if (!topics.has(topic.name.trim().toLowerCase())) {
      try {
        await repository.saveTopic(topic);
        topics.add(topic.name.trim().toLowerCase());
        report.topicsAdded += 1;
      } catch (error) {
        report.failed.push({ path: TOPICS_FILE, message: `${topic.name}: ${messageOf(error)}` });
        if (disconnected(error)) return { ...report, aborted: true };
      }
    }
    step();
  }

  /** The bundle's words by headword and the vocabulary they go into: more than one where they are homographs. */
  const homographs = new Map<string, ArticleDraft[]>();
  for (const { directory, draft } of plan.articles) {
    const identity = key(into.get(directory) ?? "", draft.headword);
    homographs.set(identity, [...(homographs.get(identity) ?? []), draft]);
  }

  /** Each word file's word in this account, added or already held: how a story finds its words. */
  const wordOf = new Map<string, string>();

  for (const { path, directory, draft } of plan.articles) {
    if (signal.cancelled) return { ...report, aborted: true };
    const vocabularyId = into.get(directory);
    if (!vocabularyId) {
      report.failed.push({ path, message: "its vocabulary could not be added, so it was left out." });
      step();
      continue;
    }
    const identity = key(vocabularyId, draft.headword);
    const ownCopy = accountedFor(homographs.get(identity) ?? [draft], held(identity)).get(draft);
    if (ownCopy) {
      // A story made from this word links to the owner's own copy of it.
      wordOf.set(path, ownCopy);
      const holder = repository.snapshot().vocabularies.find((one) => one.id === vocabularyId);
      report.skipped.push({ vocabulary: holder ? presentationOf(holder).name : languageName(draft.language), headword: draft.headword });
      step();
      continue;
    }
    try {
      // An import asks for nothing: the save queues no job, and a sense it leaves without a picture is
      // marked as having none, so nothing here or later spends a provider by itself.
      const lexemeId = await repository.saveArticle(filed(remintIds(draft)), undefined, { imported: true, vocabularyId });
      report.added += 1;
      wordOf.set(path, lexemeId);
      // After the word exists, because a picture belongs to a sense that has to be there first —
      // and the sense ids are the ones just minted, which only the replica knows.
      report.picturesRestored += await restorePictures(
        repository, lexemeId, path, draft, pictures, restore, report
      );
      report.pronunciationsRestored += await restoreClips(repository, lexemeId, plan.clips.get(path) ?? [], path, recordings, report);
    } catch (error) {
      report.failed.push({ path, message: messageOf(error) });
      if (disconnected(error)) return { ...report, aborted: true };
    }
    step();
  }

  // Stories last: they are made from words, and find them among the ones just imported or held.
  for (const { path, directory, story } of plan.stories) {
    if (signal.cancelled) return { ...report, aborted: true };
    const vocabularyId = into.get(directory);
    if (!vocabularyId) {
      report.failed.push({ path, message: "its vocabulary could not be added, so it was left out." });
    } else if (stories) {
      if (storyHeld(repository.snapshot(), vocabularyId, story)) {
        report.storiesSkipped += 1;
      } else {
        try {
          await stories.restore(storyUpload(story, path, vocabularyId, wordOf, stories.media));
          report.storiesAdded += 1;
        } catch (error) {
          report.failed.push({ path, message: messageOf(error) });
          if (disconnected(error)) return { ...report, aborted: true };
        }
      }
    }
    step();
  }

  // Loops after them, for the same reason: every word a loop says must be here, or it stays out.
  for (const { path, directory, loop } of plan.loops) {
    if (signal.cancelled) return { ...report, aborted: true };
    const vocabularyId = into.get(directory);
    if (!vocabularyId) {
      report.failed.push({ path, message: "its vocabulary could not be added, so it was left out." });
    } else if (loops) {
      if (loopHeld(repository.snapshot(), vocabularyId, loop)) {
        report.loopsSkipped += 1;
      } else {
        try {
          await loops.restore(loopUpload(loop, path, vocabularyId, wordOf, loops.media));
          report.loopsAdded += 1;
        } catch (error) {
          report.failed.push({ path, message: messageOf(error) });
          if (disconnected(error)) return { ...report, aborted: true };
        }
      }
    }
    step();
  }

  return report;
}

/**
 * Whether the vocabulary already holds this loop: the same format and music saying the same words in
 * the same order. So importing a bundle twice adds its loops once.
 */
function loopHeld(graph: VocabularyGraph, vocabularyId: string, loop: BundleLoop): boolean {
  const said = loop.items.map((item) => item.sourceText).join("\n");
  return graph.loops.some((held) => !held.deleted && held.vocabularyId === vocabularyId
    && held.format === loop.format && held.seed === loop.seed && (held.styleId ?? "") === (loop.styleId ?? "")
    && graph.loopItems.filter((item) => !item.deleted && item.loopId === held.id)
      .sort((left, right) => left.position - right.position).map((item) => item.sourceText).join("\n") === said);
}

/**
 * A loop as the server takes it: its words by their ids in this account, its track as bytes.
 *
 * Unlike a story's, every word must be found: a loop's line belongs to its word, and the track says
 * them all, so a loop missing one is refused by name rather than captioned wrongly.
 */
export function loopUpload(
  loop: BundleLoop, path: string, vocabularyId: string,
  wordOf: ReadonlyMap<string, string>, media: ReadonlyMap<string, Uint8Array>
): LoopUpload {
  const name = `${path.slice(0, path.lastIndexOf("/"))}/${loop.track}`;
  const track = media.get(name) ?? bySuffix(media, name);
  if (!track) throw new Error(`its track ${loop.track} is not in the bundle, so it was left out.`);
  const items = loop.items.map(({ word, ...item }) => {
    const lexemeId = word ? wordOf.get(word) : undefined;
    if (!lexemeId) throw new Error(`“${item.sourceText}” is not among the words imported, so the loop was left out.`);
    return { ...item, lexemeId };
  });
  return { ...loop, vocabularyId, items, track };
}

/**
 * Whether the vocabulary already holds this story: one of the same title told in the same words. So
 * importing a bundle twice adds its stories once, as it adds its words once.
 */
function storyHeld(graph: VocabularyGraph, vocabularyId: string, story: BundleStory): boolean {
  const told = story.parts.map((part) => part.text).join("\n");
  return graph.stories.some((held) => !held.deleted && held.vocabularyId === vocabularyId
    && (held.title ?? "") === (story.title ?? "")
    && graph.storyParts.filter((part) => !part.deleted && part.storyId === held.id)
      .sort((left, right) => left.position - right.position).map((part) => part.text).join("\n") === told);
}

/**
 * A story as the server takes it: its words by their ids in this account, its media as bytes.
 *
 * A word the bundle does not carry, or one that could not be imported, is left out of the story's
 * words; the story still reads, with that word unmarked. A part whose recording no longer joins back
 * to its text — the text was edited after the export — loses its narration quietly, as a stale clip
 * does, and so does one missing a passage's file. A missing picture leaves its part undrawn.
 */
export function storyUpload(
  story: BundleStory, path: string, vocabularyId: string,
  wordOf: ReadonlyMap<string, string>, media: ReadonlyMap<string, Uint8Array>
): StoryUpload {
  const directory = path.slice(0, -(STORY_FILE.length + 1));
  const bytesOf = (file: string) => {
    const name = `${directory}/${file}`;
    return media.get(name) ?? bySuffix(media, name);
  };
  const seen = new Set<string>();
  const words = story.words.flatMap((word) => {
    const lexemeId = word.word ? wordOf.get(word.word) : undefined;
    if (!lexemeId || seen.has(lexemeId)) return [];
    seen.add(lexemeId);
    return [{ lexemeId, sourceText: word.sourceText, forms: word.forms, translationForms: word.translationForms }];
  });
  return {
    vocabularyId, typeId: story.typeId, styleId: story.styleId, title: story.title,
    titleTranslation: story.titleTranslation, emoji: story.emoji, modelId: story.modelId,
    guidance: story.guidance, starred: story.starred, archived: story.archived, words,
    parts: story.parts.map(({ picture, passages, ...part }) => {
      const heard = passages.map((passage) => ({ text: passage.text, direction: passage.direction, audio: bytesOf(passage.file) }));
      const whole = heard.length > 0 && heard.every((passage) => passage.audio)
        && heard.map((passage) => passage.text).join("") === part.text;
      return {
        ...part,
        picture: (picture && bytesOf(picture)) || null,
        passages: whole ? heard.map((passage) => ({ ...passage, audio: passage.audio! })) : []
      };
    })
  };
}

/**
 * Put a word's pictures back, one per sense, from the bundle's `media/` directory.
 *
 * Matched by **position**: `media/es/picar-2.webp` is the second sense of `es/picar.yaml`, which is
 * the same pairing the export writes and the only one a bundle can express — it carries no ids a
 * person or a second account could use. So the sense ids come from the replica, in the order
 * `sensesOf` gives, which is the order the article numbers them in.
 *
 * A picture that cannot be put back is reported and the word is kept. The words are the part that
 * cannot be regenerated; a picture is regenerable by design, and losing the whole import over one
 * refused upload would be the wrong trade.
 */
async function restorePictures(
  repository: AcervoRepository,
  lexemeId: string,
  path: string,
  draft: ArticleDraft,
  pictures: BundlePictures,
  restore: RestorePicture | null,
  report: ImportReport
): Promise<number> {
  if (!restore || pictures.size === 0) return 0;
  const base = path.replace(/\.ya?ml$/i, "");
  const senses = sensesOf(repository.snapshot(), lexemeId);
  // By `order`, matching how `sensesOf` sorts and how the export numbered the files. Not document
  // order: a hand-edited word file may list its senses in any order, and indexing by position
  // would then put each picture under the wrong sense — the one failure here that says nothing.
  const written = draft.senses.slice().sort((left, right) => left.order - right.order);

  let restored = 0;
  for (const [index, sense] of senses.entries()) {
    const name = `${MEDIA_DIRECTORY}/${base}-${index + 1}.webp`;
    const bytes = pictures.get(name) ?? bySuffix(pictures, name);
    if (!bytes) continue;
    // The model that drew it, carried by the word file and written together with the bytes: a row
    // may not name a rendering model with nothing rendered, so neither travels without the other.
    const drawnBy = written[index]?.images[0]?.imageModelId ?? null;
    try {
      await restore(sense.id, bytes, drawnBy);
      restored += 1;
    } catch (error) {
      report.failed.push({
        path: name,
        message: error instanceof Error ? error.message : String(error)
      });
    }
  }
  return restored;
}

/**
 * Put a word's clips back, each on the record that says its words.
 *
 * Matched by **text**, which is the one place in a bundle where that is right rather than a guess: a
 * clip is a recording of particular words, so the record it belongs to is whichever record now says
 * them, and the server refuses it anyway if the words differ. A clip with no such record is left out
 * quietly — the word file was edited after the export, and the recording is of something else.
 */
async function restoreClips(
  repository: AcervoRepository,
  lexemeId: string,
  entries: ClipEntry[],
  path: string,
  recordings: BundleRecordings | null,
  report: ImportReport
): Promise<number> {
  if (!recordings || !entries.length) return 0;
  const graph = repository.snapshot();
  const live = <T extends { deleted: boolean }>(records: T[]) => records.filter((record) => !record.deleted);
  const senses = live(graph.senses).filter((sense) => sense.lexemeId === lexemeId);
  const senseIds = new Set(senses.map((sense) => sense.id));
  const find = (entry: ClipEntry): string | undefined => {
    switch (entry.target) {
      case "lexeme": return graph.lexemes.find((lexeme) => lexeme.id === lexemeId && lexeme.headword === entry.text)?.id;
      case "sense": return senses.find((sense) => sense.definition === entry.text)?.id;
      case "example": return live(graph.examples).find((example) => senseIds.has(example.senseId) && example.text === entry.text)?.id;
      case "attestation": return live(graph.attestations).find((one) => one.lexemeId === lexemeId && one.text === entry.text)?.id;
    }
  };
  const directory = `${AUDIO_DIRECTORY}/${path.replace(/\.ya?ml$/i, "")}`;
  let restored = 0;
  for (const entry of entries) {
    const name = `${directory}/${entry.file}`;
    const bytes = recordings.files.get(name) ?? bySuffix(recordings.files, name);
    const id = find(entry);
    if (!bytes || !id) continue;
    try {
      await recordings.restore(entry.target, id, bytes, entry);
      restored += 1;
    } catch (error) {
      report.failed.push({ path: name, message: error instanceof Error ? error.message : String(error) });
    }
  }
  return restored;
}

/**
 * The same picture under a folder the archiver added.
 *
 * `readBundle` already unwraps a single wrapping directory from the text files — re-zipping a
 * bundle on a Mac produces one — but the pictures are read straight from the archive, so their
 * keys would still carry it and every lookup would miss in silence. The suffix includes the
 * language directory and the word's own slug, so it is specific enough to match on.
 */
function bySuffix(pictures: BundlePictures, name: string): Uint8Array | undefined {
  for (const [path, bytes] of pictures) {
    if (path.endsWith(`/${name}`)) return bytes;
  }
  return undefined;
}
