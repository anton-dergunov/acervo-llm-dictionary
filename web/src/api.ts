import type { Bed, Loop, PartOfSpeech, PhotoRegion, Pronunciation, PronunciationTarget, SourceKind, Story, StoryPart, VocabularyGraph } from "./domain";
import type { Features } from "./features";
import { normalizeServerURL, sessionStore, type StoredSession } from "./session";
import type { ImportPlan } from "./transfer";
import type { ArticleDraft } from "./yaml";
import type { CharacterStrokes, StrokeLanguage } from "./writing/strokeData";

type Envelope<T> = { data?: T; error?: { code?: string; message?: string; [asking: string]: unknown } };
type LoginResponse = { token: string; user: { id: string; email: string } };

/** Shared with the server hook. A mismatch stops synchronisation until the app is updated. */
export const SCHEMA_VERSION = 27;

interface SyncEnvelope {
  schemaVersion: number;
  datasetId: string;
  cursor: number;
  serverTime: string;
}

/**
 * What this server can build entries with.
 *
 * `reason` names an environment variable and never a value, so it is safe to show. It exists so the
 * Capture control can be off *with a reason* rather than live and failing at the moment it is used.
 */
export interface CaptureHealth {
  available: boolean;
  /* The provider that would be asked first, and its model. Null when nothing can be asked: with a
     chain of providers, "unavailable" means no row has its credentials, so there is no model to
     name. `reason` names the first missing environment variable and is the actionable part. */
  provider: string | null;
  model: string | null;
  reason: string | null;
}

/* ── which model builds an entry ──────────────────────────────────────────
   Server state read through a route, not vocabulary: it is owner-scoped, never replicated, and it
   decides what the words are *made of*. It deliberately does not go through `AcervoRepository`,
   which owns the replica and nothing else — the external-dictionary list arrives the same way. */

/** One model a provider offers, with only what varies between models. */
export interface ProviderModel {
  id: string;
  /** A voice that takes a free-text direction. Only such a voice reads the expressive order. */
  direction?: boolean;
  /** The locales it speaks, where the owner said; absent means any. */
  languages?: string[];
  /** Typed in only where the provider cannot list its voices. */
  voices?: { name: string; locale?: string; gender?: string; note?: string }[];
  allowance?: { amount: number; unit: string; per: "day" | "month" };
}

/** One provider the owner added: one account, one credential, and the models it offers. */
export interface ModelProvider {
  id: string;
  /** Which family speaks to it — one of `ModelCatalogue.families`. */
  family: string;
  label: string;
  kinds: string[];
  /** The family's non-secret settings: an account id, a project, an address. */
  settings: Record<string, string>;
  /** The models it offers, per kind, in the order they were added. A chain entry is one of these. */
  models: Record<string, ProviderModel[]>;
  extra: Record<string, unknown>;
  credential: ProviderCredential;
  /** What the last check of its key said, in the provider's own words, and why it failed if it did:
      `authentication` is a refused key, anything else a provider that did not answer. */
  check: { ok: boolean; said: string; reason?: string | null; at: string | null } | null;
  available: boolean;
  /** What is missing — a key, a setting, a key the provider refused — and never a value. */
  reason: string | null;
  /** Where the owner reads their own usage and bill. */
  usageUrl: string | null;
}

/** A free allowance, as typed on a model: so many calls, pictures, characters, photos or tokens a
    day or a month. */
export type Allowance = NonNullable<ProviderModel["allowance"]>;

/** What was asked of a model over one period. `failed` is part of `calls`: a refused request is a
    call made, and spends a free one. Units are what answered calls used up. */
export interface UsageCounts {
  calls: number;
  failed: number;
  inputTokens: number;
  outputTokens: number;
  characters: number;
  pictures: number;
  photos: number;
  costUsd: number | null;
}

/** One model's usage: the three periods, its last thirty UTC days, and how much of its allowance is
    gone, measured in the allowance's own unit over its own period. */
export interface UsageModel {
  model: string;
  /** What the provider offers it as: text, image, audio or ocr. */
  kind: string;
  /** False once the provider no longer offers it: its calls are still counted. */
  offered: boolean;
  allowance: Allowance | null;
  gauge: (Allowance & { used: number }) | null;
  today: UsageCounts;
  month: UsageCounts;
  all: UsageCounts;
  /** The last thirty days, ending today. */
  window: UsageCounts;
  /** Oldest first, ending today. */
  days: { day: string; succeeded: number; failed: number }[];
  /** Failed calls by reason, over the last thirty days. */
  failures: Record<string, number>;
  /** Mean seconds of the calls that answered, over the last thirty days. */
  seconds: number | null;
  lastFailure: { said: string; reason: string | null; at: string | null } | null;
}

/** `GET /usage`: every period at once, so switching between them asks nothing again. */
export interface UsageReadout {
  /** Today, as the server counts days: in UTC. */
  day: string;
  totals: { today: UsageCounts; month: UsageCounts; all: UsageCounts };
  /** In the order the providers were added; one no longer on the server last, `present` false. */
  providers: { id: string; label: string; present: boolean; models: UsageModel[] }[];
}

/** A family a provider can be added from, as "Add a provider" offers it. */
export interface ProviderFamily {
  id: string;
  label: string;
  group: string;
  hint: string;
  kinds: string[];
  /** The kinds a key alone does not reach: Google Cloud's text and pictures need a credentials file. */
  fileOnly: string[];
  credential: "key" | "key-or-file" | "optional" | "none";
  keyLabel: string;
  keyUrl: string | null;
  /** Where a model's voices are read, for a provider that cannot list them. */
  voicesUrl: string | null;
  /** What "Add the usual models" adds. `fileOnly` ones come only with a credentials file. */
  ready?: { kind: string; id: string; fileOnly: boolean }[];
  fields: { name: string; label: string; needed: "always" | "file" | "never"; default: string | null;
            hint: string | null; choices: string[] }[];
}

/* Sense images. Owner-scoped server state and a picture the server draws, so like the provider
   types above these do not go through `AcervoRepository` — but the *rows* they return are ordinary
   `imagePrompts`, and they reach the replica the way everything else does, on the next sync pull. */

/** One image prompt as the image routes answer, which is the stored row plus one derived field. */
export interface ImagePromptRow {
  id: string;
  lexemeId: string;
  senseId: string | null;
  exampleId: string | null;
  prompt: string;
  styleId: string;
  seed: number;
  modelId: string;
  promptVersion: string;
  imageRef: string | null;
  imageModelId: string | null;
  attempts: number;
  failureReason: string | null;
  /**
   * The whole prompt the image model is sent — brief, style and frame. Composed on the server and
   * deliberately never stored: the brief, the style id and the version reproduce it exactly, and
   * storing it too would hold the same text twice. Null where there is no brief to compose from.
   */
  composedPrompt: string | null;
}

export interface ImageStyle {
  id: string;
  label: string;
  /** A style with no colour to spend, which the writer avoids where the meaning needs colour. */
  mono: boolean;
  /** A style that renders as a photograph, which `storyContinuity: "artwork"` leaves out. */
  photographic: boolean;
}

/** Whether a story's later pictures are drawn from its earlier pictures of the same people and
 *  places: in every style but the photographic ones, in every style, or never. */
export type StoryContinuity = "artwork" | "all" | "off";

export interface ImageSettings {
  /** Whether a saved word's pictures are drawn on their own, spending money while nobody is watching. */
  drawEnabled: boolean;
  /** The styles switched **off**, never the ones switched on — so a new style arrives on. */
  stylesOff: string[];
  boostVariety: boolean;
  storyContinuity: StoryContinuity;
  /** False means nothing has been chosen and the deployment default is in force. */
  chosen: boolean;
  styles: ImageStyle[];
  /** Whether this server is credentialed to draw at all, so a screen can say so plainly. */
  available: boolean;
}

/* Pronunciation. Owner-scoped server state and a clip the server records, so like pictures these do
   not go through `AcervoRepository` — but the rows they return are ordinary `pronunciations`, which
   reach the replica on the next sync pull. */

/** Which fields are recorded when a word is saved, rather than on the first press of play. */
export interface PronunciationPregenerate {
  headword: boolean;
  definitions: boolean;
  examples: boolean;
  /** Whether a story is recorded when it is made. On unless switched off; Settings ▸ Stories. */
  stories: boolean;
}

/**
 * How well a voice serves the accent asked for, best first: made for it, able to be told it, made
 * for a nearby one (`es-US` for Argentina), made for the language's main locale, made for another,
 * or not saying.
 */
export type VoiceMatch = "exact" | "any" | "near" | "main" | "other" | "unstated";

/** One voice as its provider's catalogue row declares it. Only the name is certain. */
export interface VoiceOption {
  /** What the provider is sent. */
  name: string;
  /** What the provider calls it, where that is not its name: "Sarah" for `EXAVITQu4vr4xnSDxMaL`. */
  label?: string | null;
  /** The accent it was made for, `es-ES`; null for a voice that speaks any it is told. */
  locale: string | null;
  gender: "female" | "male" | "neutral" | null;
  /** A word for its character, "firm", where the row gives one. */
  note: string | null;
  match: VoiceMatch;
}

/** One model in one of the two orders, and the voices it offers per language, best first. */
export interface PronunciationModel {
  provider: string;
  providerLabel: string;
  model: string;
  available: boolean;
  /** `instruction` takes an example's emotion; `none` reads everything plainly. */
  style: "instruction" | "none";
  voices: Record<string, VoiceOption[]>;
}

/** One pair in the walk that reads a language, with the voice it would be asked for. */
export interface VoiceReader {
  provider: string;
  providerLabel: string;
  model: string;
  voice: VoiceOption | null;
}

