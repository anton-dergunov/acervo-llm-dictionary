/**
 * Every call to the spoken-usage corpus, and nothing else makes one.
 *
 * The rule `sync.ts` lives by for the graph and `dictionaries.ts` for dictionaries. A clip example
 * renders from its stored fields, so the article reads offline like every other read; pressing one
 * needs the network, because YouTube is on the other side of it regardless.
 *
 * The corpus is reached through Acervo's own allow-listed proxy, never directly: that is what keeps
 * the retrieval service on the internal network with no second hostname, no second CORS
 * configuration, and its operator token nowhere near a browser (`docs/features/spoken-clips.md`
 * §2.9).
 *
 * **The packaged client is used unchanged.** `createSpeechRetrievalClient` is given Acervo's proxy
 * as its base URL and a `fetch` that carries the session token, so the client the retrieval
 * repository ships and tests is the one that runs — no second implementation of its fifteen routes
 * and no second copy of its response types.
 */

import { createSpeechRetrievalClient, SpeechRetrievalApiError, type SpeechRetrievalClient }
  from "@spoken-usage-retrieval/react/client";
import type { MatchSpan, SpeechClip, TranslationJob }
  from "@spoken-usage-retrieval/react/types";
import { backendSession } from "./api";
import type { Example } from "./domain";

export type { MatchSpan, SpeechClip, TranslationJob };
export { SpeechRetrievalApiError };

/** Built per call rather than held, because signing out must not leave a client with a stale token. */
function corpus(): SpeechRetrievalClient {
  const headers = backendSession.speechHeaders();
  return createSpeechRetrievalClient({
    baseUrl: backendSession.speechBaseUrl(),
    fetch: (input, init) => {
      const merged = new Headers(init?.headers);
      Object.entries(headers).forEach(([name, value]) => merged.set(name, value));
      return fetch(input, { ...init, headers: merged, cache: "no-store" });
    }
  });
}

/**
 * What the player is opened with: the corpus's current clip, or the stored example alone.
 *
 * Asked for by `clipRef` rather than rebuilt from the stored fields, because the corpus is the
 * authority on where a passage starts and ends and may have re-cut it since. When it has, that id is
 * gone, and the clip is asked for by its place in the video and its sentence. When it cannot be
 * reached the stored reference, start and end are still a playable citation — which is the whole
 * reason those fields are on the record rather than fetched.
 */
export interface ClipView {
  clip: SpeechClip | null;
  /** The stored fallback, always present. `null` clip plus this is the offline case. */
  stored: StoredClip;
  unreachable: boolean;
}

export interface StoredClip {
  videoRef: string;
  videoTitle: string | null;
  videoChannel: string | null;
  videoStart: number;
  videoEnd: number | null;
  clipRef: string | null;
  text: string;
  translation: string | null;
  /** Carried rather than assumed. `Example` holds it under a XOR with `translation`, and
      substituting `glossLangs[0]` was right for every record written today and not guaranteed for
      one written before the vocabulary's languages were last changed. */
  translationLang: string | null;
  matchedForm: string | null;
}

/**
 * Where the headword sits in the stored sentence, for the player to mark.
 *
 * The corpus cannot supply this: `GET /clips/{id}` returns a clip, and a clip has no match span
 * because a segment id does not know which word was being looked for — only a *search* does. Acervo
 * does know, because the example it stored names the form, and `domain.ts` already refuses to store
 * a `matchedForm` that does not occur verbatim in the text. So the span is computed here rather
 * than fetched, and the word the reader opened the passage for is the one that gets marked.
 *
 * Offsets are in code points of `shown`, not UTF-16 units: the player slices by `Array.from`, and a sentence
 * with an emoji or an astral character before the match would otherwise mark the wrong place.
 */
export function matchIn(stored: StoredClip, shown: string = stored.text): MatchSpan | undefined {
  const form = stored.matchedForm;
  if (!form) return undefined;
  const before = stored.text.indexOf(form);
  if (before < 0) return undefined;
  /* `shown` is what the player has. For a clip found again by its place it can be worded a little
     differently, because the corpus may read other captions of the video now: another case, a word
     more or less. Of several places it is the one nearest to where it was, counted from the start. */
  const letters = Array.from(shown);
  const wanted = Array.from(form);
  const place = Array.from(stored.text.slice(0, before)).length;
  const isHere = (at: number, same: (one: string, other: string) => boolean) =>
    wanted.every((letter, index) => at + index < letters.length && same(letters[at + index], letter));
  const nearest = (same: (one: string, other: string) => boolean) => letters
    .map((_, at) => at).filter((at) => isHere(at, same))
    .sort((one, other) => Math.abs(one - place) - Math.abs(other - place))[0];
  const start = nearest((one, other) => one === other)
    ?? nearest((one, other) => one.toLowerCase() === other.toLowerCase());
  if (start === undefined) return undefined;
  const end = start + wanted.length;
  return { text: letters.slice(start, end).join(""), char_start: start, char_end: end, accent_exact: true };
}

