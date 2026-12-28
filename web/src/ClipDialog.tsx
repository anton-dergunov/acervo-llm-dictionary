/**
 * A meaning's clip: watch it, find another, or take it off — and find one where there is none.
 *
 * A meaning has a clip or it does not, and both open here. The owner searches the corpus in their own
 * words, plays a passage, and takes it or closes the dialog, which changes nothing.
 *
 * Acervo owns the dialog, the packaged player owns playback.
 *
 * That split is the retrieval package's own contract — it renders a bounded excerpt with its own
 * transport, progressive source text, a direct-source fallback, keyboard control and a
 * reduced-motion mode, and it **deliberately owns no modal**, because a modal belongs to whatever
 * application is showing it.
 *
 * The player is fetched by `clipRef` rather than rebuilt from the stored fields, because the corpus
 * is the authority on where a passage starts and ends and may have re-cut it since the clip was
 * saved. When it cannot be reached, the stored reference, start and end are still a real citation
 * and a real link — which is the whole reason those five fields are on the record rather than
 * fetched. Reading a clip example therefore works offline like every other read; only *pressing*
 * one needs the network, and YouTube is on the other side of it regardless.
 *
 * `lazy()` because the player carries the YouTube iframe API and is the single largest thing in the
 * bundle that most sessions never open.
 */