/** {provider: {model: {language: voice}}}. */
export type VoiceChoices = Record<string, Record<string, Record<string, string>>>;
/** {order: {language: [provider, model]}}: which pair reads a language first. */
export type FirstVoices = Partial<Record<PronunciationOrder, Record<string, [string, string]>>>;

/** What a voice is asked to read. A selection reads with the `words` order. */
export type PronunciationUse = "words" | "examples" | "loops" | "stories";
/** The two orders, named for their capability: a clear even voice, and one that takes a direction. */
export type PronunciationOrder = "plain" | "expressive";

export interface PronunciationSettings {
  pregenerate: PronunciationPregenerate;
  /**
   * Which order reads each use.
   *
   * It replaces a boolean that only decided whether a *direction was sent*, so switching emotion off
   * still spent the expensive voice on every sentence. Choosing the directed order is what asking
   * for emotion now means — one mechanism where there were two.
   */
  delivery: Record<PronunciationUse, PronunciationOrder>;
  /** What each pair says each language in. Absent means its best voice for the accent. */
  voices: VoiceChoices;
  /** Who says a loop's guide lines, in the same shape. Absent means the voice above says them. */
  guideVoices: VoiceChoices;
  /** Which pair reads a language first. Absent means the order's own first. */
  first: FirstVoices;
  guideFirst: FirstVoices;
  chosen: boolean;
  /** The locales the vocabularies are heard in: `es-AR` and `es-ES` for two varieties of Spanish, `es`
   *  for one with none chosen. Voices are listed, chosen and read per one of these. */
  languages: string[];
  /** What a loop's guide speaks, as locales too: each vocabulary's first gloss language. Each model's
   *  `voices` lists these as well, so a guide voice can be chosen. */
  guideLanguages: string[];
  orders: { plain: PronunciationModel[]; expressive: PronunciationModel[] };
  /** Who reads each language, first voice then backups, by the rule the recording follows. */
  readers: Record<PronunciationOrder, Record<string, VoiceReader[]>>;
  guideReaders: Record<PronunciationOrder, Record<string, VoiceReader[]>>;
}

/** What a selection was read by. The audio itself carries no row, because nothing was stored. */
export interface Utterance {
  audio: Blob;
  voice: string | null;
}

/**
 * Which credential a provider holds, never the value. `hint` is four characters at each end of a key
 * and never more — enough to tell two keys apart, never enough to use one; a credentials file is
 * named by the `account` it belongs to, where it says.
 */
export interface ProviderCredential {
  kind: "key" | "file" | "none";
  hint: string | null;
  account: string | null;
}

export interface ModelPair {
  provider: string;
  model: string;
}

export interface ModelChain {
  /** `default` means nothing has been chosen: the providers are asked in the order they were added. */
  source: "owner" | "default";
  /** Why nothing in this chain can be asked, or null. Same producer as the health readout. */
  reason: string | null;
  /** What is *stored*, not what will be walked: an unavailable pair keeps its place. */
  pairs: ModelPair[];
}

export interface ModelCatalogue {
  families: ProviderFamily[];
  providers: ModelProvider[];
  chains: Record<string, ModelChain>;
  /** Whether the server judges what a model wrote before it becomes an entry ("Check what models write"). */
  checkAnswers: boolean;
  /** The model this server carries for the map, offered beside the providers' as `OWN_MAP_MODEL`;
      null where it carries none. */
  ownMapModel: string | null;
}

/** Whose model `ownMapModel` is, in the map's chain: the server's, which is no provider. */
export const OWN_MAP_MODEL = "@server";

/** What a provider write answers: the whole readout, and the id of the provider it changed. */
export type ProviderChange = ModelCatalogue & { provider: string };

/** What a new or changed provider sends. A key or a credentials file is sent once and never read back. */
export interface ProviderBody {
  family?: string;
  label?: string;
  settings?: Record<string, string>;
  models?: Record<string, ProviderModel[]>;
  key?: string;
  /** A Google credentials file, as its text. */
  credentials?: string;
  /** Add the family's usual models once the key works. */
  ready?: boolean;
}

/** The voices one speech model has. `listed` is false where they are typed on the model. */
export interface ProviderVoice { name: string; label?: string; locale?: string; gender?: string; note?: string }

export interface ServerHealth {
  name: string;
  version: string;
  build: string;
  schemaVersion: number;
  capture: CaptureHealth;
  /** Which of the parts a server may lack this one has (`features.ts`). */
  features: Features;
}

/** A Japanese word as its accent is asked for: its reading in kana, where that is not the word itself. */
export interface AccentWord {
  headword: string;
  reading: string | null;
  pos: string | null;
}

/** Where a batch of words' pitch falls, in the order asked (`POST /accents`). */
export interface AccentAnswer {
  dataset: string;
  accents: (number | null)[];
}

/** The stroke data for a batch of characters (`GET /strokes`). */
export interface StrokeAnswer {
  dataset: string;
  characters: Record<string, CharacterStrokes>;
  missing: string[];
}

export type PullResponse = SyncEnvelope & { changes: VocabularyGraph };
export type PushResponse = SyncEnvelope & { records: Partial<VocabularyGraph> };
/** A saved article: the records the server wrote, the entry's id, and the job enriching it. */
export type ArticleSaveResponse = PushResponse & { lexemeId: string; jobId: string | null };
/** What an import wrote: its words, pictures, recordings, stories and loops, and the files they hold. */
export interface ImportWritten { words: number; pictures: number; recordings: number; stories: number; loops: number; files: number }
export type ResetResponse = SyncEnvelope & { deleted: number };

export const API_PATH = "/api/acervo/v1";
// The corpus's own `/api/v1` surface, allow-listed behind Acervo's auth. The packaged typed client
// is pointed here, so this is a *base URL* rather than a route.
const SPEECH_PATH = "/speech";
/** Compiled dictionaries are served as plain files, outside the JSON API and outside `pb_public`. */
const DICTIONARY_PATH = "/api/acervo/dictionaries";
const MEDIA_PATH = "/api/acervo/media";
const REQUEST_TIMEOUT = 15_000;
/* The first map of a language embeds every sense on the server — a minute or more on a small machine,
   once. A device that already holds a map is not waiting on this: it draws what it has. */
const MAP_TIMEOUT = 240_000;
/* The server waits up to ninety seconds for a sample LexiBeat has not made yet. */
const SAMPLE_TIMEOUT = 100_000;
/** Capture is two model calls deep, so the sync timeout would abort a request that is working. */
const CAPTURE_TIMEOUT = 300_000;
// A picture or a clip sent up from this device: a phone photograph over a slow connection.
const UPLOAD_TIMEOUT = 300_000;
/* Writing an import: a starter of ~500 words and ~1,800 files takes about 11 s on a laptop
   (`docs/architecture/performance.md`), longer on a small server; an export of a large vocabulary
   with every file can take several times that. The server finishes or rolls back whether or not this
   waits. */
const IMPORT_TIMEOUT = 600_000;
/* A spoken word takes under two seconds and an expressive sentence three; a whole chain falling
   through its models is what this has to cover. Somebody is holding a finger over a play button. */
const PRONOUNCE_TIMEOUT = 60_000;
/* A part read aloud by a directed voice is one call to a text model and then one call to the voice
   for every passage, one after another: measured at 5–7 s a passage on the free Gemini voice, so a
   part of eight passages is close to a minute. Long enough not to give up on a recording the server
   is still making, which would then arrive anyway and be found on the next pull. */
const STORY_AUDIO_TIMEOUT = 180_000;
// A photo is ~400 KB up and a page of words down; Vision answers in about a second, and the first
// photo may also wait for the sentence splitter to load.
const PHOTO_TIMEOUT = 45_000;
// The quick look-up: about a second at the median, raced by a second model at 2.5 s on the server.
const QUICK_TIMEOUT = 20_000;
/* The server asks the clip corpus with a bound of twenty seconds, and its answer that the corpus was
   too slow has to arrive before this gives up. */
const CORPUS_TIMEOUT = 25_000;
/** A provider write or listing asks the provider first, with its own 15 s bound, and Google may
    fetch a token before it: the request has to outlast both. */
const PROVIDER_TIMEOUT = 45_000;

/* ── capture ────────────────────────────────────────────────────────────
   The capture route (`docs/features/capture.md`). What comes back is a *proposal*: a draft the
   interface renders for review and then saves through the repository like any other article.
   Nothing here writes. */

export interface CaptureSentence {
  text: string;
  translation: string | null;
}

export interface CaptureResolution {
  language: string;
  headword: string;
  lemma: string;
  pos: PartOfSpeech;
  sentences: CaptureSentence[];
  note: string | null;
  /** How many leading lines of the submitted text the entry covered. Only meaningful in a stream. */
  consumedLines: number;
  consumedText: string | null;
  /** What the word means in this sentence, in the vocabulary's first gloss language. Only a quick look-up asks. */
  gloss?: string | null;
}

/** An entry this word already has. `foldable` beside it is what a repeat capture can add to it. */
export interface CaptureDuplicate {
  id: string;
  headword: string;
  shortGloss: string | null;
}

/**
 * What a repeat capture carried that the stored entry may not have.
 *
 * `null` when the capture was just the word again. The sentences are the learner's own, which
 * is what makes folding them into the entry they belong to safe.
 */
export interface CaptureFoldable {
  sentences: CaptureSentence[];
  note: string | null;
}

/** A provider that was asked before the one that answered, and why it was passed over. */
export interface CapturePassedOver {
  provider: string;
  model: string;
  /** One of the retryable reasons: `rate_limited`, `unavailable`, `unreachable`. */
  reason: string;
}