export function storedClipOf(example: Example): StoredClip | null {
  if (!example.videoRef) return null;
  return {
    videoRef: example.videoRef,
    videoTitle: example.videoTitle,
    videoChannel: example.videoChannel,
    videoStart: example.videoStart ?? 0,
    videoEnd: example.videoEnd,
    clipRef: example.clipRef,
    text: example.text,
    translation: example.translation,
    translationLang: example.translationLang,
    matchedForm: example.matchedForm
  };
}

export async function clipFor(stored: StoredClip, signal?: AbortSignal): Promise<ClipView> {
  if (!stored.clipRef) return { clip: null, stored, unreachable: false };
  const isGone = (error: unknown) => error instanceof SpeechRetrievalApiError && error.status === 404;
  try {
    return { clip: await corpus().clip(stored.clipRef, { signal }), stored, unreachable: false };
  } catch (error) {
    if (!isGone(error)) return { clip: null, stored, unreachable: true };
  }
  /* The corpus cuts this moment differently now, so the id leads nowhere. The words are still there,
     and the sentence finds them: the saved seconds alone would take in words of its neighbours. */
  try {
    const clip = await corpus().clipAt({
      videoUrl: stored.videoRef, start: stored.videoStart, end: stored.videoEnd ?? stored.videoStart + 1,
      text: stored.text, signal
    });
    return { clip, stored, unreachable: false };
  } catch (error) {
    // Gone altogether, such as with a video deleted at the source. The stored citation still names a
    // real moment, so this is the fallback, not an error.
    return { clip: null, stored, unreachable: !isGone(error) };
  }
}

/**
 * The corpus's own tag for a language: a `zh-Hans` vocabulary is searched in its `zh`. Only a tag
 * that says more than the language can differ, so only for one of those is the corpus asked.
 */
async function indexedAs(language: string, signal?: AbortSignal): Promise<string> {
  const indexed = (await corpus().status({ signal })).indexed_languages;
  const written = (tag: string) => {
    const { language: base, script } = new Intl.Locale(tag).maximize();
    return `${base}-${script}`;
  };
  return indexed.find((tag) => tag === language)
    ?? indexed.find((tag) => written(tag) === written(language)) ?? language;
}

/** A passage from a search: the clip it becomes if taken, and what its channel is like. */
export interface FoundClip extends StoredClip, SpeechLabels {}

/** The corpus's own words for a channel, free text in English. One added by hand may have none. */
export interface SpeechLabels {
  varieties?: string[] | null;
  speech_style?: string[] | null;
}

/**
 * What kind of speech a channel is, in one line: "Mainland China, Mandarin · slow speech, beginner".
 * Empty where the corpus has no labels for it.
 *
 * `styles` is how many kinds of speech there is room for. Varieties are never cut: a channel that
 * mixes speakers would then seem to have only the first country's.
 */
export function speechLabels({ varieties, speech_style }: SpeechLabels, styles?: number): string {
  return [varieties ?? [], (speech_style ?? []).slice(0, styles)]
    .map((labels) => labels.join(", ")).filter(Boolean).join(" · ");
}

/** The most passages one search shows: the corpus answers with no more than this. */
const SEARCH_LIMIT = 50;

/**
 * The passages the corpus has for some words, for the owner to choose from.
 *
 * Shaped as a stored clip, because that is what each becomes if it is taken — so the list, the player
 * and the article all read one shape. There is no translation: none exists until one is chosen. The
 * corpus answers per *occurrence*, so a passage saying the word twice is kept once.
 *
 * `variety` (`es-MX`) puts that country's speakers first and hides nobody else's.
 */
export async function searchClips(language: string, query: string, variety: string | null,
                                  signal?: AbortSignal): Promise<FoundClip[]> {
  const answer = await corpus().search({
    language: language.includes("-") ? await indexedAs(language, signal) : language, query, variety: variety ?? undefined, matchMode: "auto", order: "ranked", limit: SEARCH_LIMIT, signal
  });
  const seen = new Set<string>();
  return answer.results.filter((row) => !seen.has(row.segment_id) && seen.add(row.segment_id)).map((row) => ({
    videoRef: row.video.url,
    videoTitle: row.video.title,
    videoChannel: row.video.channel,
    videoStart: Math.max(0, Math.floor(row.clip_start)),
    videoEnd: Math.ceil(row.clip_end),
    clipRef: row.segment_id,
    text: row.sentence,
    translation: null,
    translationLang: null,
    matchedForm: row.sentence.includes(row.match.text) ? row.match.text : null,
    varieties: row.video.varieties,
    speech_style: row.video.speech_style
  }));
}