import { Suspense, lazy, useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import {
  clipFor, directLink, matchIn, searchClips, speechLabels, SpeechRetrievalApiError, translationFor,
  type ClipView, type FoundClip, type StoredClip, type TranslationJob
} from "./clips";
import { useFeatures } from "./features";
import { formatClock } from "./format";
import { PlayIcon } from "./icons";

/* The player's stylesheet is imported **statically**, so it lands in the one CSS file the entry
   already produces, while the component itself stays lazy.

   Importing it inside `lazy()` looked tidier and broke the macOS app outright. Vite splits a
   dynamically imported stylesheet into its own chunk and preloads it through a helper that resolves
   the path *relative to the importing chunk* — and `base: "./"` means that is `assets/`, so
   `assets/styles-….css` became `acervo://app/assets/assets/styles-….css` and the app died on
   "Unable to preload CSS" the first time anyone pressed a clip. It costs 12 KB in the main
   stylesheet to have no dynamically loaded CSS at all, and `verify_pwa.py` now holds the build to
   that. */
import "@spoken-usage-retrieval/react/styles.css";

const SpeechClipPlayer = lazy(async () =>
  ({ default: (await import("@spoken-usage-retrieval/react/player")).SpeechClipPlayer })
);

export function ClipDialog({ stored, headword, query, language, variety, glossLang, onClose, onRemove, onTake }: {
  /** The clip the meaning has. Null where it has none, and then the dialog opens on the search. */
  stored: StoredClip | null;
  headword: string;
  /** What the search starts with: the word's dictionary form, which is what the corpus is keyed on. */
  query: string;
  language: string;
  /** Whose speakers the search puts first (`es-MX`), or null for nobody in particular. */
  variety: string | null;
  /** What the player's target text is asked for in. The vocabulary's first gloss language. */
  glossLang: string | null;
  onClose(): void;
  /**
   * Taking the clip off the word. Here rather than under the clip in the article: you decide a clip
   * is wrong having watched it, and a remove link under every clip was noise on every read.
   */
  onRemove?(): void;
  /** Use this passage as the meaning's clip. Absent where there is nothing stored to give one to. */
  onTake?(passage: StoredClip): void;
}) {
  const { clips } = useFeatures();
  const [searching, setSearching] = useState(stored === null);
  /** A passage from the search, being tried. It is not the meaning's until it is taken. */
  const [tried, setTried] = useState<StoredClip | null>(null);
  const body = useRef<HTMLDivElement | null>(null);
  const shown = tried ?? stored;

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  /* The player is above the list, which may be scrolled a long way down it. */
  useEffect(() => { if (tried && body.current) body.current.scrollTop = 0; }, [tried]);

  const source = stored?.videoChannel || stored?.videoTitle || "Clip";

  return <div className="modal-backdrop" role="presentation"
    onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <section className="settings clip-dialog" role="dialog" aria-modal="true"
      aria-labelledby="clip-dialog-title">
      <header>
        <h2 id="clip-dialog-title">{stored ? <>“<span lang={language}>{headword}</span>” in {source}</> : <>Find a clip for “<span lang={language}>{headword}</span>”</>}</h2>
        <button className="close" onClick={onClose} aria-label="Close">×</button>
      </header>

      <div className="settings-body" ref={body}>
        {shown && <Playing key={shown.clipRef ?? shown.videoRef} stored={shown} headword={headword}
          glossLang={glossLang} trying={tried !== null} />}

        {tried && onTake && <div className="image-actions clip-try">
          <button type="button" className="primary" onClick={() => { onTake(tried); onClose(); }}>Use this clip</button>
          {stored && <button type="button" onClick={() => setTried(null)}>Back to the current clip</button>}
        </div>}

        {!searching && ((onTake && clips) || onRemove) && <p className="clip-dialog-actions">
          {onTake && clips && <button type="button" className="link-btn clip-another" onClick={() => setSearching(true)}>
            Find another clip</button>}
          {onRemove && <button type="button" className="link-btn clip-remove" onClick={onRemove}>Remove this clip</button>}
        </p>}

        {searching && <ClipSearch start={query} language={language} variety={variety} current={stored?.clipRef ?? null}
          tried={tried?.clipRef ?? null}
          onTry={(passage) => setTried(passage.clipRef === stored?.clipRef ? null : passage)} />}

        {searching && onRemove && <p className="clip-dialog-actions">
          <button type="button" className="link-btn clip-remove" onClick={onRemove}>Remove this clip</button>
        </p>}
      </div>
    </section>
  </div>;
}

/** How many kinds of speech a row of the search names. The player has room for them all. */
const ROW_STYLES = 2;

/**
 * The corpus, searched in the owner's own words.
 *
 * It searches once on opening, since the word itself is nearly always the right first question, and
 * then whenever the owner asks. The field takes no focus: on a tablet that would raise the keyboard
 * over the list it has just filled.
 */
function ClipSearch({ start, language, variety, current, tried, onTry }: {
  start: string;
  language: string;
  variety: string | null;
  /** The passage the meaning has now, marked in the list rather than hidden from it. */
  current: string | null;
  tried: string | null;
  onTry(passage: StoredClip): void;
}) {
  const [text, setText] = useState(start);
  const [asked, setAsked] = useState({ query: start });
  const [found, setFound] = useState<FoundClip[] | null>(null);
  const [trouble, setTrouble] = useState<string | null>(null);
  const section = useRef<HTMLElement | null>(null);

  /* Under a clip that is playing the list starts below the fold, so its arrival is brought into view:
     the owner asked for it. Not before it arrives, when there is nothing yet to scroll to. */
  useEffect(() => { if (found) section.current?.scrollIntoView?.({ block: "start" }); }, [found]);

  useEffect(() => {
    const cancel = new AbortController();
    setFound(null);
    setTrouble(null);
    searchClips(language, asked.query, variety, cancel.signal)
      .then((passages) => { if (!cancel.signal.aborted) setFound(passages); })
      .catch((error: unknown) => { if (!cancel.signal.aborted) setTrouble(searchTrouble(error)); });
    return () => cancel.abort();
  }, [language, variety, asked]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (text.trim()) setAsked({ query: text.trim() });
  };

  return <section ref={section} className="clip-search" aria-label="Find a clip">
    <form onSubmit={submit}>
      <input type="search" aria-label="Search recorded speech" lang={language} value={text}
        enterKeyHint="search" autoCapitalize="none" autoCorrect="off" spellCheck={false}
        onChange={(event) => setText(event.target.value)} />
      <button type="submit" disabled={!text.trim()}>Search</button>
    </form>
    {trouble !== null
      ? <p className="hint" role="alert">{trouble}</p>
      : found === null
        ? <p className="hint" role="status">Searching recorded speech…</p>
        : found.length === 0
          ? <p className="hint" role="status">Nobody says “{asked.query}” in the recordings. Try another form of the word.</p>
          : <ul className="clip-results">
              {found.map((passage) => <li key={passage.clipRef}>
                <button type="button" className={`clip-result${passage.clipRef === tried ? " on" : ""}`}
                  aria-pressed={passage.clipRef === tried} onClick={() => onTry(passage)}>
                  <span className="t" lang={language}><Matched passage={passage} /></span>
                  <span className="src">
                    <Source passage={passage} />
                    {passage.clipRef === current && <span className="in-use">In use</span>}
                  </span>
                </button>
              </li>)}
            </ul>}
  </section>;
}

/** Whose passage it is, what their speech is like, and the video. A part the corpus lacks is left out. */
function Source({ passage }: { passage: FoundClip }) {
  const about = [speechLabels(passage, ROW_STYLES), passage.videoTitle].filter(Boolean).join(" · ");
  return <>
    {passage.videoChannel && <span className="ch">{passage.videoChannel}</span>}
    {passage.videoChannel && about && " · "}{about}
  </>;
}

function Matched({ passage }: { passage: StoredClip }) {
  const form = passage.matchedForm;
  const at = form ? passage.text.indexOf(form) : -1;
  if (!form || at < 0) return <>{passage.text}</>;
  return <>{passage.text.slice(0, at)}<b>{form}</b>{passage.text.slice(at + form.length)}</>;
}

/** The corpus refuses a query it will never serve with a sentence of its own, which is the useful one. */
function searchTrouble(error: unknown): string {
  if (error instanceof SpeechRetrievalApiError && error.status < 500) return error.message;
  return "The spoken-usage corpus could not be reached. Try again in a moment.";
}

/** One passage in the player: the clip the meaning has, or one from the search being tried. */
function Playing({ stored, headword, glossLang, trying }: {
  stored: StoredClip;
  headword: string;
  glossLang: string | null;
  trying: boolean;
}) {
  const { clips } = useFeatures();
  const [view, setView] = useState<ClipView | null>(null);
  const [translation, setTranslation] = useState<TranslationJob | null>(null);
  /**
   * Whether the corpus has been asked yet.
   *
   * `translationFor` answers `null` for every way of having no target text — no chain, no
   * credential, the service down — and the player renders nothing at all for that, so the line
   * under the sentence was simply absent and there was no way to tell "still working" from "this
   * will never arrive". Acervo says which, below.
   */
  const [asking, setAsking] = useState(true);
  /** A retry in flight, so the player says "Translating…" rather than repeating the failure. */
  const [retrying, setRetrying] = useState(false);
  /** Its own controller, because a retry outlives the effect that started it and can poll for two
      minutes — closing the dialog has to stop it as surely as it stops the first ask. */
  const retryCancel = useRef<AbortController | null>(null);
  useEffect(() => () => retryCancel.current?.abort(), []);

  useEffect(() => {
    // No corpus on this server: the citation is all there is, and there is nobody to ask.
    if (!clips) { setView({ clip: null, stored, unreachable: false }); return; }
    const cancel = new AbortController();
    let live = true;
    clipFor(stored, cancel.signal).then((found) => { if (live) setView(found); });
    return () => { live = false; cancel.abort(); };
  }, [stored.clipRef, stored.videoRef, clips]);

  /* The sentence is Acervo's; the *alignment* of it is the service's.

     The article already carries a translation of this clip — the clip-selection call wrote it into
     the graph — so it is shown at once, offline, with no round trip, and it is the same wording the
     article shows. What the corpus is asked for is the word graph **for that sentence**: one
     provider call instead of two, and nothing that can disagree with the page behind it. Asking it
     to translate afresh gave a second wording for the same passage and no way to say which was
     right (spoken-clips §2.13, amended). */
  const stored_text = stored.translation;
  const target_lang = stored.translationLang ?? glossLang;

  useEffect(() => {
    /* "Not fetched yet" is not "nothing to align", and the two used to share this branch. On the
       first pass `view` is null, so the guard below turned asking off before anything had been
       asked — and the commit that mounted the player mounted the line under it too, saying the
       corpus could not be reached, until the effect ran again a moment later and took it away.
       That is the flicker the comment in `TranslationLine` says was designed out: a line appearing
       and going, moving the sentence the reader had started. */
    if (!view) return;
    // Nothing to align, so nothing is outstanding — otherwise the line below would say it was
    // still working forever, on a clip it was never going to ask about.
    if (!view.clip || !target_lang || !stored_text) { setAsking(false); return; }
    const cancel = new AbortController();
    let live = true;
    setAsking(true);
    translationFor(view.clip.segment_id, target_lang, cancel.signal, false, stored_text)
      .then((job) => { if (live) { setTranslation(job); setAsking(false); } });
    return () => { live = false; cancel.abort(); };
    // `view` itself, not its segment id: a clip the corpus no longer holds has no id, so keying on
    // one meant the arrival of that answer did not re-run this.
  }, [view, target_lang, stored_text]);

  /* The player already draws a retry beside a failed translation; this is the callback it needs to
     render one. It matters more than a convenience: the corpus remembers a stage that produced
     unusable output and answers from that memory ever after, so a clip attempted under a broken
     configuration cannot recover on its own. `retryFailed` is the only thing that re-asks. */
  const retry = useCallback(() => {
    const segmentId = view?.clip?.segment_id;
    if (!segmentId || !glossLang) return;
    retryCancel.current?.abort();
    const cancel = new AbortController();
    retryCancel.current = cancel;
    setRetrying(true);
    void translationFor(segmentId, glossLang, cancel.signal, true, stored_text ?? undefined)
      .then((job) => {
      if (cancel.signal.aborted) return;
      setTranslation(job);
      setRetrying(false);
      setAsking(false);
    });
  }, [view?.clip?.segment_id, glossLang]);

  const speech = view?.clip ? speechLabels(view.clip.video) : "";

  return <>
        {view === null && <p className="hint">Fetching the clip…</p>}

        {view?.clip && <Suspense fallback={<p className="hint">Loading the player…</p>}>
          <SpeechClipPlayer
            clip={view.clip}
            sourceLanguage={view.clip.source_language}
            accessibleName={`Clip for ${headword}`}
            /* The article's own sentence, on screen before anything is asked. The corpus only
               ever returns this same text back (it is what was sent), so the fallback here is not
               a placeholder that gets replaced — it is the final wording from the first frame. */
            targetText={translation?.result?.target_text ?? stored_text}
            targetLanguage={target_lang}
            /* Complete the moment there is a sentence, which there is immediately. What is still
               outstanding is the word graph, and `alignmentStatus` is the field that says so. */
            translationStatus={
              retrying ? "running" : translation?.status ?? (stored_text ? "complete" : "not_requested")
            }
            translationProvenance={translation?.result?.provenance ?? null}
            alignmentStatus={translation?.result?.alignment_status ?? "unavailable"}
            alignmentGroups={translation?.result?.alignment_groups ?? null}
            alignmentGraph={translation?.result?.alignment_graph ?? null}
            /* Where the headword sits in the Spanish. The corpus cannot say — a clip fetched by id
               carries no match span, because a segment id does not know what was searched for — but
               the stored example names the form, so Acervo can. Without it the translation was
               marked and the sentence it translates was not, which read as a bug because it was. */
            match={matchIn(stored, view.clip.source_text)}
            onTranslationRetry={retry}
          />
          {/* Under the channel's name, which is the player's last line. */}
          {speech && <p className="clip-speech">{speech}</p>}
        </Suspense>}

        {/* The player draws its own line once it has a job to draw one from. Until then — and when
            the corpus never answers — this is the only thing that says so. A translation that
            simply appears one day, with nothing in its place meanwhile, reads as broken. */}
        {view?.clip && trying && <p className="hint clip-translation">
          It is translated when you use it.
        </p>}
        {view?.clip && !trying && <TranslationLine
          text={stored_text}
          asking={asking || retrying}
          job={translation}
          onRetry={retry}
        />}

        {view && !view.clip && <Stored stored={stored} corpus={clips} unreachable={view.unreachable} />}
  </>;
}

/**
 * What is still outstanding under the sentence, in one line.
 *
 * **Its subject changed when the sentence stopped being the thing in doubt.** The translation is
 * the article's own and is on screen from the first frame, so the only question left is whether the
 * corpus managed to align it word by word — a nicety, not the content. So a failure here says so
 * mildly and offers a retry, rather than reporting a missing translation that is plainly visible
 * above it. A word with no stored translation at all is the one case where the sentence really is
 * absent, and it says that instead.
 */
function TranslationLine({ text, asking, job, onRetry }: {
  text: string | null;
  asking: boolean;
  job: TranslationJob | null;
  onRetry(): void;
}) {
  if (!text) {
    return <p className="hint clip-translation">
      This clip was saved without a translation, so there is nothing to show under it.
    </p>;
  }
  // Aligned. The player is drawing the interactive version and there is nothing to add.
  if (job?.status === "complete" && job.result?.alignment_graph) return null;
  // **While it is still asking, this says nothing and occupies nothing.** It used to announce
  // "Linking the words…" here, which was a paragraph with a rule above it and twenty pixels of its
  // own — so the moment the graph arrived and this returned null, the dialog collapsed by the
  // height of a line and everything in it moved. What the reader saw was the sentence they had
  // started reading shifting under them, and the natural conclusion was that the *text* had
  // changed. The linking is a nicety that finishes in a second or two and needs no narration; the
  // states worth a line are the ones below, where something is actually wrong and there is
  // something to do about it.
  if (asking) return null;
  return <p className="hint clip-translation">
    {job === null
      ? "The spoken-usage corpus could not be reached, so the words are not linked."
      : "The words could not be linked."}
    <button className="link-btn" onClick={onRetry}>Try again</button>
  </p>;
}

/**
 * What a clip is when the corpus cannot be asked: the sentence, and a link that opens at the moment.
 *
 * Deliberately not an error screen. The record holds a real citation — a video, a title, a channel
 * and a start — and that was always the point of storing them rather than only the segment id.
 */
function Stored({ stored, corpus, unreachable }: { stored: StoredClip; corpus: boolean; unreachable: boolean }) {
  return <div className="clip-stored">
    <p className="t">{stored.text}</p>
    {stored.translation && <p className="tr">{stored.translation}</p>}
    {corpus && <p className="hint">
      {unreachable
        ? "The spoken-usage corpus could not be reached, so the player is unavailable."
        : "This segment is no longer in the corpus."}
      {" "}The clip itself is still where it was.
    </p>}
    <div className="foot">
      {stored.videoChannel && <span className="prov">{stored.videoChannel}</span>}
      <span className="label">starts at {formatClock(stored.videoStart)}</span>
    </div>
    <a className="clip" href={directLink(stored)} target="_blank" rel="noreferrer noopener">
      <span className="pl"><PlayIcon /></span>
      <span className="ti">{stored.videoTitle ?? "Open the video"}
        <span>opens at {formatClock(stored.videoStart)}</span></span>
    </a>
  </div>;
}