export interface CaptureResult {
  resolution: CaptureResolution;
  /** The vocabulary the word goes in, where `duplicates` were looked for and `draft` is saved. */
  vocabularyId: string;
  duplicates: CaptureDuplicate[];
  draft: ArticleDraft | null;
  /** Only ever set alongside `duplicates`: what this capture could add to the word already held. */
  foldable?: CaptureFoldable | null;
  /**
   * Empty on the ordinary path. Non-empty means the chain fell through, which is otherwise
   * invisible: the entry names the model that wrote it, but a provider at the head of the order
   * that is quietly broken looks exactly like one that was never chosen.
   */
  passedOver?: CapturePassedOver[];
}

export interface CaptureRequest {
  text: string;
  /**
   * The vocabulary in view, or the one the owner chose. The word goes in it when it is in its
   * language; otherwise in the only vocabulary of the word's language (`docs/features/capture.md`,
   * "Which vocabulary").
   */
  vocabulary?: string | null;
  /**
   * The word the submitter means, when they know it. A hint, not an instruction: the server still
   * corrects spelling and picks the lemma, and still overrides it if the text plainly says otherwise.
   * Absent is the ordinary case — a shared sentence carries no way to point at a word.
   */
  headword?: string | null;
  /** The language the submitter knows the word is in, when they do. A hint like `headword`. */
  language?: string | null;
  sourceUrl?: string | null;
  sourceTitle?: string | null;
  /** A free-text request for the generator, sent with the capture. */
  note?: string | null;
  /**
   * What a quick look-up returned for this same text a moment ago. The server checks it rather than
   * trusting it, and does not pay for resolve a second time.
   */
  resolution?: CaptureResolution | null;
  /** The photo this was read from, as `readPhoto` named it, and where on it the word and sentence are. */
  photoRef?: string | null;
  photoRegion?: PhotoRegion | null;
  sourceKind?: SourceKind | null;
}

/* ── photo capture ──────────────────────────────────────────────────────
   A photo goes up and comes back as a page of tappable words (`POST /photo/read`); a tap asks the
   quick look-up (`POST /capture/resolve`) what was meant; Add is `captureText` carrying that
   resolution and the photo. Nothing here writes a record: the photo waits on the server until the
   save that names it, and is removed after a day if none does. */

/** A point, a polygon: normalised to the photo, 0–1 from its top left. */
export type PhotoPoint = [number, number];

export interface PhotoWord {
  id: string;
  text: string;
  /** One outline per printed piece: a word hyphenated across a line break has two. */
  polygons: PhotoPoint[][];
  confidence: number;
  lineId: string;
  /** Offsets into the page's running `text`. */
  start: number;
  end: number;
}

export interface PhotoLine {
  id: string;
  polygon: PhotoPoint[];
  wordIds: string[];
}

export interface PhotoSentence {
  id: string;
  text: string;
  wordIds: string[];
  start: number;
  end: number;
  /** The frame cut it off: its start, or its end, is not in the photo. */
  truncatedStart: boolean;
  truncatedEnd: boolean;
}

export interface PhotoReading {
  /** Where the photo will live once a save keeps it. */
  photoRef: string;
  width: number;
  height: number;
  /** The owner's vocabulary for the detected language, or the detected language itself. */
  language: string | null;
  /** Whether the owner keeps a vocabulary for it. */
  vocabulary: boolean;
  readBy: { provider: string; model: string };
  text: string;
  words: PhotoWord[];
  lines: PhotoLine[];
  sentences: PhotoSentence[];
}

export interface QuickLookUpRequest {
  /** The sentence, as it stands in the sheet. */
  text: string;
  /** The tapped span within it. */
  selection: { start: number; end: number };
  /**
   * Where the sentence was met: read by OCR from a photo, which may repair it, or read in Acervo —
   * a story, a loop, an article — which is finished text and comes back exactly as it was.
   */
  source: "photo" | "reading";
  /**
   * The vocabulary in view, or the one the owner chose. The word goes in it when it is in its
   * language; otherwise in the only vocabulary of the word's language (`docs/features/capture.md`,
   * "Which vocabulary").
   */
  vocabulary?: string | null;
}

/** A word tapped while reading, filed in the Inbox by the headless capture job. */
export interface InboxCapture {
  /** The sentence it was met in, which becomes its attestation. */
  text: string;
  /** What the quick look-up answered for it, so the job writes the word the owner saw. */
  resolution: CaptureResolution;
  /** What the owner was reading: a story, a loop, a word's entry. */
  sourceTitle: string | null;
  /** The vocabulary the look-up chose, which the job files the word in. */
  vocabulary: string;
}

export interface QuickLookUp {
  resolution: CaptureResolution;
  /** The vocabulary the word would go in, and where `duplicates` were looked for. */
  vocabularyId: string;
  duplicates: CaptureDuplicate[];
  foldable: CaptureFoldable | null;
  passedOver?: CapturePassedOver[];
}

/* ── chat ───────────────────────────────────────────────────────────────
   `docs/features/article-chat.md`: chat lives inside the article, and its output is a proposed
   revision of that record. The route writes nothing. A turn returns prose and, only when the turn
   implies a change, a set of small edit operations — applied to a draft on this device by
   `articleEdit.ts`, reviewed as an ordinary article, and saved through `repository.saveArticle`
   like every other write.

   The document is assembled here rather than on the server on purpose: `yaml.ts` is the only place
   the projection is understood, so a server-side serialiser would be a second implementation of it,
   drifting from the first the moment a field is added. */

export interface ChatTurn {
  role: "you" | "acervo";
  text: string;
  /**
   * What became of the change an `acervo` turn offered. Sent with the transcript, because without it
   * the next turn reads its own "here is a change…" and believes the entry changed — and "don't
   * rewrite" after a refusal is then a complaint it cannot place.
   */
  offered?: ChatOffered;
}

export interface ChatOffered {
  summary: string;
  outcome: "applied" | "refused" | "discarded" | "unreviewed";
  /** The sentence it was refused with, for `refused`. */
  reason?: string | null;
}

/**
 * An answer sent back because it could not be used: the sentence that says why, and what it was.
 * At most two per turn (`docs/features/article-chat.md` §5.5).
 */
export interface ChatRepair {
  problem: string;
  attempt: number;
  previous: unknown;
}

/** One language a vocabulary may be kept in, as `GET /languages` names it. */
export interface LanguageEntry {
  tag: string;
  /** In English: "Spanish", "Chinese (Traditional)". */
  name: string;
  /** In itself: "español", "中文 (繁體)". */
  autonym: string;
  /** Where it is most likely spoken, the flag shown before a variety is chosen. */
  region: string | null;
  /** The regions it has a variety of its own in, most speakers first, then a wider one (`419`). */
  varieties: string[];
}

/**
 * What a conversation is about. `vocabularyId` is the vocabulary whose learner the writer is told
 * about: the word's own, the one a draft is being added to, or the one a looked-up word would go in.
 */
export type ChatSubject =
  | { kind: "article"; lexemeId: string; language: string | null; vocabularyId: string | null; document: string; focus: string | null;
      /** A Japanese word's looked-up accent, null when it has none; left out for any other word. */
      pitchAccent?: number | null }
  | { kind: "reference"; headword: string; language: string | null; vocabularyId: string | null };

/** Headword and gloss only. Enough to say "you already have «el traje»", and nothing more. */
export interface ChatNeighbour {
  headword: string;
  shortGloss: string | null;
}

export interface ChatRequest {
  subject: ChatSubject;
  /** External dictionary text on screen. Read-only context for both subject kinds. */
  reference?: string | null;
  referenceSources?: string[];
  neighbours?: ChatNeighbour[];
  /** The transcript, oldest first, including the question being asked as its final `you` turn. */
  turns: ChatTurn[];
  repair?: ChatRepair | null;
}

/**
 * The wire form of an edit. Deliberately loose here: this is the shape the server checked, and
 * whether an id exists or a field may be set is `articleEdit.ts`'s question, against the document.
 */
export interface ChatEditOp {
  op: "set" | "add" | "remove" | "reorder";
  target: string;
  field?: string;
  value?: unknown;
  in?: string;
  after?: string | null;
  fromAttestation?: string | null;
  ref?: string;
  reason?: string;
  ids?: string[];
}

export interface ChatProposal {
  summary: string;
  ops: ChatEditOp[];
}

/** The argument list for the capture the interface already performs from an external article. */
export interface ChatCapture {
  headword: string;
  note: string;
}

export interface ChatResult {
  reply: string;
  followUps: string[];
  /** Article subjects only. A dictionary entry has nothing editable on screen. */
  proposal: ChatProposal | null;
  /** Why the answer's proposal could not be used, when it carried one the server dropped. */
  proposalProblem: string | null;
  /** The proposal it dropped, so a repair can show the model what it sent. */
  rejected: unknown;
  /** Reference subjects only. */
  capture: ChatCapture | null;
  modelId: string;
}

/** An artifact this server holds, as its metadata sidecar describes it. */
export interface RemoteDictionary {
  id: string;
  name: string;
  sourceLang: string;
  targetLang: string;
  tier: "fields" | "html";
  licence: string;
  attribution: string;
  entryCount: number;
  keyCount: number;
  blobBytes: number;
  indexBytes: number;
  schemaVersion: number;
  sourceDate?: string;
  builtAt?: string;
  /** The parts of speech it has tables of forms for. */
  formsFor?: string[];
  /** Settings put it on the server, and may take it away or bring it up to date. One that came with a deploy
      does not say so. */
  fromRelease?: boolean;
}