/**
 * Ask the corpus to align the article's own translation of this clip, and poll until it settles.
 *
 * **Acervo already has the sentence, and hands it over.** The clip-selection call wrote a
 * translation into the graph beside the example, so it replicates to the phone and reads offline.
 * Asking the corpus to translate the clip *again* produced a second, differently worded sentence
 * for the same passage, cost two provider calls and up to two minutes, and left the player and the
 * article disagreeing in front of the reader with no way to say which was right.
 *
 * So `targetText` is supplied and only the alignment stage runs: one provider call, the article's
 * own wording on screen, and the word graph computed for *that* — which is the thing the corpus can
 * do that Acervo cannot (spoken-clips §2.13, amended). A deployment with no translation provider at
 * all still gets its own sentence back.
 *
 * **`retryFailed` is the way out of a cached refusal.** The service remembers a stage that produced
 * unusable output and answers from that memory, `cache_hit` and all, on every later request — which
 * is correct (a bad answer is not worth paying for twice) and means a clip that failed under a
 * broken configuration keeps failing after the configuration is fixed. Only this flag re-asks, so
 * it is what the player's retry button is wired to.
 */
export async function translationFor(segmentId: string, targetLanguage: string,
                                     signal?: AbortSignal, retryFailed = false,
                                     targetText?: string): Promise<TranslationJob | null> {
  const client = corpus();
  try {
    let job = await client.requestTranslation(
      segmentId, { targetLanguage, retryFailed, targetText, signal }
    );
    /* Bounded on purpose: the modal is open and somebody is waiting. Giving up leaves the source
       text and the article's own line, which is the state the player is designed to render anyway.

       The bound is two chained provider calls, not one — translate, then align — and only the
       first viewer of a clip ever pays it, because the service caches what it produced. Thirty
       seconds was under a single call's timeout and turned a slow success into a spinner that
       never resolved. */
    const deadline = Date.now() + 120_000;
    while ((job.status === "queued" || job.status === "running") && Date.now() < deadline) {
      await new Promise((resolve) => setTimeout(resolve, 700));
      if (signal?.aborted) return null;
      job = await client.translation(job.job_id, { signal });
    }
    /* Said out loud. The job carries the reason it failed and the player, by design, renders one
       sentence for every way that can happen — so without this the difference between "no provider
       is credentialed", "the model returned prose" and "the segment was translated before the
       chain changed" is one identical line of grey text. */
    if (job.status !== "complete") {
      console.warn(`Acervo: the clip translation ended ${job.status}`,
                   job.error?.code ?? "", job.cache_hit ? "(from the corpus's cache)" : "");
    }
    return job;
  } catch (error) {
    /* Not configured, not credentialed, or not reachable. The player has a defined state for having
       no target text, and it is the same one a deployment with no chain always shows — so this is
       not an error to put in front of the reader.

       It is said out loud, though. Swallowed in silence, "the speech container has no chain" and
       "the corpus is down" and "this segment has no translation yet" are one blank space, and there
       is nothing to look at while working out which. */
    console.warn("Acervo: no target text for this clip", error);
    return null;
  }
}

/** The corpus's own reading, for Settings. */
export function corpusStatus(signal?: AbortSignal) {
  return corpus().status({ signal });
}

export function corpusStatistics(signal?: AbortSignal) {
  return corpus().statistics({ signal });
}

/** The channel catalogue is the retrieval service's; Acervo ships no copy and edits it through here. */
export function channels(language?: string, signal?: AbortSignal) {
  return corpus().channels(language, { signal });
}

export function setChannelEnabled(language: string, channelId: string, enabled: boolean) {
  return corpus().setChannelEnabled(language, channelId, enabled);
}

export function addChannel(channel: Parameters<SpeechRetrievalClient["addChannel"]>[0]) {
  return corpus().addChannel(channel);
}

/** Also deletes the channel's downloaded captions. Refused with `corpus_busy` while the corpus updates. */
export function removeChannel(language: string, channelId: string) {
  return corpus().removeChannel(language, channelId);
}

/** A direct link, for when the service is unreachable and the player cannot be built. */
export function directLink(stored: StoredClip): string {
  const start = Math.max(0, Math.floor(stored.videoStart));
  if (!/youtube\.com|youtu\.be/.test(stored.videoRef)) return stored.videoRef;
  const separator = stored.videoRef.includes("?") ? "&" : "?";
  return `${stored.videoRef}${separator}t=${start}`;
}