export interface OnlineLookup {
  source: string;
  word: string;
  entries: OnlineArticle[];
}

export interface OnlineArticle {
  headword: string;
  language?: string;
  posLabel?: string;
  ipa?: string;
  senses: { definition: string; examples?: { text: string; translation?: string | null }[] }[];
}

/* ── clips ────────────────────────────────────────────────────────────────
   Server state read through a route, like the model chain and the picture settings: owner-scoped,
   never replicated, and about what the words are *made of* rather than what they are. */

/** What this deployment's corpus holds, so Settings can say more than "on" or "off". */
export interface CorpusReadout {
  configured: boolean;
  reachable: boolean;
  ready?: boolean;
  builtAt?: string | null;
  indexedLanguages?: string[];
  videos?: number;
  segments?: number;
  /** The languages an update adds to, with the videos each has now. */
  languages?: { language: string; videos: number }[];
  /**
   * Whether the *player's* target text can be written at all.
   *
   * A different surface from the article's translation line, which is Acervo's own (spoken-clips
   * §2.13), and the one part of this that can be off with nothing saying so: the player shows one
   * grey sentence whatever the reason.
   */
  translation?: { available: boolean };
  /** Why the corpus did not answer: `slow` when it is there and only took too long. Beside a reading
      that is `reachable`, it is why the newest attempt failed and these are the last known numbers. */
  error?: string;
}

/** One day of the server's, and what its updates brought together. */
export interface GrowthDay {
  day: string;
  /** New videos; null when no update ran, which is not the same as none. */
  added: number | null;
  /** Videos in all afterwards, where that was counted. */
  total: number | null;
  byLanguage: Record<string, number>;
  /** YouTube refused, so the update stopped before every language had its share. */
  refused: boolean;
  /** Languages that could not be fetched, and those whose channels have nothing more. */
  failed: string[];
  exhausted: string[];
  error: string | null;
}

/** How the corpus grows: every day of the past year, and the two numbers each update is given. */
export interface ClipGrowth {
  nightlyVideos: number;
  videosPerLanguage: number;
  today: string;
  days: GrowthDay[];
  last: { at: string; added: number; refused: boolean; failed: boolean } | null;
}

export type GrowthNumbers = Pick<ClipGrowth, "nightlyVideos" | "videosPerLanguage">;

export interface ClipSettings {
  searchEnabled: boolean;
  /**
   * Whether the selector rejects a passage whose subject cannot be recovered from the passage.
   *
   * Off by default, deliberately: real speech is messy, and a learner meets it by walking into a
   * conversation already under way. Preserving that is what a clip is for.
   */
  selfContainedOnly: boolean;
  /** False means "following the deployment default", which is a real answer and not a gap. */
  chosen: boolean;
}

/**
 * The owner's standing rules for everything a text model writes for them. Stored on the server, so
 * every device reads the same text; empty means none.
 */
export interface PromptRules {
  rules: string;
  chosen: boolean;
  /** The most characters the server will keep. */
  limit: number;
}

/* ── jobs ─────────────────────────────────────────────────────────────────
   Work the server does on the owner's behalf. Server state, never replicated: the interface shows
   it and never does it. A job's results reach the replica the way every record does, on the pull
   that its `revision` event prompts. */

export type JobState = "queued" | "running" | "done" | "failed" | "cancelled";
export type JobStepState = "pending" | "running" | "waiting" | "done" | "skipped" | "failed";

export interface JobStep {
  name: string;
  state: JobStepState;
  done?: number;
  total?: number;
  /** An `llm_*`-style code, and the owner-facing sentence that goes with it. */
  error?: string;
  message?: string;
  /** How many times this step has waited out a busy provider. */
  rests?: number;
  /** While resting: every provider that refused and why, as one phrase the server wrote. */
  waitingOn?: string;
  /** Whatever a step reports beyond progress: `found` clips, `refused` pictures. */
  detail?: Record<string, unknown>;
}

export interface Job {
  id: string;
  ownerId: string;
  parentId: string | null;
  kind: string;
  subject: { kind: string; id: string } | null;
  input: Record<string, unknown>;
  state: JobState;
  trigger: string;
  steps: JobStep[];
  rerun: boolean;
  cancelRequested: boolean;
  dismissed: boolean;
  error: string | null;
  message: string | null;
  notBefore: string | null;
  createdAt: string;
  startedAt: string | null;
  finishedAt: string | null;
  children?: Job[];
}

/** Settings ▸ Activity: when the nightly run happens, and which of its steps are on. */
export interface ScheduleSettings {
  /** 0–23, read in the server's `timezone`. */
  hour: number;
  steps: Record<string, boolean>;
  /** False means nothing has been chosen and the deployment default is in force. */
  chosen: boolean;
  timezone: string;
  nextRunAt: string;
  lastRun: Job | null;
}

/** Settings ▸ Anki: whether Anki is kept up to date by the server, and how it last went. */
/** How the git backup's last run went (`docs/features/export.md`, "Backup to git"). */
export interface BackupRun {
  at: string;
  outcome: "committed" | "unchanged" | "failed";
  commit: string | null;
  words: number | null;
  pictures: number | null;
  /** The failure's own sentence. */
  error?: string | null;
  /** What the commit changed, as its message says it. */
  message?: string | null;
  lastSuccessAt?: string | null;
}

/** The repository the server backs this account up to. The token is only its ends, never itself. */
export interface BackupStatus {
  remote: string | null;
  token: string | null;
  lastRun: BackupRun | null;
}

export interface AnkiStatus {
  /** False on a server with no Anki sync server behind it; then neither switch can be turned on. */
  configured: boolean;
  /** Push the vocabulary to Anki a minute after it changes. */
  push: boolean;
  /** Read Anki's review state back every hour. */
  pull: boolean;
  lastPush: Job | null;
  lastPull: Job | null;
}

/* ── loops ──
   What the generator can be asked for, as `GET /loops/schema` reports it. Its catalogues are its
   own and are never copied here: a family or a format added in a later version of it appears in
   the dialog with nothing changing on this side. */
/* The meaning map of one language, as the server draws it (docs/features/meaning-map.md).
   Positions, ids and region labels — never vectors and never a sense's text, which the device joins
   from its own replica. */
export interface ServerMapPoint {
  sense: string;
  lexeme: string;
  x: number;
  y: number;
  r: number;
  h: number;
  rank: number;
  nb: number[];
}

export interface ServerMapRegion {
  id: string;
  level: "region" | "hood";
  index: number;
  x: number;
  y: number;
  count: number;
  region?: number;
  labels: { words: string[]; terms: string[]; name?: string };
}

export interface ServerMap {
  language: string;
  fingerprint: string;
  /* What `have` is compared with: the fingerprint and whether the regions are named, since naming
     changes the map without changing its layout. */
  version: string;
  model: string;
  side: number;
  words: number;
  senses: number;
  /* `pending` until the job that names the regions lands; `none` when there is nothing to name. */
  names: "pending" | "ready" | "none";
  points: ServerMapPoint[];
  regions: ServerMapRegion[];
  contours: [number, number[]][];
}

/** The map; or that the one held is current; or that there is none yet and a `map.draw` job is reading
    the rest, because the model's allowance ran out partway: `read` of `senses` so far. */
export type MapAnswer = ServerMap | { current: true; version: string } | { drawing: true; read: number; senses: number };

/** One kind of music, with the generator's own words to choose it by. */
export interface LoopFamily {
  id: string;
  label: string;
  description: string;
  /** The name of its sample, once the server has made one: `GET /loops/samples/{sample}` plays it. */
  sample: string | null;
}

/** A choice a format offers: on or off, or one of its named `choices`. */
export interface LoopSwitch {
  label: string;
  default: boolean | string;
  choices?: string[];
}

/** One kind of loop — a drill, a radio lesson, a story — in the generator's own words. */
export interface LoopFormat {
  id: string;
  label: string;
  description: string;
  switches: Record<string, LoopSwitch>;
  /** `writer` (a model that writes its lines) and `multilingual_voice` (a voice that can say two
   *  languages in one line). */
  requires: string[];
  /** What is made instead when a requirement is missing, or null when it is then refused. */
  fallback: string | null;
  /** How many bars a word takes, which is how a length is estimated before one has been made. */
  barsPerItem: number;
}

export interface LoopSchema {
  apiVersion: string;
  engineVersion: string;
  /** False means the music is not installed, or not all of it: no loop can be made. */
  ready: boolean;
  /** One recorded piece of music for each style, the same every time, instead of new music. */
  recorded: boolean;
  formats: LoopFormat[];
  /** Whether this server has a text model to write a format's lines with. */
  writerAvailable: boolean;
  /** Whether there is any model to speak with. */
  voiceAvailable: boolean;
  /** Whether the voice chosen for loops can say two languages in one line. */
  mixesLanguages: boolean;
  /** Every kind of music there is. "Surprise me" is not one of them — it is asking for none. */
  families: LoopFamily[];
  maxItems: number;
}

/** A change of music: another style, the same style afresh (nothing given), or a kept bed (both). */
export interface LoopMusic {
  family?: string;
  seed?: number;
}

export interface LoopRequest {
  deviceId: string;
  /** The vocabulary its words are from. Every word must be in it. */
  vocabularyId: string;
  /** Word ids, sampled from the scope on screen. The server never re-derives that scope. */
  lexemeIds: string[];
  format?: string;
  switches?: Record<string, boolean | string>;
  family?: string;
  /** A kept bed's seed, given only with its family: the pair is what replays it. */
  seed?: number;
}

/* ── stories ──
   The kinds of story and the styles they can be drawn in, as `GET /stories/types` reports them.
   Both are tracked config the server ships, never enums copied here: a kind added to
   `config/story-types.yaml` appears in the dialog with nothing changing on this side. */
export interface StoryTypeOption {
  id: string;
  label: string;
  emoji: string;
  /** The styles this kind suggests. "Surprise me" picks from these; the dialog offers them all. */
  styles: string[];
}

export interface StoryTypes {
  types: StoryTypeOption[];
  /** Every style the owner has left switched on, so one may be picked that no kind suggests. */
  styles: { id: string; label: string }[];
  minWords: number;
  maxWords: number;
  minParts: number;
  maxParts: number;
  defaultParts: number;
}

/** How common each of the owner's words in one language is: a Zipf figure, lower is rarer. */
export interface WordRarity {
  language: string;
  zipf: Record<string, number>;
}

export interface StoryRequest {
  deviceId: string;
  /** The vocabulary its words are from. Every word must be in it. */
  vocabularyId: string;
  /** Word ids, sampled from the scope on screen. The server never re-derives that scope. */
  lexemeIds: string[];
  typeId?: string;
  styleId?: string;
  /** The owner's own note to the writer — a setting, a narrator, a tone. Optional. */
  guidance?: string;
  /** How many parts, within the `minParts`…`maxParts` the types route reports. */
  parts?: number;
}

export interface JobRequest {
  kind: string;
  subject: { kind: string; id: string };
  /** What the job needs beyond its subject: an edited brief and style, for edit-and-draw. */
  input?: Record<string, string>;
  trigger?: "manual";
}

export class AcervoApiError extends Error {
  /**
   * What a refusal that asks the owner something carries for the device to ask it with, beside its
   * code and sentence: a capture between two vocabularies names them (`docs/features/capture.md`,
   * "Which vocabulary").
   */
  constructor(message: string, readonly status: number, readonly code: string,
              readonly asking: Readonly<Record<string, unknown>> = {}) { super(message); }
}

/** The envelope's error as thrown: its sentence, its code, and anything it asks with. */
function refusal(envelope: Envelope<unknown>, status: number): AcervoApiError {
  const { code, message, ...asking } = envelope.error ?? {};
  return new AcervoApiError(message || "The Acervo server returned an invalid response.", status, code || "request_failed", asking);
}

function timeoutSignal(milliseconds: number): AbortSignal | undefined {
  return typeof AbortSignal !== "undefined" && "timeout" in AbortSignal ? AbortSignal.timeout(milliseconds) : undefined;
}

/** The caller's own signal, if it gave one, and the timeout: whichever fires first. */
function withTimeout(signal: AbortSignal | null | undefined, milliseconds: number): AbortSignal | undefined {
  const timeout = timeoutSignal(milliseconds);
  if (!signal) return timeout;
  if (!timeout) return signal;
  return "any" in AbortSignal ? AbortSignal.any([signal, timeout]) : signal;
}

class ApiClient {
  private session: StoredSession | null = null;
  private onUnauthorized: (() => void) | null = null;

  configure(session: StoredSession | null) { this.session = session; }
  current() { return this.session; }

  /** Where a file lives, for the direct reads that do not go through the JSON envelope. */
  fileUrl(root: string, path: string): string {
    const baseUrl = this.session?.baseUrl;
    if (!baseUrl) throw new AcervoApiError("Configure the Acervo server first.", 0, "not_configured");
    return `${baseUrl}${root}${path}`;
  }

  authHeaders(): Record<string, string> {
    return this.session?.token ? { Authorization: `Bearer ${this.session.token}` } : {};
  }
  /** Called when the server rejects the stored token. The replica is deliberately kept. */
  handleUnauthorized(handler: (() => void) | null) { this.onUnauthorized = handler; }

  async call<T>(path: string, options: RequestInit = {}, anonymous = false, timeout = REQUEST_TIMEOUT): Promise<T> {
    if (!anonymous && !this.session?.token) throw new AcervoApiError("Sign in to continue.", 401, "unauthenticated");
    const baseUrl = this.session?.baseUrl;
    if (!baseUrl) throw new AcervoApiError("Configure the Acervo server first.", 0, "not_configured");
    const headers = new Headers(options.headers);
    headers.set("Accept", "application/json");
    // Only where the caller has not said otherwise: a picture is sent as a raw body with its own
    // type, and overwriting that would hand the server a WebP labelled as JSON.
    if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    if (!anonymous && this.session?.token) headers.set("Authorization", `Bearer ${this.session.token}`);
    let response: Response;
    try { response = await fetch(`${baseUrl}${API_PATH}${path}`, { ...options, headers, cache: "no-store", signal: withTimeout(options.signal, timeout) }); }
    catch (error) {
      // The caller changed its mind, which is not the server being unreachable.
      if (options.signal?.aborted) throw error;
      throw new AcervoApiError("The Acervo server could not be reached. Local vocabulary remains available.", 0, "offline");
    }
    let envelope: Envelope<T> = {};
    try { envelope = await response.json() as Envelope<T>; } catch { /* diagnosed below */ }
    if (!response.ok || envelope.error || envelope.data === undefined) {
      if (response.status === 401 && !anonymous) this.onUnauthorized?.();
      throw refusal(envelope, response.status);
    }
    return envelope.data;
  }

  /**
   * A response that is meant never to end, so it gets no timeout: the caller aborts it. Failures
   * still arrive as the envelope's error.
   */
  async stream(path: string, signal: AbortSignal): Promise<Response> {
    if (!this.session?.token) throw new AcervoApiError("Sign in to continue.", 401, "unauthenticated");
    const baseUrl = this.session.baseUrl;
    let response: Response;
    try {
      response = await fetch(`${baseUrl}${API_PATH}${path}`, {
        headers: { Accept: "text/event-stream", Authorization: `Bearer ${this.session.token}` },
        cache: "no-store",
        signal
      });
    } catch {
      throw new AcervoApiError("The Acervo server could not be reached.", 0, "offline");
    }
    if (!response.ok || !response.body) {
      if (response.status === 401) this.onUnauthorized?.();
      let envelope: Envelope<unknown> = {};
      try { envelope = await response.json() as Envelope<unknown>; } catch { /* no body to read */ }
      throw refusal(envelope, response.status);
    }
    return response;
  }

  /** A route that answers with bytes rather than an envelope, whose failures still arrive as one. */
  async bytes(path: string, options: RequestInit = {}, timeout = REQUEST_TIMEOUT): Promise<Response> {
    if (!this.session?.token) throw new AcervoApiError("Sign in to continue.", 401, "unauthenticated");
    const baseUrl = this.session.baseUrl;
    if (!baseUrl) throw new AcervoApiError("Configure the Acervo server first.", 0, "not_configured");
    const headers = new Headers(options.headers);
    if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    headers.set("Authorization", `Bearer ${this.session.token}`);
    let response: Response;
    try { response = await fetch(`${baseUrl}${API_PATH}${path}`, { ...options, headers, cache: "no-store", signal: timeoutSignal(timeout) }); }
    catch { throw new AcervoApiError("The Acervo server could not be reached.", 0, "offline"); }
    if (!response.ok) {
      if (response.status === 401) this.onUnauthorized?.();
      let envelope: Envelope<unknown> = {};
      try { envelope = await response.json() as Envelope<unknown>; } catch { /* no body to read */ }
      throw refusal(envelope, response.status);
    }
    return response;
  }

  /**
   * A body sent with its progress: through `XMLHttpRequest`, since `fetch` cannot say how much of a
   * request has gone. No timeout, as how long a large file takes depends on the connection; the
   * caller's signal stops it. Failures arrive as the envelope's error, as through `call`.
   */
  upload<T>(path: string, body: Blob, onProgress: (fraction: number) => void, signal?: AbortSignal): Promise<T> {
    if (!this.session?.token) throw new AcervoApiError("Sign in to continue.", 401, "unauthenticated");
    const { baseUrl, token } = this.session;
    return new Promise<T>((resolve, reject) => {
      const request = new XMLHttpRequest();
      request.open("PUT", `${baseUrl}${API_PATH}${path}`);
      request.setRequestHeader("Accept", "application/json");
      request.setRequestHeader("Authorization", `Bearer ${token}`);
      request.setRequestHeader("Content-Type", body.type || "application/octet-stream");
      request.upload.onprogress = (event) => { if (event.lengthComputable) onProgress(event.loaded / event.total); };
      request.onload = () => {
        let envelope: Envelope<T> = {};
        try { envelope = JSON.parse(request.responseText) as Envelope<T>; } catch { /* diagnosed below */ }
        if (request.status < 200 || request.status >= 300 || envelope.error || envelope.data === undefined) {
          if (request.status === 401) this.onUnauthorized?.();
          reject(refusal(envelope, request.status));
        } else resolve(envelope.data);
      };
      request.onerror = () => reject(new AcervoApiError("The Acervo server could not be reached. Local vocabulary remains available.", 0, "offline"));
      request.onabort = () => reject(new DOMException("The upload was stopped.", "AbortError"));
      if (signal?.aborted) { reject(new DOMException("The upload was stopped.", "AbortError")); return; }
      signal?.addEventListener("abort", () => request.abort(), { once: true });
      request.send(body);
    });
  }
}

const client = new ApiClient();

/** The route segment a recording of each kind of record is stored under: `/pronunciations/{collection}/{id}`. */
export const COLLECTIONS: Record<PronunciationTarget, string> = {
  lexeme: "lexemes", sense: "senses", example: "examples", attestation: "attestations"
};

export const backendSession = {
  current: () => client.current(),
  async restore(): Promise<StoredSession | null> {
    const session = await sessionStore.load();
    client.configure(session);
    return session;
  },
  async login(rawUrl: string, email: string, password: string): Promise<StoredSession> {
    const baseUrl = normalizeServerURL(rawUrl);
    client.configure({ baseUrl, email: email.trim(), token: "", userId: "" });
    try {
      const result = await client.call<LoginResponse>("/session", {
        method: "POST", body: JSON.stringify({ email: email.trim(), password })
      }, true);
      const session = { baseUrl, email: result.user.email, token: result.token, userId: result.user.id };
      await sessionStore.save(session);
      client.configure(session);
      return session;
    } catch (error) { client.configure(null); throw error; }
  },
  async refresh(): Promise<StoredSession | null> {
    const current = client.current();
    if (!current?.token) return current;
    try {
      const result = await client.call<LoginResponse>("/session/refresh", { method: "POST" });
      const session = { ...current, email: result.user.email, token: result.token, userId: result.user.id };
      await sessionStore.save(session);
      client.configure(session);
      return session;
    } catch (error) {
      if (error instanceof AcervoApiError && error.status === 401) {
        client.configure(null);
        await sessionStore.clear();
        return null;
      }
      return current;
    }
  },
  async logout() { client.configure(null); await sessionStore.clear(); },
  /** Drops the token but keeps the replica: the vocabulary is still the owner's. */
  async reject() { const current = client.current(); client.configure(null); if (current) await sessionStore.clear(); },
  onUnauthorized(handler: (() => void) | null) { client.handleUnauthorized(handler); },

  /**
   * A server fact, read once. Unauthenticated on the server, and asked for anonymously here so it
   * still answers while a session is being restored — but it goes through `client.call` like every
   * other route, because on the native host the server is not the page's origin.
   */
  health(): Promise<ServerHealth> {
    return client.call<ServerHealth>("/health", {}, true);
  },

  /** When the nightly run happens, and how the last one went. */
  scheduleSettings(): Promise<ScheduleSettings> {
    return client.call<ScheduleSettings>("/schedule/settings");
  },
  saveScheduleSettings(changes: { hour?: number; steps?: Record<string, boolean> }): Promise<ScheduleSettings> {
    return client.call<ScheduleSettings>("/schedule/settings", {
      method: "PUT", body: JSON.stringify(changes)
    });
  },

  /** Whether the server keeps Anki up to date, and how the last push and read went. */
  ankiStatus(): Promise<AnkiStatus> {
    return client.call<AnkiStatus>("/anki");
  },
  backupStatus(): Promise<BackupStatus> {
    return client.call<BackupStatus>("/backup");
  },
  /** Checked against the repository before it is kept. No token keeps the one already kept. */
  saveBackup(change: { remote: string; token?: string }): Promise<BackupStatus> {
    return client.call<BackupStatus>("/backup", { method: "PUT", body: JSON.stringify(change) });
  },
  removeBackup(): Promise<BackupStatus> {
    return client.call<BackupStatus>("/backup", { method: "DELETE" });
  },
  saveAnkiSettings(changes: { push?: boolean; pull?: boolean }): Promise<AnkiStatus> {
    return client.call<AnkiStatus>("/anki/settings", { method: "PUT", body: JSON.stringify(changes) });
  },
  /** Push now, or Read now: due at once, even if a push was waiting for edits to stop. */
  ankiNow(what: "push" | "pull"): Promise<Job> {
    return client.call<Job>(`/anki/${what}`, { method: "POST", body: "{}" });
  },

  /** The server's open jobs — what a client rebuilds its map from — or its recent ones. */
  async jobs(open: boolean): Promise<Job[]> {
    return (await client.call<{ jobs: Job[] }>(open ? "/jobs?open=true" : "/jobs")).jobs;
  },
  job(id: string): Promise<Job> {
    return client.call<Job>(`/jobs/${encodeURIComponent(id)}`);
  },
  loopSchema(): Promise<LoopSchema> { return client.call<LoopSchema>("/loops/schema"); },
  /* `have` is the version this device already holds; a map still current answers `current`. */
  readMap(vocabularyId: string, have?: string | null): Promise<MapAnswer> {
    const query = have ? `?have=${encodeURIComponent(have)}` : "";
    return client.call<MapAnswer>(`/map/${encodeURIComponent(vocabularyId)}${query}`, {}, false, MAP_TIMEOUT);
  },
  /* Answers 202 with the row and the job that will render it. The row exists either way: a loop
     that was asked for and not made is one with no `audioRef`, which is all "not ready" means. */
  makeLoop(request: LoopRequest): Promise<{ loop: Loop; job: Job }> {
    return client.call<{ loop: Loop; job: Job }>("/loops", { method: "POST", body: JSON.stringify(request) });
  },
  /* Renders the loop again with other music. The row is left alone until the new track lands, so the
     loop goes on playing — and describing — the music it has; 409 `loop_busy` while one is under way. */
  changeLoopMusic(loopId: string, music: LoopMusic): Promise<{ job: Job }> {
    return client.call<{ job: Job }>(
      `/loops/${encodeURIComponent(loopId)}/music`, { method: "POST", body: JSON.stringify(music) }
    );
  },
  /* A route rather than an ordinary tombstone, because the track goes with the rows: it is megabytes
     and nothing else would ever remove it, so the row and the file are written by the same party —
     the shape `removeImage` already has. */
  deleteLoop(loopId: string, deviceId: string): Promise<Loop> {
    return client.call<Loop>(
      `/loops/${encodeURIComponent(loopId)}`,
      { method: "DELETE", headers: { "X-Acervo-Device": deviceId } }
    );
  },
  /* A route rather than an ordinary tombstone, for `deleteLoop`'s reason: the kept bed's own music
     goes with it. */
  deleteBed(bedId: string, deviceId: string): Promise<Bed> {
    return client.call<Bed>(
      `/beds/${encodeURIComponent(bedId)}`,
      { method: "DELETE", headers: { "X-Acervo-Device": deviceId } }
    );
  },
  /* A style's sample, made now because the server had not reached it yet. It waits for the render,
     which is seconds alone and longer behind a loop, so it has a longer bound than a request. */
  makeSample(family: string): Promise<{ family: string; sample: string }> {
    return client.call<{ family: string; sample: string }>(
      `/loops/samples/${encodeURIComponent(family)}`, { method: "POST", body: "{}" }, false, SAMPLE_TIMEOUT
    );
  },
  /** A style's sample, by the name the schema gave it. The name carries a digest of its bytes. */
  async sampleAudio(name: string): Promise<Blob> {
    const path = name.split("/").map(encodeURIComponent).join("/");
    return (await client.bytes(`/loops/samples/${path}`)).blob();
  },
  storyTypes(): Promise<StoryTypes> { return client.call<StoryTypes>("/stories/types"); },
  /* A figure about the language rather than the record, so it is asked for, not replicated: the
     make dialogs' "Rare" order, once a session. A language with no frequency list is refused by name. */
  wordRarity(language: string): Promise<WordRarity> {
    return client.call<WordRarity>(`/words/rarity?language=${encodeURIComponent(language)}`);
  },
  /* Answers 202 with the row and the job that will write it. The row exists either way: a story
     that was asked for and never written is one with no parts, which is all "not written" means. */
  makeStory(request: StoryRequest): Promise<{ story: Story; job: Job }> {
    return client.call<{ story: Story; job: Job }>("/stories", { method: "POST", body: JSON.stringify(request) });
  },
  /* A route rather than an ordinary tombstone, for `deleteLoop`'s reason: the pictures go with the
     rows, and only the party that writes the rows can unlink them. */
  deleteStory(storyId: string, deviceId: string): Promise<Story> {
    return client.call<Story>(
      `/stories/${encodeURIComponent(storyId)}`,
      { method: "DELETE", headers: { "X-Acervo-Device": deviceId } }
    );
  },
  /* One part read aloud now, in the voice the story is already read in. The same function the
     `story.audio` step runs, so a part recorded either way is indistinguishable; the row it returns
     reaches the replica on the next pull, like a clip's. One or more model calls, with a model
     call's timeout. */
  recordStoryPart(storyId: string, partId: string, deviceId: string): Promise<StoryPart> {
    return client.call<StoryPart>(
      `/stories/${encodeURIComponent(storyId)}/parts/${encodeURIComponent(partId)}/audio`,
      { method: "POST", body: JSON.stringify({ deviceId }) },
      false,
      STORY_AUDIO_TIMEOUT
    );
  },
  enqueueJob(request: JobRequest): Promise<Job> {
    return client.call<Job>("/jobs", { method: "POST", body: JSON.stringify(request) });
  },
  cancelJob(id: string): Promise<Job> {
    return client.call<Job>(`/jobs/${encodeURIComponent(id)}/cancel`, { method: "POST", body: "{}" });
  },
  dismissJob(id: string): Promise<Job> {
    return client.call<Job>(`/jobs/${encodeURIComponent(id)}/dismiss`, { method: "POST", body: "{}" });
  },
  /** The event stream, read with `fetch` because `EventSource` cannot send the bearer header. */
  events(signal: AbortSignal): Promise<Response> {
    return client.stream("/events", signal);
  },

  pullGraph(since: number): Promise<PullResponse> {
    return client.call<PullResponse>(`/graph?schemaVersion=${SCHEMA_VERSION}&since=${since}`);
  },
  pushGraph(deviceId: string, changes: Partial<VocabularyGraph>): Promise<PushResponse> {
    return client.call<PushResponse>("/graph", {
      method: "POST",
      body: JSON.stringify({ schemaVersion: SCHEMA_VERSION, deviceId, changes })
    });
  },
  /**
   * One article, as the document the device parsed. The server works out what it means for the
   * stored entry and writes it in one transaction; `base` is the revision this replica holds of
   * each of the entry's records, so an edit made from a stale copy is refused rather than laid over
   * a newer one.
   */
  saveArticle(deviceId: string, draft: ArticleDraft, minted: string[], base: Record<string, number>,
              options: { vocabularyId?: string } = {}): Promise<ArticleSaveResponse> {
    return client.call<ArticleSaveResponse>("/articles", {
      method: "POST",
      body: JSON.stringify({
        schemaVersion: SCHEMA_VERSION, deviceId, draft, minted, base,
        // Where a new word goes. A document names its language, never its vocabulary.
        ...(options.vocabularyId ? { vocabularyId: options.vocabularyId } : {})
      })
    });
  },
  /**
   * One turn of conversation. Writes nothing — a proposal is applied to a draft on this device and
   * only a second press, through the repository, ever reaches the store.
   *
   * On `CAPTURE_TIMEOUT` rather than the ordinary read timeout: this is one model call, but a slow
   * one, and the sync timeout would abort a request that is working.
   */
  /**
   * One turn. `requestId` is minted by the device once per turn and sent on the first call, on each
   * repair and on the outcome report, so `admin log <id>` shows the whole turn as one account.
   */
  chat(deviceId: string, request: ChatRequest, requestId?: string): Promise<ChatResult> {
    return client.call<ChatResult>("/chat", {
      method: "POST",
      headers: requestId ? { "X-Request-ID": requestId } : {},
      body: JSON.stringify({
        schemaVersion: SCHEMA_VERSION,
        deviceId,
        subject: request.subject,
        reference: request.reference?.trim() || null,
        referenceSources: request.referenceSources ?? [],
        neighbours: request.neighbours ?? [],
        turns: request.turns,
        repair: request.repair ?? null
      })
    }, false, CAPTURE_TIMEOUT);
  },

  /**
   * Tells the server a proposal the device would not apply, after the repairs ran out. Writes a
   * line and nothing else: the refusal happened here, and without this it happened nowhere a log
   * could see.
   */
  chatOutcome(deviceId: string, requestId: string, report: { problem: string; proposal: unknown }): Promise<unknown> {
    return client.call("/chat/outcome", {
      method: "POST",
      headers: { "X-Request-ID": requestId },
      body: JSON.stringify({ schemaVersion: SCHEMA_VERSION, deviceId, ...report })
    });
  },

  /**
   * Submits text to the capture route and returns what it made of it. The route writes nothing: the
   * interface reviews the draft and saves it like any other article. Headless transports submit to
   * `POST /captures` instead, and the server files what it makes in the Inbox.
   */
  captureText(deviceId: string, request: CaptureRequest): Promise<CaptureResult> {
    return client.call<CaptureResult>("/capture", {
      method: "POST",
      body: JSON.stringify({
        schemaVersion: SCHEMA_VERSION,
        deviceId,
        mode: "single",
        text: request.text,
        headword: request.headword?.trim() || null,
        language: request.language ?? null,
        sourceUrl: request.sourceUrl ?? null,
        sourceTitle: request.sourceTitle ?? null,
        note: request.note ?? null,
        resolution: request.resolution ?? null,
        photoRef: request.photoRef ?? null,
        photoRegion: request.photoRegion ?? null,
        sourceKind: request.sourceKind ?? null,
        vocabulary: request.vocabulary ?? null
      })
    }, false, CAPTURE_TIMEOUT);
  },

  /** Reads a photo into a page of tappable words. The photo is sent as it is — `photoText.encodePhoto` prepares it. */
  readPhoto(photo: Blob): Promise<PhotoReading> {
    return client.call<PhotoReading>("/photo/read", {
      method: "POST",
      headers: { "Content-Type": photo.type || "image/jpeg" },
      body: photo
    }, false, PHOTO_TIMEOUT);
  },
  /** Keeps a photo pending without reading it — the square of a screenshot that was on screen. */
  storePhoto(photo: Blob): Promise<{ photoRef: string; width: number; height: number }> {
    return client.call("/photo/store", {
      method: "POST",
      headers: { "Content-Type": photo.type || "image/jpeg" },
      body: photo
    }, false, PHOTO_TIMEOUT);
  },
  /** The Photo tab opened: the server loads its sentence splitter now rather than on the first photo. */
  warmPhoto(): Promise<unknown> {
    return client.call("/photo/warm", { method: "POST", body: "{}" });
  },
  /** The quick look-up a tap makes. Aborted by `signal` when the selection moves on. */
  resolveCapture(deviceId: string, request: QuickLookUpRequest, signal?: AbortSignal): Promise<QuickLookUp> {
    return client.call<QuickLookUp>("/capture/resolve", {
      method: "POST",
      signal,
      body: JSON.stringify({
        schemaVersion: SCHEMA_VERSION,
        deviceId,
        mode: "single",
        source: request.source,
        text: request.text,
        selection: request.selection,
        vocabulary: request.vocabulary ?? null
      })
    }, false, QUICK_TIMEOUT);
  },
  /**
   * Add, for a word tapped while reading: the headless capture job (`POST /captures`), which files
   * the word in the Inbox while the owner goes on reading. Online-only and loud when it fails.
   */
  queueCapture(deviceId: string, request: InboxCapture): Promise<Job> {
    return client.call<Job>("/captures", {
      method: "POST",
      body: JSON.stringify({
        schemaVersion: SCHEMA_VERSION,
        deviceId,
        mode: "single",
        text: request.text,
        headword: request.resolution.headword,
        language: request.resolution.language,
        resolution: request.resolution,
        sourceTitle: request.sourceTitle,
        vocabulary: request.vocabulary
      })
    });
  },
  /* ── external dictionaries ────────────────────────────────────────────
     Two calls and two addresses. The list and an online lookup are ordinary JSON; the artifact
     itself is a static file read with byte ranges, so the reader can treat a dictionary the server
     holds exactly like one this device stored. */

  /** The catalogue as this owner sees it, and their chains. Owner-scoped, so it needs a session. */
  fetchModels(): Promise<ModelCatalogue> {
    return client.call<ModelCatalogue>("/models");
  },
  /**
   * Changes the chains named and returns the whole readout.
   *
   * `null` for a kind forgets the choice and returns it to the server's own order — without it, one
   * saved chain would be a one-way door, since unchecking everything is refused as an empty chain.
   * The answer is the server's, not this client's optimism, and it carries fresh availability.
   */
  saveModelSelection(chains: Record<string, ModelPair[] | null>): Promise<ModelCatalogue> {
    return client.call<ModelCatalogue>("/models/selection", {
      method: "PUT", body: JSON.stringify({ chains })
    });
  },
  /** Switches the server's checks on what models write on or off, and returns the whole readout. */
  saveCheckAnswers(on: boolean): Promise<ModelCatalogue> {
    return client.call<ModelCatalogue>("/models/selection", {
      method: "PUT", body: JSON.stringify({ checkAnswers: on })
    });
  },

  /* ── providers ──────────────────────────────────────────────────────────
     Every write answers with the whole readout, because taking a model or a provider away also
     takes it out of the orders. A key or a credentials file goes to the server once. */
  addProvider(body: ProviderBody): Promise<ProviderChange> {
    return client.call<ProviderChange>("/providers", { method: "POST", body: JSON.stringify(body) }, false, PROVIDER_TIMEOUT);
  },
  changeProvider(id: string, body: ProviderBody): Promise<ProviderChange> {
    return client.call<ProviderChange>(`/providers/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(body) }, false, PROVIDER_TIMEOUT);
  },
  checkProvider(id: string): Promise<ProviderChange> {
    return client.call<ProviderChange>(`/providers/${encodeURIComponent(id)}/check`, { method: "POST", body: "{}" }, false, PROVIDER_TIMEOUT);
  },
  removeProvider(id: string): Promise<ProviderChange> {
    return client.call<ProviderChange>(`/providers/${encodeURIComponent(id)}`, { method: "DELETE" });
  },
  /** What a provider says it has for a kind; `listed` is false where the name has to be typed. */
  providerModels(id: string, kind: string): Promise<{ kind: string; listed: boolean; models: string[] }> {
    return client.call(`/providers/${encodeURIComponent(id)}/models?kind=${encodeURIComponent(kind)}`, {}, false, PROVIDER_TIMEOUT);
  },
  providerVoices(id: string, model: string): Promise<{ listed: boolean; voices: ProviderVoice[] }> {
    return client.call(`/providers/${encodeURIComponent(id)}/voices?model=${encodeURIComponent(model)}`, {}, false, PROVIDER_TIMEOUT);
  },
  /** What this server has asked of each model, against the allowances set on them. */
  usage(): Promise<UsageReadout> {
    return client.call<UsageReadout>("/usage");
  },

  imageSettings(): Promise<ImageSettings> {
    return client.call<ImageSettings>("/images/settings");
  },
  saveImageSettings(changes: Partial<Pick<ImageSettings, "drawEnabled" | "stylesOff" | "boostVariety" | "storyContinuity">>): Promise<ImageSettings> {
    return client.call<ImageSettings>("/images/settings", {
      method: "PUT", body: JSON.stringify(changes)
    });
  },

  /** One text call covering every sense of the word. Its own timeout — a model call, not a read. */
  /** One picture's row and the whole prompt it composes to, which is never stored. */
  imagePrompt(promptId: string): Promise<ImagePromptRow> {
    return client.call<ImagePromptRow>(`/images/prompts/${encodeURIComponent(promptId)}`);
  },

  /**
   * The owner's own file, as a raw body — one part, so no multipart and no dependency for it.
   *
   * Keyed by the sense rather than by a prompt: a picture you supply may be the first thing that
   * sense ever gets, and the prompt id is derived from the sense, so the server finds or mints the
   * row at the id it was always going to have.
   */
  async attachImage(senseId: string, deviceId: string, file: Blob): Promise<ImagePromptRow> {
    return client.call<ImagePromptRow>(
      `/images/senses/${encodeURIComponent(senseId)}/picture`,
      {
        method: "PUT",
        body: file,
        headers: {
          "Content-Type": file.type || "application/octet-stream",
          "X-Acervo-Device": deviceId
        }
      },
      false,
      UPLOAD_TIMEOUT
    );
  },

  /** Remove the picture and rule the sense out. Not a tombstone — see `services/images.py`. */
  removeImage(promptId: string, deviceId: string): Promise<ImagePromptRow> {
    return client.call<ImagePromptRow>(
      `/images/prompts/${encodeURIComponent(promptId)}`,
      { method: "DELETE", headers: { "X-Acervo-Device": deviceId } }
    );
  },

  /** Every language a vocabulary may be kept in, most speakers first, from CLDR. */
  languages(): Promise<{ languages: LanguageEntry[] }> {
    return client.call<{ languages: LanguageEntry[] }>("/languages");
  },

  pronunciationSettings(): Promise<PronunciationSettings> {
    return client.call<PronunciationSettings>("/pronunciations/settings");
  },
  savePronunciationSettings(
    changes: Partial<{
      pregenerate: Partial<PronunciationPregenerate>;
      delivery: Partial<Record<PronunciationUse, PronunciationOrder>>;
      voices: VoiceChoices;
      guideVoices: VoiceChoices;
      first: FirstVoices;
      guideFirst: FirstVoices;
    }>
  ): Promise<PronunciationSettings> {
    return client.call<PronunciationSettings>("/pronunciations/settings", {
      method: "PUT", body: JSON.stringify(changes)
    });
  },

  /**
   * The clip for one spoken field: the stored one while it is current, otherwise a new recording.
   * `again` records it anew, which is "Record again". One model call, with a model call's timeout.
   */
  pronounce(collection: string, id: string, deviceId: string, again = false): Promise<Pronunciation> {
    return client.call<Pronunciation>(
      `/pronunciations/${encodeURIComponent(collection)}/${encodeURIComponent(id)}`,
      { method: "POST", body: JSON.stringify({ deviceId, again }) },
      false,
      PRONOUNCE_TIMEOUT
    );
  },

  /** Read a selection aloud, in the variety of the vocabulary it was selected in. Nothing is stored
   *  anywhere, the server included. */
  async utterance(text: string, language: string, vocabularyId: string | null = null): Promise<Utterance> {
    const response = await client.bytes(
      "/pronunciations/utterance",
      { method: "POST", body: JSON.stringify({ text, language, vocabularyId }) },
      PRONOUNCE_TIMEOUT
    );
    return { audio: await response.blob(), voice: response.headers.get("X-Acervo-Voice") || null };
  },

  /** Hear one voice read a sample of the owner's own, with its emotion. Nothing is stored. */
  async previewVoice(choice: {
    order: PronunciationOrder; language: string; provider: string; model: string; voice: string | null;
    text: string; emotion: string | null;
  }): Promise<Blob> {
    const response = await client.bytes(
      "/pronunciations/preview",
      { method: "POST", body: JSON.stringify({ ...choice, voice: choice.voice ?? "" }) },
      PRONOUNCE_TIMEOUT
    );
    return response.blob();
  },

  /**
   * A bundle's zip, sent once as it is, for `applyImport` to read the plan's files from. Answers the
   * id the plan names it by. The server keeps one waiting per owner; a new upload replaces it.
   */
  async uploadImport(bundle: Blob, onProgress: (fraction: number) => void, signal?: AbortSignal): Promise<string> {
    return (await client.upload<{ importId: string }>("/imports", bundle, onProgress, signal)).importId;
  },

  /**
   * Write an import's plan in one transaction: everything it names, or nothing
   * (`docs/features/export.md`, "Import"). `importId` is the upload its files are read from; null for
   * a plan that names no file. Answers how much was written; the records arrive with the next pull.
   */
  applyImport(deviceId: string, plan: ImportPlan, importId: string | null): Promise<ImportWritten> {
    return client.call<ImportWritten>(
      importId ? `/imports/${encodeURIComponent(importId)}` : "/imports",
      { method: "POST", body: JSON.stringify({ schemaVersion: SCHEMA_VERSION, deviceId, ...plan }) },
      false,
      IMPORT_TIMEOUT
    );
  },

  /** What the writer wrote for a loop, for an export to carry: the server is the only place it is kept. */
  loopScript(loopId: string): Promise<{ script: Record<string, unknown> | null }> {
    return client.call<{ script: Record<string, unknown> | null }>(`/loops/${encodeURIComponent(loopId)}/script`);
  },

  /* How characters are written, from the pinned stroke data the server holds. Reference data, kept
     on the device by `writing/strokeStore.ts`; a character the dataset lacks comes back in `missing`. */
  strokes(characters: string, language: StrokeLanguage): Promise<StrokeAnswer> {
    return client.call<StrokeAnswer>(`/strokes?language=${language}&characters=${encodeURIComponent(characters)}`);
  },

  /* Where Japanese words' pitch falls, from the pinned accents the server holds, kept by `accentStore.ts`. */
  accents(words: AccentWord[]): Promise<AccentAnswer> {
    return client.call<AccentAnswer>("/accents", { method: "POST", body: JSON.stringify({ words }) });
  },

  listDictionaries(): Promise<{ dictionaries: RemoteDictionary[] }> {
    return client.call<{ dictionaries: RemoteDictionary[] }>("/dictionaries");
  },
  /** Take one off the server that was installed from Settings. Installing is a job (`dictionary.install`). */
  removeDictionary(id: string): Promise<{ dictionaries: RemoteDictionary[] }> {
    return client.call<{ dictionaries: RemoteDictionary[] }>(`/dictionaries/${encodeURIComponent(id)}`, { method: "DELETE" });
  },
  lookupOnlineDictionary(source: string, word: string, language?: string): Promise<OnlineLookup> {
    const query = new URLSearchParams({ word });
    if (language) query.set("language", language);
    return client.call<OnlineLookup>(`/dictionaries/online/${encodeURIComponent(source)}?${query}`);
  },
  dictionaryFileUrl(id: string, extension: "dict" | "idx" | "json"): string {
    return client.fileUrl(DICTIONARY_PATH, `/${encodeURIComponent(id)}.${extension}`);
  },
  dictionaryHeaders(): Record<string, string> {
    return client.authHeaders();
  },

  /**
   * Where a picture lives. The route is behind bearer auth, so this URL cannot go in an `<img src>`
   * — `media.ts` fetches it with the token and hands the element a blob URL instead.
   */
  mediaFileUrl(reference: string): string {
    return client.fileUrl(MEDIA_PATH, `/${reference.split("/").map(encodeURIComponent).join("/")}`);
  },
  mediaHeaders(): Record<string, string> {
    return client.authHeaders();
  },

  /**
   * Where the corpus answers, through Acervo's own allow-listed proxy.
   *
   * A base URL and a header set rather than a method per route, because `clips.ts` hands both to
   * the *packaged* typed client — the one the retrieval repository ships and tests. Reimplementing
   * its fifteen methods here to gain Acervo's envelope would mean keeping a second copy of its
   * response types in two languages, and the proxy forwards the body verbatim so that it does not
   * have to.
   */
  speechBaseUrl(): string {
    return client.fileUrl(API_PATH, SPEECH_PATH);
  },
  speechHeaders(): Record<string, string> {
    return client.authHeaders();
  },

  clipSettings(): Promise<ClipSettings> {
    return client.call<ClipSettings>("/clips/settings");
  },
  /**
   * What the corpus holds, asked of the corpus itself — a call to another service, so it travels on
   * its own and the owner's switches never wait for it.
   */
  clipCorpus(): Promise<CorpusReadout> {
    return client.call<CorpusReadout>("/clips/corpus", {}, false, CORPUS_TIMEOUT);
  },
  /** What every night brought, which is a question to the corpus too. */
  clipGrowth(): Promise<ClipGrowth> {
    return client.call<ClipGrowth>("/clips/growth", {}, false, CORPUS_TIMEOUT);
  },
  /** For the whole server, from the next update on. A number nobody has chosen comes back null. */
  saveClipGrowth(changes: Partial<GrowthNumbers>): Promise<{ [K in keyof GrowthNumbers]: number | null }> {
    return client.call("/clips/growth", { method: "PUT", body: JSON.stringify(changes) });
  },
  saveClipSettings(
    changes: Partial<Pick<ClipSettings, "searchEnabled" | "selfContainedOnly">>
  ): Promise<ClipSettings> {
    return client.call<ClipSettings>("/clips/settings", {
      method: "PUT", body: JSON.stringify(changes)
    });
  },

  promptRules(): Promise<PromptRules> {
    return client.call<PromptRules>("/rules");
  },
  savePromptRules(rules: string): Promise<PromptRules> {
    return client.call<PromptRules>("/rules", { method: "PUT", body: JSON.stringify({ rules }) });
  },

  resetGraph(deviceId: string): Promise<ResetResponse> {
    return client.call<ResetResponse>("/graph/reset", {
      method: "POST",
      body: JSON.stringify({ schemaVersion: SCHEMA_VERSION, deviceId, confirm: "delete-all-words" })
    });
  }
};
