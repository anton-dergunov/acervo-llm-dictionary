import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import AddView, { type AddTab, type CaptureSeed } from "./AddView";
import type { Bed, ImagePrompt, Loop } from "./domain";
import AskDock, { type AskOptions, type Detent } from "./AskDock";
import ReviewBar from "./ReviewBar";
import MadeBar from "./MadeBar";
import SelectionBar from "./SelectionBar";
import type { WordSource } from "./WordPicker";
import { clearSelected, restoreSelected, toggleSelected, useSelectedIds } from "./wordSelection";
import LoopDialog from "./LoopDialog";
import LoopMusicDialog from "./LoopMusicDialog";
import LoopView from "./LoopView";
import { LookUpContext, LookUpSheet, useLookUp, type LookUpServices, type ReadingPlace } from "./LookUpSheet";
import StoryDialog from "./StoryDialog";
import StoryView from "./StoryView";
import { MapView } from "./MapView";
import type { MapCamera } from "./meaningMap";
import * as loopPlayer from "./loops";
import {
  applyOps, diffDrafts, EditRefused, refusalOf, type DraftDiff, type EditOp, type FoldedPhoto
} from "./articleEdit";
import type { KeptPhoto } from "./PhotoCapture";
import { imagePromptId, newId } from "./ids";
import {
  backendSession, type CaptureFoldable, type CaptureHealth, type CaptureRequest, type QuickLookUpRequest,
  type ChatCapture, type ChatNeighbour,
  type ChatProposal, type ChatSubject, type ChatTurn, type ImageStyle, type LoopMusic
} from "./api";
import {
  forgetCachedLookups, hydrateGlosses, lookup as lookupDictionaries, searchDictionaries,
  type SearchTier
} from "./dictionaries";
import ExternalArticle from "./ExternalArticle";
import {
  externalEntryOf, EXTERNAL_ROW_LIMIT, mergeHits, referenceTextOf,
  type ExternalEntry, type ExternalRow, type RawHit
} from "./externalEntries";
import { BackIcon, DotsIcon, FileIcon, GearIcon, MoreIcon, NoteIcon, PencilIcon, PlusIcon, SearchIcon, SelectIcon } from "./icons";
import {
  forgetQuickStart, quickStartOpen, setQuickStartOpen, useDefaultArticleView, useEmptyTopics, type ArticleView
} from "./editorPreferences";
import LexemeArticle, {
  type AskSlot, type AskTarget, type ClipSlot, type MarkSlot, type PictureSlot, HeadwordListen
} from "./LexemeArticle";
import LexemeList, { type ExternalSearch } from "./LexemeList";
import QuickStart from "./QuickStart";
import { isMandarin, languageOf, notesLanguageFor } from "./languages";
import { loadMeasureWords } from "./characters/tables";
import { accentStore, accentWord, lookedUpAccent } from "./accentStore";
import { strokeStore } from "./writing/strokeStore";
import {
  alreadyInstalledOnThisDevice, canPromptInstall, detectedInstallPlatform,
  INSTALL_AVAILABLE_EVENT, INSTALLED_EVENT, promptInstall,
  MOD_KEY, shouldOfferMobileInstall, UPDATE_EVENT, updateStage, type UpdateStage
} from "./pwa";
import { repository, type ReplicaSnapshot } from "./repository";
import {
  articleFor, articleFromDraft, inboxCount, lexemesIn, loopsIn, selectedWords, shortGlossOf, storiesIn,
  targetVocabulary, topicOptions, visibleRows, vocabularyFor, vocabularyOptions, type SortKey, type TopicSelection
} from "./selectors";
import Settings, { type Page as SettingsPage } from "./settings/Settings";
import { forgetServerSettings, onSaved, SETTINGS } from "./settings/cache";
import { receiveHostState } from "./host";
import { Launch } from "./Launch";
import { forgetFeatures, learnFeatures, useFeatures } from "./features";
import { forgetPlace, lastPlace, placeIn, rememberPlace } from "./lastPlace";
import { markSession, markStartup } from "./startup";
import SignIn from "./SignIn";
import { setSearchScope, useSearchScope, type SearchScope } from "./searchScope";
import type { StoredSession } from "./session";
import { syncEngine } from "./sync";
import {
  clipSearchOf, clipTakingOf, drawingPictures, enrichmentOf, fillsIn, isEnriching, isOpen, jobFor, jobStream
} from "./jobs";
import ProgressStrip from "./ProgressStrip";
import { ImageDialog } from "./ImageDialog";
import { clearPictures } from "./media";
import { forgetBedMusic, forgetMusic } from "./music";
import { fill, forgetPronunciations } from "./pronunciation";
import { SyncChip } from "./SyncStatus";
import {
  draftFor, parseArticle, yamlFor, yamlForDraft, YamlProblems,
  type ArticleDraft, type YamlProblem
} from "./yaml";
import "./styles.css";

// CodeMirror is the largest dependency in the bundle and is only needed once the YAML tab or the
// YAML editor is actually opened, so it is loaded on demand rather than with everything else.
const YamlEditor = lazy(() => import("./YamlPane").then((module) => ({ default: module.YamlEditor })));
const YamlView = lazy(() => import("./YamlPane").then((module) => ({ default: module.YamlView })));

type Mode = "read" | "yaml" | "edit";

/** The scopes the chip offers. Your own words are deliberately absent — they are never optional. */
const SCOPES: [keyof SearchScope, string, string][] = [
  ["device", "Dictionaries on this device", "Instant, and answers with the server unreachable"],
  ["server", "Dictionaries on your server", "Read over the network as you pause"],
  ["online", "Online sources", "Asked only when you press Enter"]
];

/** How long a toast of this length stays: about one reading of it, from two seconds to twelve. */
function readingTime(message: string): number {
  return Math.min(12000, Math.max(2200, 1000 + 75 * message.length));
}

function scopeLabel(scope: SearchScope): string {
  const extra = SCOPES.filter(([key]) => scope[key]).length;
  return extra ? `yours +${extra}` : "yours";
}

function InstallGate({ onContinue }: { onContinue(): void }) {
  const platform = detectedInstallPlatform();
  const [promptAvailable, setPromptAvailable] = useState(canPromptInstall());
  const [installedHere, setInstalledHere] = useState(false);
  const [justInstalled, setJustInstalled] = useState(false);

  useEffect(() => {
    let active = true;
    void alreadyInstalledOnThisDevice().then((installed) => { if (active) setInstalledHere(installed); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    /* Chrome can fire its install event before this subscription exists, and the event is offered
       once. Re-reading the captured one here closes that gap; without it the button silently never
       appears and the only way in is Chrome's own menu. */
    setPromptAvailable(canPromptInstall());
    const available = () => setPromptAvailable(true);
    const installed = () => setJustInstalled(true);
    window.addEventListener(INSTALL_AVAILABLE_EVENT, available);
    window.addEventListener(INSTALLED_EVENT, installed);
    return () => {
      window.removeEventListener(INSTALL_AVAILABLE_EVENT, available);
      window.removeEventListener(INSTALLED_EVENT, installed);
    };
  }, []);

  const install = async () => {
    const accepted = await promptInstall();
    setPromptAvailable(false);
    if (accepted) setJustInstalled(true);
  };

  /* Installing and then landing on the browser's sign-in form reads as though the installation
     went nowhere. The app that was just added is the place to sign in, so this stops here and
     leaves continuing in the browser as the deliberate choice it was on the previous screen. */
  if (justInstalled) {
    return <div className="install-page"><section className="install-card" aria-labelledby="install-title">
      <p className="install-kicker">Acervo</p>
      <h1 id="install-title">Acervo is installed</h1>
      <p className="install-copy">Open Acervo from your home screen to sign in there.</p>
      <button className="continue-browser" onClick={onContinue}>Continue in browser</button>
    </section></div>;
  }

  return <div className="install-page"><section className="install-card" aria-labelledby="install-title">
    <p className="install-kicker">Acervo</p>
    <h1 id="install-title">Install the app</h1>
    {platform === "ios" ? <ol className="install-steps">
      <li>Open this page in <strong>Safari</strong>.</li>
      <li>Tap <strong>Share</strong>.</li>
      <li>Choose <strong>Add to Home Screen</strong>, then tap <strong>Add</strong>.</li>
    </ol> : <>
      <p className="install-copy">{promptAvailable
        ? "Add Acervo to your home screen for a compact, full-screen experience."
        : installedHere
          ? "Acervo is already installed on this device. Open it from your home screen, or carry on here in the browser."
          : <>Chrome only offers the install button once. If it does not appear, open the <span className="sign"><DotsIcon /></span> menu: it offers Install app when Acervo is not installed yet, and Open app when it already is.</>}</p>
      {promptAvailable && <button className="tb-btn primary install-button" onClick={() => void install()}>Install Acervo</button>}
    </>}
    <button className="continue-browser" onClick={onContinue}>Continue in browser</button>
  </section></div>;
}

export default function App() {
  const [showInstall, setShowInstall] = useState(() => shouldOfferMobileInstall()
    && sessionStorage.getItem("acervo-install-dismissed") !== "true");
  const [session, setSession] = useState<StoredSession | null | undefined>(undefined);
  const [snapshot, setSnapshot] = useState<ReplicaSnapshot | null>(null);
  /** Whether the first sync after opening has finished, however it ended. */
  const [settled, setSettled] = useState(false);

  /* The vocabulary in view, by id. Its language — `language` below — is read from it wherever the
     language itself is meant: a dictionary, a `lang` attribute, a tapped word. */
  const [vocabularyId, setVocabularyId] = useState("");
  const [topic, setTopic] = useState<TopicSelection>("all");
  const [sort, setSort] = useState<SortKey>("recent");
  const [query, setQuery] = useState("");
  /* What the top bar's search holds while Loops or Stories is open: the words in their loops or
     stories, not yours. Its own text, so a search there neither filters the words a make dialog
     draws from nor reaches the dictionaries; opening either surface starts it empty. */
  const [madeQuery, setMadeQuery] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>("read");
  /* Which view an article is read in. The device's default comes from Settings; the switch above an
     article overrides it for this sitting and no longer. */
  const defaultView = useDefaultArticleView();
  const [viewChoice, setViewChoice] = useState<ArticleView | null>(null);
  const [problems, setProblems] = useState<YamlProblem[]>([]);
  const [saving, setSaving] = useState(false);

  /* The conversation, in memory and keyed by what is being discussed.
     `docs/features/article-chat.md` §3.3: the core's test for whether something belongs in it is
     whether losing it would hurt, and losing a transcript costs nothing — the *article* is where
     the value landed. So no collection, no sync state, nothing to tombstone, and it is gone on
     reload on purpose. A ref holds it across the dock unmounting; the state beside it is only what
     makes the dock re-render. */
  const threads = useRef(new Map<string, ChatTurn[]>());
  const [thread, setThread] = useState<ChatTurn[]>([]);
  const [askFocus, setAskFocus] = useState<AskTarget | null>(null);
  /** What the dictionary fold has open beneath the article, if anything. Read-only context. */
  const [reference, setReference] = useState<ExternalEntry | null>(null);
  const [seededTurn, setSeededTurn] = useState<string | null>(null);
  /** The photo a fold-in carried, for the word it was folded into, until a proposal carrying it is
   *  saved or discarded or the word is left. Attached on the device; the conversation never sees it. */
  const [foldPhoto, setFoldPhoto] = useState<{ lexemeId: string; photo: FoldedPhoto } | null>(null);
  /**
   * How far open the conversation is, mirrored from the dock.
   *
   * `App` does not own the detent — the dock does — but at `full` the article must not be drawn at
   * all, and only this component holds both. Reaching `full` used to leave a one-line strip of
   * article above the sheet, which was useless on a phone and no better on a desktop.
   */
  const [askDetent, setAskDetent] = useState<Detent>("dock");
  /** Where the article was, so a trip to `full` and back does not land you at the masthead. */
  const parked = useRef(0);
  /**
   * A proposal under review. Never stored, never replicated, and dropped rather than kept: it is a
   * suggestion, not a state (§6.3). `before` is what undo saves; `after` is what save saves;
   * `diff.shown` is what is rendered, and is `after` plus the removed records put back so they can
   * be drawn struck through.
   */
  const [proposal, setProposal] = useState<{
    before: ArticleDraft; after: ArticleDraft; diff: DraftDiff;
    minted: ReadonlySet<string>; summary: string;
  } | null>(null);
  /** The document a save replaced, so undo is one more ordinary write. */
  const undoable = useRef<{ id: string; text: string } | null>(null);
  const [addTab, setAddTab] = useState<AddTab | null>(null);
  const [addSeed, setAddSeed] = useState<CaptureSeed | null>(null);
  /* A composition has a lifetime, so it gets one door in and one door out. Closing used to be an
     ad-hoc edit of the two states above at five call sites, three of which cleared the tab and left
     the seed behind — so the next press of Add reopened the dictionary word you had walked away
     from and, because a seed processes itself on arrival, spent a capture on it. The counter is the
     composition's identity: keying the view on the headword instead meant two compositions of the
     same word shared a draft. */
  const [composition, setComposition] = useState(0);
  const openCapture = useCallback((seed: CaptureSeed | null) => {
    setProblems([]);
    setLoops(false);
    setStories(false);
    setMap(false);
    setAddSeed(seed);
    setAddTab("capture");
    setComposition((count) => count + 1);
  }, []);
  const closeCapture = useCallback(() => {
    setProblems([]);
    setAddTab(null);
    setAddSeed(null);
  }, []);
  const [langMenu, setLangMenu] = useState(false);
  const [articleMenu, setArticleMenu] = useState(false);
  const [scopeMenu, setScopeMenu] = useState(false);

  /* What the dictionaries answered, and what is still being asked. Kept beside the search rather
     than inside `LexemeList` because ⏎ is handled on the input, which lives up here. */
  const scope = useSearchScope();
  const [externalRows, setExternalRows] = useState<ExternalRow[]>([]);
  const [externalSearching, setExternalSearching] = useState(false);
  const [onlineState, setOnlineState] = useState<ExternalSearch["online"]>("off");
  /* Why a tier came back empty. Silence is the one answer a search must never give: "no dictionary
     holds this word", "you have none switched on" and "the network refused" look identical without
     it, and only one of them is something the reader can act on. */
  const [externalTrouble, setExternalTrouble] = useState<string | null>(null);
  /** How many matched in total, so a cut list can say it was cut. */
  const [externalTotal, setExternalTotal] = useState(0);
  const [external, setExternal] = useState<ExternalEntry | null>(null);
  const [externalBusy, setExternalBusy] = useState(false);
  /* Loops. Its own surface, reached from the bar at the foot of a phone or the chip in the top bar
     of a desktop — never a sheet over the list, because a player is a place you go to and the words
     it shows need the column. What is *playing* is the player module's, not this: a loop goes on
     playing while you read a word. */
  const [loops, setLoops] = useState(false);
  /* Which make dialog is open, and whether it starts on the selection or on a draw from the scope. */
  const [makingLoop, setMakingLoop] = useState<WordSource | null>(null);
  /** The loop whose New music is open, by id, so it follows the loop as the replica changes. */
  const [musicFor, setMusicFor] = useState<string | null>(null);
  const [stories, setStories] = useState(false);
  /* Loops or Stories is open: the top bar's search and Add are theirs. */
  const made = loops || stories;
  const [makingStory, setMakingStory] = useState<WordSource | null>(null);
  /* The map: whether it is open, the sense it is peeking at, and where it was left in each language.
     All three outlive a trip to an article opened from the map, which is what makes Back from that
     article put the map back exactly as it was. */
  const [map, setMap] = useState(false);
  const [mapSense, setMapSense] = useState<string | null>(null);
  const mapReturn = useRef(false);
  const mapCameras = useRef(new Map<string, MapCamera>());
  /* Where the map draws its row: a slot in the top bar, handed over by a callback ref. */
  const [mapBar, setMapBar] = useState<HTMLDivElement | null>(null);
  /* ⌘K: focus search as soon as the search box is in the top bar again. */
  const [searchSoon, setSearchSoon] = useState(false);
  useEffect(() => {
    if (!searchSoon || !search.current) return;
    search.current.focus();
    search.current.select();
    setSearchSoon(false);
  }, [searchSoon, map]);
  /* The sense an open article was opened for (see `openLexeme`). */
  const [focusSense, setFocusSense] = useState<string | null>(null);
  /* Show a sense on the map, from its article: the map opens in the word's language, flown to that
     sense and with it selected, as Find would leave it — and Back from that map is Back to the word. */
  const [mapFly, setMapFly] = useState<string | null>(null);
  const articleReturn = useRef<{ lexeme: string; sense: string } | null>(null);
  /* Where a word tapped while reading was opened from — a story's page, a loop — so Back from its
     article goes back there, as Back from a word opened on the map goes back to the map. The two
     places are what the story and loop surfaces open on when they are put back. */
  const readingReturn = useRef<ReadingPlace | null>(null);
  const [storyPlace, setStoryPlace] = useState<{ storyId: string; page: number } | null>(null);
  const [loopPlace, setLoopPlace] = useState<string | null>(null);
  /* One door in, so everything that opens it also closes whatever it replaces — the same shape
     `openCapture` has. */
  const openLoops = useCallback(() => {
    readingReturn.current = null;
    setLoopPlace(null);
    setMadeQuery("");
    setLoops(true);
    setStories(false);
    setMap(false);
    setOpenId(null);
    setExternal(null);
    setAddTab(null);
  }, []);
  const openStories = useCallback(() => {
    readingReturn.current = null;
    setStoryPlace(null);
    setMadeQuery("");
    setStories(true);
    setLoops(false);
    setMap(false);
    setOpenId(null);
    setExternal(null);
    setAddTab(null);
  }, []);
  /* What is playing, opened: the story being read, at the part being read. */
  const openPlayingStory = useCallback((storyId: string, page: number) => {
    openStories();
    setStoryPlace({ storyId, page });
  }, [openStories]);
  const openMap = useCallback(() => {
    setMap(true);
    setLoops(false);
    setStories(false);
    setOpenId(null);
    setExternal(null);
    setAddTab(null);
    mapReturn.current = false;
    readingReturn.current = null;
    // Every way in starts fresh; "show on the map" says where it came from after coming in.
    articleReturn.current = null;
  }, []);
  /* Leaving an article: back to the map when that is where it was opened from. */
  const closeArticle = useCallback(() => {
    setOpenId(null);
    setProposal(null);
    setFoldPhoto(null);
    setFocusSense(null);
    const reading = readingReturn.current;
    readingReturn.current = null;
    if (mapReturn.current) { mapReturn.current = false; setMap(true); }
    else if (reading?.kind === "story") {
      setStoryPlace({ storyId: reading.storyId, page: reading.page });
      setStories(true);
    } else if (reading?.kind === "loop") {
      setLoopPlace(reading.loopId);
      setLoops(true);
    }
  }, []);
  /* Whether Settings is open, and on which page when something asked for one: the native menu, the
     sync chip. Opened from the gear it names none, and the window chooses. */
  const [settings, setSettings] = useState<{ page?: SettingsPage } | null>(null);
  const [armed, setArmed] = useState<"delete" | null>(null);
  const [toast, setToast] = useState("");
  /** One optional action on the toast. Undo after a chat edit is the only thing that uses it. */
  const [toastAction, setToastAction] = useState<{ label: string; run(): void } | null>(null);
  const [update, setUpdate] = useState<UpdateStage | undefined>(() => updateStage());
  /* What the server can build entries with. `undefined` means unknown — still checking, or the
     server is unreachable — and unknown never disables anything: reads are offline-first, and a
     write that fails loudly is the behaviour everywhere else. Only a definite `available: false`
     turns Capture off, and then it says why. */
  const [captureHealth, setCaptureHealth] = useState<CaptureHealth | undefined>(undefined);
  /* What this server has of the parts a server may lack. The rest is not drawn (`features.ts`). */
  const has = useFeatures();

  const search = useRef<HTMLInputElement>(null);
  const main = useRef<HTMLElement>(null);
  /* Each tier answers on its own schedule, so the hits are kept apart and re-merged as they land.
     `token` drops the answer to a query nobody is asking any more. */
  const hits = useRef<Record<SearchTier, RawHit[]>>({ device: [], server: [], online: [] });
  const token = useRef(0);
  const toastTimer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const notify = useCallback((message: string, action?: { label: string; run(): void }) => {
    setToast(message);
    setToastAction(action ?? null);
    clearTimeout(toastTimer.current);
    // An action needs long enough to read the sentence and decide. Without one the toast stays as
    // long as it takes to read: a two-word confirmation can go at once, but a refusal is a whole
    // sentence saying what went wrong, and at one fixed length it was gone before it was read.
    toastTimer.current = setTimeout(
      () => { setToast(""); setToastAction(null); },
      action ? Math.max(7000, readingTime(message)) : readingTime(message)
    );
  }, []);

  useEffect(() => {
    const changed = (event: Event) => setUpdate((event as CustomEvent<UpdateStage | undefined>).detail);
    window.addEventListener(UPDATE_EVENT, changed);
    return () => window.removeEventListener(UPDATE_EVENT, changed);
  }, []);

  /* What the Mac menu bar calls. The native host owns a menu, not a second implementation: every
     one of these lands on the surface that already does the work, with its confirmations intact. */
  useEffect(() => {
    window.acervo = {
      command(name) {
        if (name === "settings" || name.startsWith("settings:")) {
          const page = name.slice("settings:".length) as SettingsPage;
          setSettings({ page: page || "general" });
          setArmed(null);
          return;
        }
        setSettings({ page: "data" });
        setArmed(name === "delete" ? "delete" : null);
      },
      hostState: receiveHostState
    };
    return () => { delete window.acervo; };
  }, []);

  const syncStatus = useSyncExternalStore(syncEngine.subscribe, syncEngine.getStatus);

  /* After every pull, bring the clips the replica names onto this device, so a word recorded on
     another device, or in advance, plays on a plane. `fill` does nothing while keeping is off. */
  useEffect(() => {
    if (syncStatus.lastPulledAt) void fill();
  }, [syncStatus.lastPulledAt]);

  /* And how every Mandarin and Japanese word's characters are written, so the Write sheet works offline too, and where every
     Japanese word's pitch falls. Only what this device lacks is asked for, and once
     (`writing/strokeStore.ts`, `accentStore.ts`). */
  const snapshotRef = useRef(snapshot);
  snapshotRef.current = snapshot;
  useEffect(() => {
    const lexemes = snapshotRef.current?.lexemes;
    if (!syncStatus.lastPulledAt || !lexemes) return;
    void strokeStore().keep(lexemes.filter((one) => !one.deleted));
    void accentStore().keep(lexemes.flatMap((one) => (one.deleted ? null : accentWord(one)) ?? []));
  }, [syncStatus.lastPulledAt]);

  useEffect(() => {
    void backendSession.restore().then((restored) => {
      markSession(Boolean(restored));
      setSession(restored);
    });
  }, []);

  /* The first frame with words in it, for the launch timing in Settings ▸ Sync. */
  const showing = snapshot !== null && vocabularyId !== "";
  useEffect(() => {
    if (showing) requestAnimationFrame(() => markStartup("shown"));
  }, [showing]);

  /* A rejected token drops the sign-in but keeps the replica: the vocabulary is still the owner's,
     and signing back in puts the article they were reading straight back on screen. */
  useEffect(() => {
    backendSession.onUnauthorized(() => {
      syncEngine.stop();
      jobStream.stop();
      void backendSession.reject().then(() => setSession(null));
    });
    return () => backendSession.onUnauthorized(null);
  }, []);

  /* The replica renders first and the engine refreshes it behind that, so a server that is down
     costs nothing but freshness. Every later repaint is driven by the sync status changing. */
  useEffect(() => {
    if (!session) return;
    let cancelled = false;
    setSettled(false);
    void (async () => {
      await repository.load(session.userId);
      if (cancelled) return;
      const loaded = repository.snapshot();
      // A Chinese noun is drawn with its measure word, so the table is here before the first frame: a
      // file in the build, read from the device. A slow one is not waited for.
      if (loaded.vocabularies.some((one) => !one.deleted && isMandarin(one.language))) {
        await Promise.race([loadMeasureWords(), new Promise((resolve) => setTimeout(resolve, 400))]);
        if (cancelled) return;
      }
      setSnapshot(loaded);
      // In the same render as the words themselves, so a cold start opens on the page you left
      // rather than flashing the first vocabulary's list on the way there.
      const place = placeIn(loaded, lastPlace());
      // The vocabulary is chosen here too, never by an effect a render later: a first frame with no
      // vocabulary drew every count as 0, and the tablet then sat on it while the real list rendered.
      setVocabularyId(place?.vocabularyId ?? vocabularyOptions(loaded)[0]?.id ?? "");
      if (place) {
        setTopic(place.topic);
        setOpenId(place.openId);
      }
      syncEngine.start();
      // The server does the work; this only listens, so a word saved elsewhere fills in here too.
      jobStream.start();
      await syncEngine.syncNow();
      if (!cancelled) setSettled(true);
      // Extending the token happens once the vocabulary is already on screen, and signs the owner
      // out only if the server answers and rejects it.
      await backendSession.refresh();
    })();
    return () => { cancelled = true; syncEngine.stop(); jobStream.stop(); };
  }, [session]);

  useEffect(() => {
    if (session && repository.snapshot().ready) setSnapshot(repository.snapshot());
  }, [session, syncStatus]);

  const vocabularyChoices = useMemo(() => (snapshot ? vocabularyOptions(snapshot) : []), [snapshot]);
  const vocabulary = useMemo(() => (snapshot ? vocabularyFor(snapshot, vocabularyId) : null), [snapshot, vocabularyId]);
  /* A new Acervo: the server has answered, and there is no vocabulary. A replica that has never been
     pulled is not new, only unread, and its owner may have thousands of words. */
  const isNew = Boolean(snapshot?.lastPulledAt) && vocabularyChoices.length === 0;
  /* The quick start outlives the first vocabulary, or its other steps would go with it. */
  const [startOpen, setStartOpen] = useState(quickStartOpen);
  useEffect(() => {
    if (!isNew) return;
    setStartOpen(true);
    setQuickStartOpen(true);
  }, [isNew]);
  const language = vocabulary?.language ?? "";

  /* Only once there are words: before that, the empty defaults would overwrite the place a cold
     start is about to reopen. */
  const loaded = snapshot !== null;
  useEffect(() => {
    if (loaded && vocabularyId) rememberPlace({ vocabularyId, topic, openId });
  }, [loaded, vocabularyId, topic, openId]);

  useEffect(() => {
    if (!vocabularyChoices.length) return;
    if (!vocabularyChoices.some((option) => option.id === vocabularyId)) setVocabularyId(vocabularyChoices[0].id);
  }, [vocabularyChoices, vocabularyId]);

  const listed = useMemo(
    () => (snapshot && vocabularyId ? visibleRows(snapshot, { vocabularyId, topic, query, sort }) : { rows: [], aside: [] }),
    [snapshot, vocabularyId, topic, query, sort]
  );
  /* The rail's "All" count. Memoized like `rows`: it walks every word, and the rail repaints on every
     job the server reports. */
  const allCount = useMemo(
    () => (snapshot && vocabularyId ? visibleRows(snapshot, { vocabularyId, topic: "all", query: "", sort: "recent" }).rows.length : 0),
    [snapshot, vocabularyId]
  );
  const topics = useMemo(
    () => (snapshot && vocabularyId ? topicOptions(snapshot, vocabularyId) : []),
    [snapshot, vocabularyId]
  );
  const showEmptyTopics = useEmptyTopics();
  const railTopics = useMemo(() => (showEmptyTopics ? topics : topics.filter((option) => !option.empty)), [topics, showEmptyTopics]);
  /* Standing on a topic the rail no longer lists would leave a list with no way back to itself: its last
     word was moved, here or on another device, or the vocabulary was changed. */
  const offRail = loaded && Boolean(vocabularyId) && topic !== "all" && topic !== "inbox"
    && !railTopics.some((option) => option.id === topic);
  useEffect(() => { if (offRail) setTopic("all"); }, [offRail]);
  /* The selection: this device's, per vocabulary, in the order chosen (`wordSelection.ts`). What each
     id is comes from the replica, so a word deleted since simply is not here. */
  const owner = snapshot?.ownerId ?? "";
  const selectedIds = useSelectedIds(owner, vocabularyId);
  const selection = useMemo(
    () => (snapshot && vocabularyId ? selectedWords(snapshot, vocabularyId, selectedIds) : []),
    [snapshot, vocabularyId, selectedIds]
  );
  const selectedSet = useMemo(() => new Set(selection.map((word) => word.id)), [selection]);
  /* Two feeders, one renderer. A stored article is `articleFor`; a live proposal is an unsaved
     document under review, which is exactly what `articleFromDraft` exists for and exactly what
     `AddView` already does with a generated entry. A proposal puts this view into AddView's regime
     for as long as it lasts and leaves it the moment it is saved or discarded — same component,
     same rule, no third feeder. */
  const article = useMemo(
    () => (proposal && snapshot
      // A proposal edits the open word, so it is in that word's vocabulary.
      ? articleFromDraft(snapshot, proposal.diff.shown,
        snapshot.lexemes.find((one) => one.id === openId)?.vocabularyId ?? vocabularyId)
      : snapshot && openId ? articleFor(snapshot, openId) : null),
    [snapshot, openId, proposal, vocabularyId]
  );

  const markSlot = useMemo<MarkSlot | null>(() => {
    if (!proposal) return null;
    const { records, notes } = proposal.diff;
    return {
      of: (id) => records.get(id)?.mark ?? null,
      field: (id, field) => records.get(id)?.fields.get(field) ?? null,
      note: (index) => notes.get(index) ?? null,
      movedFrom: (id) => records.get(id)?.wasAt ?? null
    };
  }, [proposal]);

  useEffect(() => {
    document.title = article ? `${article.lexeme.headword} — Acervo` : "Acervo";
  }, [article]);

  /* The server's work on each word, as this device last heard it. */
  const jobsStatus = useSyncExternalStore(jobStream.subscribe, jobStream.getStatus);
  const enrichJob = article ? enrichmentOf(jobsStatus, article.lexeme.id) : undefined;
  /* Cards re-flow as each result lands, so a word still filling in is read on the page, where the
     reserved slots keep the layout still. Nothing is held back and nothing refreshes by hand. */
  const enriching = isOpen(enrichJob);

  /* A proposal is reviewed on the page — its marks and the conversation that made it live there — so
     one being live overrides the choice rather than being hidden behind a card. */
  const view: ArticleView = proposal || enriching ? "page" : viewChoice ?? defaultView;
  const reading = mode === "read";
  const carding = Boolean(article) && reading && view === "cards" && !external;

  /** The conversation has taken the pane, so the article is not drawn. */
  const asking = askDetent === "full" && reading && Boolean(external || (article && view === "page"));

  /* `.main.composing` sets `overflow: hidden`, which clamps `scrollTop` to zero — so the offset is
     parked on the way into `full` and put back on the way out. Four lines, and the alternative was
     positioning the sheet against a topbar on one layout and a topbar plus a dynamic rail on the
     other. */
  useEffect(() => {
    const host = main.current;
    if (!host) return;
    if (asking) {
      parked.current = host.scrollTop;
      return () => { host.scrollTop = parked.current; };
    }
  }, [asking]);

  /* A proposal is written against one revision of one entry. If sync brings a newer one while the
     conversation is open, the proposal is dropped rather than rebased — the server would refuse the
     write anyway, and silently re-marking a document nobody proposed would be worse than saying so. */
  const openRevision = snapshot && openId
    ? snapshot.lexemes.find((one) => one.id === openId)?.revision ?? null
    : null;
  const reviewedAt = useRef<number | null>(null);
  useEffect(() => {
    if (!proposal) { reviewedAt.current = openRevision; return; }
    if (reviewedAt.current !== null && openRevision !== null && openRevision !== reviewedAt.current) {
      setProposal(null);
      notify("That entry changed elsewhere, so the proposal was dropped.");
    }
  }, [openRevision, proposal, notify]);

  /* ── pictures ─────────────────────────────────────────────────────────
     The article shows what the replica holds; the dialog is the only thing that changes a picture,
     and it writes through the image routes. A write is followed by a pull, so the record the server
     stored is what the article re-renders from rather than this component's optimism. */
  const [imageStyles, setImageStyles] = useState<ImageStyle[]>([]);
  const [editingImage, setEditingImage] = useState<{ senseId: string; prompt: ImagePrompt | null } | null>(null);

  /* The style list is needed only once a dialog opens, so it is fetched then rather than at start:
     it is server state behind auth, and an offline session should reach the article regardless. */
  useEffect(() => {
    if (!editingImage || imageStyles.length) return;
    void backendSession.imageSettings()
      .then((settings) => setImageStyles(settings.styles))
      .catch(() => notify("The style list could not be read from the server."));
  }, [editingImage, imageStyles.length, notify]);

  /* Senses whose picture is being replaced by a file or removed from this device. Local because it
     lasts exactly as long as the round trip; a redraw is a server job and shows through the job map. */
  const [replacing, setReplacing] = useState<ReadonlySet<string>>(new Set());

  /**
   * A write that replaces a picture, with the sense marked while it runs.
   *
   * Nothing is forgotten on the device and nothing needs to be: a picture's reference carries a
   * digest of its bytes, so the new picture is a new reference and the cache is simply asked for
   * something it has never held. The pull is what brings that reference down.
   */
  const replacePicture = useCallback(async (senseId: string, write: () => Promise<unknown>) => {
    setReplacing((held) => new Set(held).add(senseId));
    try {
      await write();
      await syncEngine.syncNow();
      setSnapshot(repository.snapshot());
    } catch (error) {
      notify(error instanceof Error ? error.message : "That did not work.");
    } finally {
      setReplacing((held) => {
        const next = new Set(held);
        next.delete(senseId);
        return next;
      });
    }
  }, [notify]);

  /** Try again: a new job, which the server runs whether or not this page stays open. */
  const retryEnrichment = useCallback((lexemeId: string) => {
    void backendSession.enqueueJob({ kind: "enrich", subject: { kind: "lexeme", id: lexemeId } })
      .then((job) => jobStream.apply(job))
      .catch((error) => notify(error instanceof Error ? error.message : "That could not be asked for again."));
  }, [notify]);

  const dismissEnrichment = useCallback((lexemeId: string) => {
    const job = enrichmentOf(jobStream.getStatus(), lexemeId);
    jobStream.forget("enrich", lexemeId);
    if (job) void backendSession.dismissJob(job.id).catch(() => undefined);
  }, []);

  /** A picture action is a job, so leaving the word does not lose it. */
  const askForPicture = useCallback((
    kind: "image.redraw" | "image.rebrief", subject: { kind: string; id: string },
    input?: Record<string, string>
  ) => {
    void backendSession.enqueueJob({ kind, subject, ...(input ? { input } : {}) })
      .then((job) => jobStream.apply(job))
      .catch((error) => notify(error instanceof Error ? error.message : "That could not be asked for."));
  }, [notify]);

  const holdsExample = useCallback((id: string) =>
    snapshot?.examples.some((example) => example.id === id && !example.deleted) ?? false, [snapshot]);

  /** Whether this device ever had an example, a removed one included. */
  const sawExample = useCallback((id: string) =>
    snapshot?.examples.some((example) => example.id === id) ?? false, [snapshot]);

  /** Taking a clip is a job too: the passage is translated first, and the owner has gone on reading. */
  const askForClip = useCallback((senseId: string, input: Record<string, string>) => {
    void backendSession.enqueueJob({ kind: "clip.take", subject: { kind: "sense", id: senseId }, input })
      .then((job) => jobStream.apply(job))
      .catch((error) => notify(error instanceof Error ? error.message : "That clip could not be added."));
  }, [notify]);

  /* A finished job's outcome is shown for as long as its word stays open, and not the next time. */
  const shownWord = useRef<string | null>(null);
  useEffect(() => {
    const left = shownWord.current;
    shownWord.current = openId;
    if (left && left !== openId) {
      jobStream.forget("enrich", left);
      repository.snapshot().senses.filter((sense) => sense.lexemeId === left)
        .forEach((sense) => jobStream.forget("clip.take", sense.id));
    }
  }, [openId]);

  /* A clip that has arrived is the article's from here on: its job is let go, so removing the clip
     later does not make it look as if it were still on its way. */
  useEffect(() => {
    jobsStatus.bySubject.forEach((job) => {
      if (job.kind !== "clip.take" || job.state !== "done" || !job.subject) return;
      if (!clipTakingOf(job, holdsExample).busy) jobStream.forget("clip.take", job.subject.id);
    });
  }, [jobsStatus, holdsExample]);

  const pictures = useMemo<PictureSlot | null>(() => {
    if (!article || mode !== "read") return null;
    const drawing = drawingPictures(enrichJob);
    const rebriefing = isOpen(jobFor(jobsStatus, "image.rebrief", article.lexeme.id));
    return {
      open: (senseId, prompt) => setEditingImage({ senseId, prompt }),
      retry: (prompt) => askForPicture("image.redraw", { kind: "imagePrompt", id: prompt.id }),
      busy: (senseId) => {
        if (replacing.has(senseId)) return true;
        const record = article.senses.find((entry) => entry.sense.id === senseId)?.images[0] ?? null;
        // By the id its picture will have, since the first one is drawn before there is a record.
        if (isOpen(jobFor(jobsStatus, "image.redraw", record?.id ?? imagePromptId(senseId)))) return true;
        if (rebriefing && !record?.imageRef) return true;
        // Only a sense the job is for, and only until its picture is settled one way or another.
        return drawing && fillsIn(enrichJob, senseId)
          && (!record || (!record.imageRef && !record.failureReason && record.attempts === 0));
      }
    };
  }, [article, mode, enrichJob, jobsStatus, replacing, askForPicture]);

  const clips = useMemo<ClipSlot | null>(() => {
    if (!article || mode !== "read") return null;
    const lexemeId = article.lexeme.id;
    const firstAsked = article.senses.find(({ sense }) => fillsIn(enrichJob, sense.id))?.sense.id;
    return {
      search: (senseId) => {
        const state = clipSearchOf(enrichJob, senseId, sawExample);
        return state === "failed" && senseId !== firstAsked ? null : state;
      },
      retry: () => retryEnrichment(lexemeId),
      remove: (exampleId) => {
        void repository.delete("examples", exampleId)
          .then(() => setSnapshot(repository.snapshot()))
          .catch((error) => notify(error instanceof Error ? error.message : "That clip could not be removed."));
      },
      take: (senseId, passage, replaces) => askForClip(senseId, {
        segmentId: passage.clipRef ?? "",
        ...(passage.matchedForm ? { matchedForm: passage.matchedForm } : {}),
        ...(replaces ? { replaces } : {})
      }),
      taking: (senseId) => clipTakingOf(jobFor(jobsStatus, "clip.take", senseId), holdsExample),
      retake: (senseId) => {
        const failed = jobFor(jobsStatus, "clip.take", senseId);
        if (failed) askForClip(senseId, failed.input as Record<string, string>);
      }
    };
  }, [article, mode, enrichJob, jobsStatus, notify, retryEnrichment, askForClip, holdsExample, sawExample]);

  /* ── searching the dictionaries ───────────────────────────────────────
     Three speeds, and the difference between them is what each one costs. A dictionary stored on
     this device answers in under a millisecond, so it answers as you type. One only the server
     holds is read over byte ranges — a prefix search is a run of range requests — so it waits for a
     pause. An online source is never asked without ⏎ being pressed: §9 asks for no prefetching, and
     a rate limit should not be spent on a word someone was passing through. */

  const recount = useCallback((mine: number) => {
    const merged = mergeHits(search.current?.value ?? "", [
      ...hits.current.device, ...hits.current.server, ...hits.current.online]);
    /* Only as many rows as can be described. Reading a row's meaning costs a lookup in the
       dictionary that holds it — several range requests when that dictionary is on the server — so
       the list is cut to what is worth paying for. `casa` across seven dictionaries merged to
       thirty-four rows, and the twenty-two past the old hydration limit rendered as a column of
       em-dashes, which reads as a search that found nothing rather than as one that found plenty. */
    const shown = merged.slice(0, EXTERNAL_ROW_LIMIT);
    setExternalRows(shown);
    setExternalTotal(merged.length);
    void hydrateGlosses(shown, language).then((withGlosses) => {
      if (token.current === mine) setExternalRows(withGlosses);
    });
  }, [language]);

  useEffect(() => {
    const wanted = query.trim();
    const mine = (token.current += 1);
    hits.current = { device: [], server: [], online: [] };
    setExternalRows([]);
    setExternalTotal(0);
    setExternalTrouble(null);
    setOnlineState(wanted && scope.online ? "ready" : "off");
    if (!wanted || !language || (!scope.device && !scope.server)) {
      // Which dictionaries are searched follows from the vocabulary's language.
      if (wanted && !language) setExternalTrouble("Add a vocabulary to search dictionaries in its language. Settings › Vocabularies.");
      setExternalSearching(false);
      return;
    }
    setExternalSearching(true);

    const run = (tier: SearchTier, delay: number) => setTimeout(() => {
      void searchDictionaries(wanted, { language, tiers: [tier] })
        .then((found) => {
          if (token.current !== mine) return;
          hits.current[tier] = found.hits;
          if (found.failed.length) {
            setExternalTrouble(`${found.failed.join(" and ")} could not be read just now.`);
          } else if (tier === "device" && !found.asked && !scope.server) {
            setExternalTrouble("No dictionaries are switched on for this language. Settings › Dictionaries.");
          }
          recount(mine);
        })
        .finally(() => { if (token.current === mine && tier === "server") setExternalSearching(false); });
    }, delay);

    const timers = [
      scope.device ? run("device", 120) : null,
      scope.server ? run("server", 450) : null
    ].filter((timer): timer is ReturnType<typeof setTimeout> => timer !== null);
    if (!scope.server) setExternalSearching(false);
    return () => timers.forEach(clearTimeout);
  }, [query, language, scope, recount]);

  const searchOnline = useCallback(() => {
    const wanted = query.trim();
    if (!wanted || !scope.online) return;
    const mine = token.current;
    setOnlineState("searching");
    setExternalTrouble(null);
    void searchDictionaries(wanted, { language, tiers: ["online"] })
      .then((found) => {
        if (token.current !== mine) return;
        hits.current.online = found.hits;
        if (!found.asked) {
          setExternalTrouble("No online source is switched on. Settings › Dictionaries.");
        } else if (found.failed.length) {
          setExternalTrouble(`${found.failed.join(" and ")} could not be reached. `
            + "An online lookup goes through your server, so it needs that to be up too.");
        }
        recount(mine);
      })
      .catch(() => { if (token.current === mine) setExternalTrouble("The online lookup failed."); })
      .finally(() => { if (token.current === mine) setOnlineState("done"); });
  }, [query, language, scope.online, recount]);

  /**
   * Open a word an external dictionary holds.
   *
   * Only the tiers that offered the row are asked again, so opening a result found on this device
   * never quietly reaches for the network. `lookup` answers an online row out of the cache the
   * search already filled.
   */
  const openExternal = useCallback((row: ExternalRow) => {
    setExternalBusy(true);
    setOpenId(null);
    const tiers = [...new Set(row.sources.map((source) => source.origin))];
    void lookupDictionaries(row.word, language, tiers)
      .then((results) => {
        setExternal(externalEntryOf(row.word, results));
        if (main.current) main.current.scrollTop = 0;
      })
      .catch(() => notify("That entry could not be read."))
      .finally(() => setExternalBusy(false));
  }, [language, notify]);

  const externalSearch = useMemo<ExternalSearch>(() => ({
    rows: externalRows,
    language,
    total: externalTotal,
    trouble: externalTrouble,
    searching: externalSearching || externalBusy,
    enabled: scope.device || scope.server || scope.online,
    offline: syncStatus.state === "offline",
    online: onlineState,
    onOpen: openExternal,
    onSearchOnline: searchOnline
  }), [externalRows, language, externalTotal, externalTrouble, externalSearching, externalBusy, scope,
       syncStatus.state, onlineState, openExternal, searchOnline]);

  /**
   * Take a word from a dictionary into your own vocabulary.
   *
   * Not a second way to write: this fills in a capture and lets the ordinary pipeline run, so what
   * arrives is a proposal to review. The word alone goes, never the entry: a dictionary's text makes
   * the article worse (`docs/features/capture.md`, "A dictionary's entry is not sent"). The language does go, being
   * the one searched in, because a bare word can belong to several.
   */
  const addFromDictionary = useCallback((headword: string, note: string | null = null) => {
    setExternal(null);
    openCapture({ headword, language, note });
  }, [language, openCapture]);

  /* `senseId` is the sense to open on — its card, or its section scrolled to — when the word is
     opened for one of its senses, as it is from the map. */
  const openLexeme = useCallback((id: string, senseId: string | null = null) => {
    setOpenId(id);
    setFocusSense(senseId);
    // A proposal belongs to the entry it was written against, and is a suggestion rather than a
    // state: leaving the article drops it.
    setProposal(null);
    setFoldPhoto(null);
    setExternal(null);
    setProblems([]);
    setMode("read");
    if (main.current) main.current.scrollTop = 0;
  }, []);

  const chooseTopic = useCallback((next: TopicSelection) => {
    setTopic(next);
    setLoops(false);
    setStories(false);
    setMap(false);
    setOpenId(null);
    setProposal(null);
    setExternal(null);
    setQuery("");
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key === "k") {
        event.preventDefault();
        // On Loops and Stories the box searches them, so reaching for it stays there. Anywhere else
        // it is asking for the list, which the map does not draw; the map is left for it.
        setMap(false);
        // On the map the bar holds the map's row, so the search box exists only once it has left.
        setSearchSoon(true);
      }
      // Innermost first: leave what you are composing before leaving the entry it belongs to. A
      // dialog that answered the key itself has marked it so.
      if (event.key === "Escape" && !event.defaultPrevented) {
        if (addTab) closeCapture();
        else if (mode === "edit") { setProblems([]); setMode("read"); }
        else if (external) setExternal(null);
        else if (openId) closeArticle();
        else if (loops) setLoops(false);
        else if (stories) setStories(false);
        // The map puts its own peek away before leaving, so it handles Escape itself.
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [addTab, closeArticle, closeCapture, external, loops, mode, openId, stories]);

  /**
   * The one path a YAML document takes, whether it came from the article editor or the add sheet.
   * Parsing reports every problem at once; the repository decides what is a create, an update or a
   * removal and sends the lot as one write. A refusal leaves both the replica and the draft alone,
   * so nothing typed is lost to a failed save.
   */
  async function applyYaml(text: string, minted?: ReadonlySet<string>, into?: string): Promise<string | null> {
    setSaving(true);
    setProblems([]);
    try {
      const id = await repository.saveArticle(parseArticle(text), minted, into ? { vocabularyId: into } : undefined);
      setSnapshot(repository.snapshot());
      return id;
    } catch (error) {
      if (error instanceof YamlProblems) setProblems(error.problems);
      else setProblems([{ line: null, message: error instanceof Error ? error.message : String(error) }]);
      return null;
    } finally {
      setSaving(false);
    }
  }

  async function saveArticleYaml(text: string) {
    const id = await applyYaml(text);
    if (!id) return;
    setMode("read");
    notify("Saved to the server");
  }

  async function createFromYaml(text: string, into: string) {
    const id = await applyYaml(text, undefined, into);
    if (!id) return;
    closeCapture();
    openLexeme(id);
    /* The save queued the word's enrichment on the server. It opens on the page, whatever the
       device's default, because that is where its clips and pictures land without moving it. */
    setViewChoice("page");
    notify("Added to your vocabulary");
  }

  /* ── the article conversation (`docs/features/article-chat.md`) ────────────────────────────
     Chat is a consumer of the core: no storage, no second writer,
     no second serialiser, no offline anything. Every turn is a server round trip; reading the
     article never is. */

  /** What is being discussed, which is also the transcript's key. */
  const subjectKey = external ? `ref:${external.word}` : openId ? `lex:${openId}` : null;

  useEffect(() => {
    setThread(subjectKey ? threads.current.get(subjectKey) ?? [] : []);
    setAskFocus(null);
    // A fold is opened per article, so what it had loaded does not belong to the next one.
    setReference(null);
  }, [subjectKey]);

  const rememberTurns = useCallback((next: ChatTurn[]) => {
    if (subjectKey) threads.current.set(subjectKey, next);
    setThread(next);
  }, [subjectKey]);

  const askSlot = useMemo<AskSlot | null>(() => {
    // Absent while a proposal is live: its added records carry `articleFromDraft`'s placeholder
    // ids, which are deliberately not record ids, so there would be nothing an anchor could name.
    if (!article || mode !== "read" || proposal) return null;
    return { focus: setAskFocus, focused: askFocus?.id ?? null };
  }, [article, mode, proposal, askFocus]);

  /**
   * One turn. The request is assembled *here*, on every turn, rather than held — so after a
   * proposal is saved the model sees the applied article rather than the one it was asked about.
   *
   * The document is serialised on this device because `yaml.ts` is the only place the projection is
   * understood; a server-side serialiser would be a second implementation of it (§06 REVISED).
   */
  const askAbout = useCallback((turns: ChatTurn[], options?: AskOptions) => {
    const deviceId = repository.state().deviceId;
    let subject: ChatSubject;
    let neighbours: ChatNeighbour[] = [];
    if (article) {
      subject = {
        kind: "article",
        lexemeId: article.lexeme.id,
        language: article.lexeme.language,
        vocabularyId: article.lexeme.vocabularyId,
        // What the proposal would save, when one is live — not `diff.shown`, which carries removed
        // records back for the reader's sake and would show the model records it just took away.
        document: proposal ? yamlForDraft(proposal.after) : yamlFor(article),
        focus: askFocus ? `${askFocus.kind}:${askFocus.id}` : null,
        ...lookedUpAccent(article.lexeme)
      };
      // Chosen from the replica before the request leaves, offline and for free — which is most of
      // why there is no tool loop. Topic-mates, capped at twenty, headword and gloss only.
      if (snapshot) {
        const mates = new Set(article.lexeme.topicIds);
        neighbours = lexemesIn(snapshot, article.lexeme.vocabularyId)
          .filter((lexeme) => lexeme.id !== article.lexeme.id
            && lexeme.topicIds.some((id) => mates.has(id)))
          .slice(0, 20)
          .map((lexeme) => ({ headword: lexeme.headword, shortGloss: shortGlossOf(snapshot, lexeme) }));
      }
    } else if (external) {
      // They do not hold this word, so there is no replica of it to send and nothing to propose.
      subject = {
        kind: "reference", headword: external.word, language: external.language,
        // The vocabulary it would go in, whose learner the answer is written for.
        vocabularyId: snapshot ? targetVocabulary(snapshot, vocabularyId, external.language ?? language).chosen?.id ?? null : null
      };
    } else {
      return Promise.reject(new Error("There is nothing to ask about."));
    }
    const open = external ?? reference;
    return backendSession.chat(deviceId, {
      subject,
      reference: open ? referenceTextOf(open) : null,
      referenceSources: open ? open.sections.map((section) => section.name) : [],
      neighbours,
      turns,
      repair: options?.repair ?? null
    }, options?.requestId);
  }, [article, askFocus, snapshot, external, reference, proposal, vocabularyId]);

  /** A proposal the device would not apply after the repairs, for the server's log. Writes nothing. */
  const reportProposal = useCallback((requestId: string, problem: string, found: unknown) => {
    backendSession.chatOutcome(repository.state().deviceId, requestId, { problem, proposal: found })
      // A report that does not arrive loses a log line and nothing else; the reader has the sentence.
      .catch(() => undefined);
  }, []);

  /** Pressing *Add to my words* on a reference conversation: the existing capture, one field filled. */
  const captureFromChat = useCallback((capture: ChatCapture) => {
    if (!external) return;
    addFromDictionary(capture.headword || external.word, capture.note || null);
  }, [external, addFromDictionary]);

  /**
   * Pressing *Review* on a proposal card: apply the operations to a draft and show the article with
   * the change marks. Nothing is written — that needs a second press.
   *
   * The operations are refused here rather than on the server, because refusing them needs the
   * document's *meaning* — whether an id exists, whether a field may be set on that kind of record —
   * and `yaml.ts` is the only place the projection is understood.
   */
  /* A second turn builds on what the first one proposed, not on what is being *shown*.
     `diff.shown` carries removed records back so they can be drawn struck through, so applying to it
     would quietly resurrect everything the proposal takes away. The comparison stays against the
     stored document, so the bar counts everything still outstanding and Undo has one thing to put
     back however many turns it took to get here. Throws what `applyOps` throws. */
  const nextProposal = useCallback((ops: EditOp[], summary: string, modelId: string) => {
    if (!article) return null;
    const origin = proposal ? proposal.before : draftFor(article);
    const base = proposal ? proposal.after : origin;
    const applied = applyOps(base, ops, {
      modelId,
      glossLang: article.glossLangs[0] ?? null,
      mintId: newId,
      photo: foldPhoto?.lexemeId === article.lexeme.id ? foldPhoto.photo : null
    });
    return {
      before: origin, after: applied.draft, diff: diffDrafts(origin, applied.draft),
      minted: new Set([...(proposal?.minted ?? []), ...applied.minted]),
      summary
    };
  }, [article, proposal, foldPhoto]);

  /** What *Review* would say to these operations, without showing anything: the dock's `check`. */
  const checkProposal = useCallback((found: ChatProposal, modelId: string) => {
    try {
      nextProposal(found.ops as EditOp[], found.summary, modelId);
      return null;
    } catch (error) {
      return refusalOf(error);
    }
  }, [nextProposal]);

  /** Where in the thread the live proposal's offers start, so Discard can say which it threw away. */
  const reviewFrom = useRef(0);

  const reviewProposal = useCallback((ops: EditOp[], summary: string, modelId: string): string | null => {
    if (!article || !snapshot) return null;
    try {
      const next = nextProposal(ops, summary, modelId);
      if (!next) return null;
      if (!proposal) reviewFrom.current = Math.max(0, thread.length - 1);
      setProposal(next);
      /* No scroll to the top: `ReviewBar` brings the *first change* into view instead, which is
         what article-chat §6.2 asks for and what makes an edit to the third sense of a long entry
         something you can see rather than something you have to go looking for. */
      return null;
    } catch (error) {
      const refused = refusalOf(error);
      notify(error instanceof EditRefused ? refused
        : "That proposal could not be applied, so nothing was changed.");
      return refused;
    }
  }, [article, snapshot, proposal, nextProposal, thread.length, notify]);

  /** Discarding a live proposal: its offers, applied to the review but never saved, say so. */
  const discardProposal = useCallback(() => {
    setProposal(null);
    setFoldPhoto(null);
    rememberTurns(thread.map((turn, index) => index >= reviewFrom.current && turn.offered?.outcome === "applied"
      ? { ...turn, offered: { ...turn.offered, outcome: "discarded" } }
      : turn));
  }, [thread, rememberTurns]);

  /* A sign has no sentence for the conversation to add, so its photo is proposed by itself as soon
     as the word is open; anything the conversation then proposes builds on top of it. */
  useEffect(() => {
    if (!foldPhoto || foldPhoto.photo.sentence !== null || proposal) return;
    if (article?.lexeme.id !== foldPhoto.lexemeId) return;
    reviewProposal([], "Keeps the photo of where you met it.", "");
  }, [foldPhoto, proposal, article, reviewProposal]);

  const saveProposal = useCallback(async () => {
    if (!proposal || !openId) return;
    const previous = yamlForDraft(proposal.before);
    // The same call a hand-edited document makes: same validation, same id diffing, same revision
    // check. A chat-driven edit is indistinguishable downstream from a typed one.
    const id = await applyYaml(yamlForDraft(proposal.after), proposal.minted);
    if (!id) {
      // A stale entry is refused, never merged. The proposal goes with it: it was written against a
      // document that has moved.
      setProposal(null);
      notify("That entry changed elsewhere, so the proposal was dropped.");
      return;
    }
    undoable.current = { id, text: previous };
    setFoldPhoto(null);
    // A sense the proposal added is enriched on the server, and filled in on the page.
    const known = new Set(proposal.before.senses.map((sense) => sense.id));
    if (proposal.after.senses.some((sense) => !known.has(sense.id))) setViewChoice("page");
    setProposal(null);
    notify("Saved to the server", { label: "Undo", run: () => void undoProposal() });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [proposal, openId, notify]);

  /**
   * Undo is the previous document, saved again.
   *
   * It needs no special support: `saveArticle` tombstones what a document stops mentioning rather
   * than erasing it, and `stamp` sets `deleted: false`, so naming a tombstoned id brings the record
   * back with its id intact. An ordinary online write like everything else.
   */
  const undoProposal = useCallback(async () => {
    const held = undoable.current;
    if (!held) return;
    undoable.current = null;
    const id = await applyYaml(held.text);
    notify(id ? "Put back" : "That could not be undone.");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [notify]);

  /**
   * Asking about a proposal the Add view has not saved yet.
   *
   * The document comes from the editor rather than from the graph — it is not stored, so there is
   * nothing to read it out of — and the neighbours are left empty: a word being added has no topics
   * chosen yet, and guessing at them would be conditioning on nothing.
   */
  const askAboutDraft = useCallback((document: string, turns: ChatTurn[], options?: AskOptions,
                                      language?: string | null, into?: string | null) => {
    const deviceId = repository.state().deviceId;
    return backendSession.chat(deviceId, {
      subject: { kind: "article", lexemeId: "", language: language ?? null, vocabularyId: into ?? null, document, focus: null },
      turns,
      repair: options?.repair ?? null
    }, options?.requestId);
  }, []);

  /**
   * A repeat capture, folded into the word you already have (§05, §8.3).
   *
   * The decision was taken on the duplicate panel, so the turn is *sent* rather than typed into the
   * composer — following `AddView`'s own precedent for a seeded composition. Nothing about this
   * reaches the prompt as a special mode: it is one ordinary question producing one ordinary
   * proposal, reviewed and saved like any other.
   *
   * A photo it carried is held here, not sent: the conversation carries text and a model may not
   * name a photo, so `applyOps` attaches it to the sentence the proposal adds — or, for a sign, as an
   * attestation of its own.
   */
  const foldIn = useCallback((lexemeId: string, foldable: CaptureFoldable, photo: KeptPhoto | null) => {
    const quoted = foldable.sentences.map((sentence) => `«${sentence.text}»`).join(" ");
    const note = foldable.note ? ` ${foldable.note}` : "";
    closeCapture();
    openLexeme(lexemeId);
    // After `openLexeme`, which forgets any photo carried into another word.
    if (photo) {
      setFoldPhoto({ lexemeId, photo: {
        sentence: foldable.sentences[0]?.text ?? null,
        photoRef: photo.photoRef, photoRegion: photo.photoRegion, sourceKind: photo.sourceKind
      } });
    }
    setSeededTurn(quoted
      ? `Fold this in: ${quoted}.${note}`
      : `I met this word again.${note || " Is there anything worth adding?"}`);
  }, [closeCapture, openLexeme]);

  /**
   * Capture submits text and gets back a proposal — never a stored record. Everything that saves
   * still goes through `createFromYaml`, so a generated entry and a typed one are the same write.
   */
  /* Both carry the vocabulary in view, which the word goes in when it is in its language — unless
     the request names one, chosen by the owner or by an earlier look-up. */
  const captureText = useCallback((request: CaptureRequest) => {
    const deviceId = repository.state().deviceId;
    return backendSession.captureText(deviceId, { ...request, vocabulary: request.vocabulary ?? vocabularyId });
  }, [vocabularyId]);

  /* Photo capture's round trips, which write nothing: a photo read into a page, the quick look-up a
     tap makes, and the warm-up the Photo tab sends so the first photo is not the one that waits. */
  const readPhoto = useCallback((photo: Blob) => backendSession.readPhoto(photo), []);
  const storePhoto = useCallback((photo: Blob) => backendSession.storePhoto(photo), []);
  const lookUp = useCallback((request: QuickLookUpRequest, signal: AbortSignal) =>
    backendSession.resolveCapture(repository.state().deviceId, { ...request, vocabulary: request.vocabulary ?? vocabularyId }, signal), [vocabularyId]);
  const warmPhoto = useCallback(() => { void backendSession.warmPhoto().catch(() => undefined); }, []);

  /* A word tapped while reading (`LookUpSheet.tsx`): the same quick look-up, an Add that queues the
     headless capture into the Inbox, and an Open that leaves the story or loop for the article and
     remembers where it was. */
  const openFromReading = useCallback((lexemeId: string, from: ReadingPlace | null) => {
    if (from) {
      readingReturn.current = from;
      setStories(false);
      setLoops(false);
    }
    openLexeme(lexemeId);
  }, [openLexeme]);
  const lookUpServices = useMemo<LookUpServices>(() => ({
    graph: snapshot,
    lookUp,
    queue: (request) => backendSession.queueCapture(repository.state().deviceId, request),
    open: openFromReading,
    notify: (message) => notify(message)
  }), [snapshot, lookUp, openFromReading, notify]);
  const articleLook = useLookUp(lookUpServices);
  const { close: closeArticleLook } = articleLook;
  useEffect(() => closeArticleLook(), [openId, mode, view, closeArticleLook]);

  /* Asked once for the session, here rather than in the two views that show it: AddView is keyed
     and remounts for every seeded composition, so an effect of its own would re-ask on each one.
     Nothing awaits this and every failure is silence — startup must not depend on the server.
     Asked again after every save in Settings ▸ Providers, which is what changes the answer: kept
     from before, a provider just added still read "cannot build entries" and Capture stayed off. */
  const [providersSaved, setProvidersSaved] = useState(0);
  useEffect(() => onSaved(SETTINGS.models, () => setProvidersSaved((count) => count + 1)), []);
  useEffect(() => {
    if (!session) return;
    let live = true;
    void backendSession.health()
      .then((health) => {
        if (!live) return;
        setCaptureHealth(health?.capture);
        if (health?.features) learnFeatures(health.features);
      })
      .catch(() => { /* unknown, which is not the same as unavailable */ });
    return () => { live = false; };
  }, [session, providersSaved]);

  /**
   * Put a word in the selection, or take it out. Its own language's selection, which is the one on
   * screen everywhere but an article reached from another language.
   *
   * Said in a toast only where the bar is not there to say it — over an article on a phone, which
   * keeps its whole screen for the word. Everywhere else the mark and the bar changing is the answer.
   */
  function toggleSelection(id: string, fromArticle = false) {
    const lexeme = snapshot?.lexemes.find((one) => one.id === id);
    if (!owner || !lexeme) return;
    const on = toggleSelected(owner, lexeme.vocabularyId, id);
    const narrow = typeof window.matchMedia === "function" && window.matchMedia("(max-width: 720px)").matches;
    if (fromArticle && narrow) {
      const count = selectedWords(snapshot!, lexeme.vocabularyId, [...selectedIds, id]).length;
      notify(on ? `Added to your selection · ${count} word${count === 1 ? "" : "s"}` : "Removed from your selection");
    }
  }

  /* Forgetting is one tap, so it can be undone: a selection can be twenty words gathered over an hour. */
  function clearSelection() {
    if (!owner || !vocabularyId) return;
    const before = clearSelected(owner, vocabularyId);
    const from = vocabularyId;
    notify("Selection cleared", { label: "Undo", run: () => restoreSelected(owner, from, before) });
  }

  async function removeLexeme(id: string) {
    try {
      await repository.delete("lexemes", id);
    } catch (error) {
      // Nothing was changed locally. Saying so is the point: the entry is still there.
      notify(error instanceof Error ? error.message : "That entry could not be deleted.");
      return;
    }
    setSnapshot(repository.snapshot());
    setOpenId(null);
    notify("Deleted everywhere — the entry is kept as a tombstone");
  }

  /**
   * Delete a loop: its row, its words and its track.
   *
   * A route rather than `repository.delete`, because the track is the server's to remove and nothing
   * else would ever remove it. So it is a write followed by a pull, the shape `replacePicture` has,
   * and the device forgets its own copy of the bytes afterwards — the reference is gone, so nothing
   * would ever ask for them again.
   */
  async function removeLoop(loopId: string) {
    const loop = snapshot?.loops.find((row) => row.id === loopId) ?? null;
    try {
      await backendSession.deleteLoop(loopId, snapshot?.deviceId ?? "");
    } catch (error) {
      // Online-only, and nothing changed locally: the loop is still there and still plays.
      notify(error instanceof Error ? error.message : "That loop could not be deleted.");
      return;
    }
    if (loopPlayer.nowPlaying()?.loop.id === loopId) loopPlayer.stop();
    if (loop?.audioRef) await loopPlayer.forget(loop.audioRef);
    await syncEngine.syncNow();
    setSnapshot(repository.snapshot());
    notify("Deleted everywhere — the track is gone too");
  }

  /**
   * New music for a loop: the server renders it again and replaces the track when it lands.
   *
   * The job is shown at once rather than when the next event arrives, so the player says "Making new
   * music" the moment it was asked for; the old track goes on playing until then.
   */
  async function changeLoopMusic(loopId: string, music: LoopMusic) {
    try {
      const answer = await backendSession.changeLoopMusic(loopId, music);
      jobStream.apply(answer.job);
      notify("Making new music — it takes a few minutes");
    } catch (error) {
      notify(error instanceof Error ? error.message : "New music could not be asked for.");
    }
  }

  /**
   * Stop keeping these beds. A route rather than `repository.delete`, for `removeLoop`'s reason: a
   * kept bed's music is the server's file to remove. A write followed by a pull, then the device
   * forgets its copy.
   */
  async function letBedsGo(beds: Bed[]) {
    for (const bed of beds) await backendSession.deleteBed(bed.id, snapshot?.deviceId ?? "");
    for (const bed of beds) if (bed.audioRef) await forgetBedMusic(bed.audioRef);
    await syncEngine.syncNow();
  }

  /**
   * Remove a saved piece from the make dialog, where it may be the only way left to reach it: its loop
   * can be gone. Undo keeps it again as a new record with the same style, seed and engine, which is
   * everything that replays it; its own music is made again, as for any bed just kept.
   */
  async function removeBed(bed: Bed) {
    try {
      await letBedsGo([bed]);
    } catch (error) {
      notify(error instanceof Error ? error.message : "That could not be removed.");
      return;
    }
    setSnapshot(repository.snapshot());
    notify("Removed from saved music", { label: "Undo", run: () => void (async () => {
      try {
        await repository.saveBed({
          styleId: bed.styleId, seed: bed.seed, engineVersion: bed.engineVersion,
          bedFingerprint: bed.bedFingerprint, sourceLoopId: bed.sourceLoopId,
          audioRef: null, audioMime: null, durationSeconds: null
        });
        setSnapshot(repository.snapshot());
        notify("Kept again");
      } catch (error) {
        notify(error instanceof Error ? error.message : "That could not be kept again.");
      }
    })() });
  }

  /**
   * Keep a loop's music as a favourite, or stop keeping it. An ordinary write of a `beds` record —
   * online-only and loud when it fails — and unkeeping tombstones every record naming this music, so
   * one kept twice (or from two devices) does not linger as a second star.
   */
  async function toggleKeptBed(loop: Loop) {
    if (!snapshot || !loop.styleId) return;
    const matching = snapshot.beds.filter((bed) => !bed.deleted && bed.styleId === loop.styleId && bed.seed === loop.seed);
    try {
      if (matching.length) {
        await letBedsGo(matching);
      } else {
        // Its own music arrives later: the server queues the render as it stores the record.
        await repository.saveBed({
          styleId: loop.styleId, seed: loop.seed, engineVersion: loop.engineVersion,
          bedFingerprint: loop.bedFingerprint, sourceLoopId: loop.id,
          audioRef: null, audioMime: null, durationSeconds: null
        });
      }
      setSnapshot(repository.snapshot());
      notify(matching.length ? "No longer a favourite" : "Kept — offered next time you make a loop");
    } catch (error) {
      notify(error instanceof Error ? error.message : "That could not be saved.");
    }
  }

  /**
   * Delete a story everywhere, pictures and all.
   *
   * A route rather than an ordinary tombstone for `removeLoop`'s reason: the pictures are
   * megabytes and nothing else would ever remove them, so the rows and the files are written by
   * the same party. Online-only and loud when it fails, like every other write.
   */
  async function removeStory(storyId: string) {
    try {
      await backendSession.deleteStory(storyId, snapshot?.deviceId ?? "");
    } catch (error) {
      // Nothing changed locally: the story is still there and still readable.
      notify(error instanceof Error ? error.message : "That story could not be deleted.");
      return;
    }
    await syncEngine.syncNow();
    setSnapshot(repository.snapshot());
    notify("Deleted everywhere — the pictures are gone too");
  }

  /**
   * Out of the Inbox and into its topics — one word from its article, or the whole tab at once.
   *
   * The word stays open afterwards rather than closing the way a delete does: you have just read it,
   * which is what filing it means, and the only thing that changed is where it is filed.
   */
  async function fileWords(ids: string[]) {
    let moved = 0;
    try {
      moved = await repository.fileWords(ids);
    } catch (error) {
      // Nothing was changed locally, so the Inbox is exactly as it was.
      notify(error instanceof Error ? error.message : "Those words could not be filed.");
      return;
    }
    const next = repository.snapshot();
    setSnapshot(next);
    if (!moved) return;
    // The rail drops the Inbox tab once it is empty, so standing on it would leave you looking at a
    // list with no way back to itself. Only the tab moves; an open word stays open.
    if (topic === "inbox" && vocabularyId && !inboxCount(next, vocabularyId)) setTopic("all");
    notify(moved === 1 ? "Filed — it is in its topics now" : `Filed ${moved} words`);
  }

  /**
   * Set words aside — out of Anki, out of a random loop or story, and no more pictures or clips —
   * or bring them back. Undone from the toast, since it is one tap from a row.
   */
  async function setAside(ids: string[], aside: boolean) {
    let moved = 0;
    try {
      moved = await repository.setAside(ids, aside);
    } catch (error) {
      notify(error instanceof Error ? error.message : aside ? "That word could not be set aside." : "That word could not be brought back.");
      return;
    }
    const next = repository.snapshot();
    setSnapshot(next);
    if (!moved) return;
    if (topic === "inbox" && vocabularyId && !inboxCount(next, vocabularyId)) setTopic("all");
    if (aside) notify(moved === 1 ? "Set aside — it waits at the foot of its topics" : `Set ${moved} words aside`,
      { label: "Undo", run: () => void setAside(ids, false) });
    else notify(moved === 1 ? "Brought back" : `Brought back ${moved} words`);
  }

  /**
   * Star or archive a loop or a story, or take either back. Archiving is undone from the toast, as
   * setting a word aside is, since it is one tap from a row and moves the row out of sight.
   */
  async function markMade(kind: "loops" | "stories", id: string, marks: { starred?: boolean; archived?: boolean }) {
    const noun = kind === "loops" ? "loop" : "story";
    try {
      await repository.markMade(kind, id, marks);
    } catch (error) {
      notify(error instanceof Error ? error.message : `That ${noun} could not be changed.`);
      return;
    }
    setSnapshot(repository.snapshot());
    if (marks.archived === true) {
      notify("Archived — it waits at the foot of the list", { label: "Undo", run: () => void markMade(kind, id, { archived: false }) });
    } else if (marks.archived === false) notify("Unarchived");
  }

  async function signOut() {
    syncEngine.stop();
    jobStream.stop();
    // The next session may be a different account on a different server, so nothing an external
    // source answered under this one survives into it.
    forgetCachedLookups();
    await clearPictures();
    await forgetPronunciations();
    await forgetMusic();
    await backendSession.logout();
    await repository.clear();
    forgetFeatures();
    forgetPlace();
    forgetQuickStart();
    setStartOpen(false);
    setSnapshot(null);
    setSettings(null);
    forgetServerSettings();
    setSession(null);
  }

  const dismissInstall = useCallback(() => {
    sessionStorage.setItem("acervo-install-dismissed", "true");
    setShowInstall(false);
  }, []);

  if (showInstall) return <InstallGate onContinue={dismissInstall} />;
  if (session === undefined) return <Launch />;
  if (session === null) return <SignIn onSignedIn={setSession} />;
  /* The interface waits for the replica **and a chosen vocabulary** rather than being drawn empty:
     counts of zero and no vocabulary are a statement about the owner's words, not a loading state.
     A replica with nothing in it waits for the first sync too — a first sign-in, or a stored copy
     being downloaded again — and opens as it is once that has ended, whether it worked or not. */
  if (!snapshot || (!vocabularyId && (vocabularyChoices.length > 0 || !settled))) return <Launch />;

  const active = vocabularyChoices.find((option) => option.id === vocabularyId) ?? languageOf(language || "en");
  /** Both surfaces you compose in. The main region stops scrolling and hands that to the view. */
  /* `asking` joins this for the same reason the other two are here: a surface that owns the height
     and scrolls itself must not sit inside a region that also scrolls. */
  const composing = Boolean(addTab) || Boolean(article && mode === "edit") || asking || loops || stories || map;
  const inbox = snapshot && vocabularyId ? inboxCount(snapshot, vocabularyId) : 0;
  const surfaced = map || loops || stories;
  /* A server that makes no loops still plays the ones a vocabulary came with. With neither there is
     nothing to open, unless the list is what is on screen: a tab never goes from under the owner. */
  const madeLoops = vocabularyId ? loopsIn(snapshot, vocabularyId) : [];
  const showLoops = has.loops || loops || madeLoops.length > 0;
  /* The selection bar: over the list, the map and an article, never over Add, the loops or the
     stories, whose own Make buttons offer the selection. Over an article `styles.css` keeps it to a
     wide window, and `asking-open` puts it away while a conversation has the column's foot. */
  const showSelection = selection.length > 0 && !addTab && !loops && !stories;
  const conversing = askDetent !== "dock" && reading && Boolean(external || (article && view === "page"));
  const currentTopic = topics.find((option) => option.id === topic);
  const topicLabel = topic === "all" ? "All words" : topic === "inbox" ? "Inbox" : currentTopic?.name ?? "Topic";
  const topicIcon = topic === "all" ? "📖" : topic === "inbox" ? "📥" : currentTopic?.icon ?? "📌";

  /* In place of the list while there is no vocabulary, and then above All words until it is closed. */
  const starting = !query.trim() && (isNew || (startOpen && topic === "all"));

  /* Whether the article's look-up sheet goes into the ask dock, which is drawn under exactly these
     conditions; otherwise the article places it itself. */
  const docked = Boolean(snapshot && article && view === "page" && mode === "read"
    && captureHealth?.available !== false);

  return <LookUpContext.Provider value={lookUpServices}>
    <div className="viewport" onClick={() => { setLangMenu(false); setScopeMenu(false); setArticleMenu(false); }}>
      {/* Reading a word on a phone or a tablet does not need the topic rail beside it. */}
      {/* Reading a word on a phone or a tablet does not need the topic rail beside it. The loops
          surface is *not* given `article-open`: it keeps the rail wherever there is room for it,
          and drops it only on a phone, where an article drops it too. */}
      {/* On the map the top bar carries the map's own row instead of search, Add and sync (`map-open`). */}
      <div className={`app${(article || external) && !addTab ? " article-open" : ""}${loops || stories || map ? " loops-open" : ""}${map ? " map-open" : ""}${addTab ? " adding" : ""}${showSelection ? " selecting" : ""}${conversing ? " asking" : ""}`}>
        <div className="brand"><span className="mark">A.</span></div>

        <header className="topbar">
          {/* The map draws its row here, through a portal, so the bar is the top bar itself — the same
              box, rule and surface — rather than a card floating over the map. */}
          {map ? <div className="map-bar" ref={setMapBar} /> : <>
          <div className={`search ${(made ? madeQuery : query).trim() ? "searching" : ""}`}>
            <SearchIcon />
            <input
              ref={search} type="search" dir="auto" autoComplete="off" spellCheck={false}
              placeholder={loops ? "Search your loops…" : stories ? "Search your stories…" : "Search your words…"}
              value={made ? madeQuery : query}
              // On Loops and Stories the box searches the words in them, and the surface answers.
              // Anywhere else typing is asking for the word list. Whatever is playing keeps playing
              // — that is what the bar and the chip are for.
              onChange={(event) => {
                if (made) { setMadeQuery(event.target.value); return; }
                setQuery(event.target.value); setOpenId(null); setExternal(null); setMap(false);
              }}
              // ⏎ is the only thing that ever reaches an online dictionary. Everything else here
              // answers off this device or off your own server.
              onKeyDown={(event) => { if (event.key === "Enter" && !made) { setMap(false); searchOnline(); } }}
            />
            <span className="kbd">{MOD_KEY}K</span>
            <button
              className="scope" aria-haspopup="menu" aria-label="What search covers"
              onClick={(event) => { event.stopPropagation(); setScopeMenu((open) => !open); }}
            >{scopeLabel(scope)}</button>
            <div className={`menu scope-menu ${scopeMenu ? "open" : ""}`} onClick={(event) => event.stopPropagation()}>
              {/* Your own words are not on this list. They are always searched and always first —
                  that ordering is the product, not a preference. */}
              <div className="label menu-label">Your words, then…</div>
              {SCOPES.map(([key, label, help]) => <label key={key} className={scope[key] ? "on" : ""}>
                <input
                  type="checkbox" checked={scope[key]}
                  onChange={(event) => setSearchScope(key, event.target.checked)}
                />
                <span><span>{label}</span><span className="hint">{help}</span></span>
              </label>)}
            </div>
          </div>

          {/* The toolbar stays up while you compose, so this button means two things and only one
              of them is "start something new": pressing it mid-composition returns you to the
              capture box with what you typed still in it, which is how you correct the word after
              reading the article it produced and process it again. */}
          {/* On Loops and Stories, Add makes what the surface holds, as the box beside it searches it. */}
          <button
            className="tb-btn primary" aria-label={loops && has.loops ? "Make a loop" : stories ? "Make a story" : undefined}
            onClick={() => {
              if (loops && has.loops) setMakingLoop("scope");
              else if (stories) setMakingStory("scope");
              else if (addTab) setAddTab("capture");
              else openCapture(null);
            }}
          >
            <PlusIcon /><span className="wide-only">{loops && has.loops ? "Make a loop" : stories ? "Make a story" : "Add"}</span>
          </button>

          {/* What is playing, here only on a tablet-sized window whose rail an article has hidden: a
              phone has the bar at the foot and a wider window the rail's card. `styles.css` picks. */}
          {snapshot && vocabularyId && <MadeBar
            graph={snapshot} vocabularyId={vocabularyId} skin="chip"
            onLoops={openLoops} onStories={openStories} onOpenStory={openPlayingStory}
          />}

          {/* Opens Settings ▸ Sync, which is where someone goes to find out why a device stopped. */}
          <SyncChip status={syncStatus} onOpen={() => setSettings({ page: "sync" })} />

          <button
            className={`icon-btn gear ${update === "ready" ? "has-update" : ""}`}
            onClick={() => setSettings({})}
            aria-label={update === "ready" ? "Open settings; an update is ready" : "Open settings"}
          ><GearIcon /></button>

          {/* The vocabulary in view. Any number may share a language, so the menu lists vocabularies by
              name, and the button keeps the flag and the language's code. */}
          {vocabularyChoices.length > 0 && <button
            className="tb-btn lang-btn" aria-haspopup="menu" aria-label={`Vocabulary: ${active.name}`}
            onClick={(event) => { event.stopPropagation(); setLangMenu((open) => !open); }}
          >
            <span className="flag">{active.flag}</span>
            <span className="code">{active.code.toUpperCase()}</span>
          </button>}
          <div className={`menu ${langMenu ? "open" : ""}`}>
            <div className="label menu-label">Vocabulary</div>
            {vocabularyChoices.map((option) => <button
              key={option.id} className={option.id === vocabularyId ? "on" : ""}
              onClick={() => { setVocabularyId(option.id); chooseTopic("all"); setLangMenu(false); }}
            >
              <span>{option.flag}</span><span>{option.name}</span><span className="cnt">{option.count}</span>
            </button>)}
          </div>
          </>}
        </header>

        <nav className="rail" aria-label="Topics">
          {/* A topic is highlighted only while the list is what is showing: with the map, a loop or a
              story in its place, that surface's own tab is the one lit, and lit alone. */}
          <button className={`tab ${topic === "all" && !surfaced ? "on" : ""}`} title="All words" onClick={() => chooseTopic("all")}>
            <span className="ic">📖</span><span className="nm">All</span>
            <span className="cnt">{allCount}</span>
          </button>
          {inbox > 0 && <button className={`tab ${topic === "inbox" && !surfaced ? "on" : ""}`} title="Inbox" onClick={() => chooseTopic("inbox")}>
            <span className="ic">📥</span><span className="nm">Inbox</span><span className="cnt">{inbox}</span>
          </button>}
          {/* A view of every word rather than a topic, so it sits with All and not among the topics. */}
          {has.map && <button className={`tab ${map ? "on" : ""}`} title="Map" aria-label="Map" onClick={openMap}>
            <span className="ic">🗺️</span><span className="nm">Map</span>
          </button>}
          {railTopics.length > 0 && <div className="rail-sep" />}
          {railTopics.map((option) => <button
            key={option.id} className={`tab ${topic === option.id && !surfaced ? "on" : ""}`} title={option.name}
            onClick={() => chooseTopic(option.id)}
          >
            <span className="ic">{option.icon}</span><span className="nm">{option.name}</span>
            {option.count !== null && <span className="cnt">{option.count}</span>}
          </button>)}

          {/* **Made for you**: the things Acervo builds out of your words, rather than the words
              themselves. A second group at the foot of the rail, because the rail is already the
              navigation surface and is present at every width a list is — and because a third
              learning method later is one more row here rather than another button in the top bar,
              which was already carrying as much as it can. */}
          <div className="rail-sep" />
          {showLoops && <button
            className={`tab ${loops ? "on" : ""}`} title="Loops" aria-label="Loops"
            onClick={openLoops}
          >
            <span className="ic"><NoteIcon /></span><span className="nm">Loops</span>
            <span className="cnt">{madeLoops.filter((one) => !one.archived).length}</span>
          </button>}
          <button
            className={`tab ${stories ? "on" : ""}`} title="Stories" aria-label="Stories"
            onClick={openStories}
          >
            <span className="ic">📖</span><span className="nm">Stories</span>
            <span className="cnt">{snapshot && vocabularyId ? storiesIn(snapshot, vocabularyId).filter((one) => !one.archived).length : 0}</span>
          </button>
          {/* What is playing, at the foot of the rail: where the ways in are, and on screen at every
              width a list is. A phone draws the bar at the foot instead. */}
          {snapshot && vocabularyId && <MadeBar
            graph={snapshot} vocabularyId={vocabularyId} skin="rail"
            onLoops={openLoops} onStories={openStories} onOpenStory={openPlayingStory}
          />}
        </nav>

        {/* Composing replaces the list rather than covering it: the entry you are writing is the
            work, the list behind it is not, and a bounded column is the only shape that keeps a
            title and a save button on screen at every window size. */}
        <main className={`main ${composing ? "composing" : ""}${carding && !composing ? " cards-on" : ""}`} ref={main}>
          {map && snapshot && vocabulary ? <MapView
          graph={snapshot} owner={snapshot.ownerId} vocabularyId={vocabulary.id} language={vocabulary.language}
          vocabularies={vocabularyChoices} bar={mapBar}
          camera={mapCameras.current.get(vocabulary.id) ?? null}
          onCamera={(camera) => mapCameras.current.set(vocabulary.id, camera)}
          selected={mapSense} onSelect={setMapSense}
          onVocabulary={(id) => { setMapSense(null); setVocabularyId(id); }}
          fly={mapFly} onFlown={() => setMapFly(null)}
          onOpen={(lexemeId, senseId) => { mapReturn.current = true; setMap(false); openLexeme(lexemeId, senseId); }}
          chosen={selectedSet} onToggleChosen={(lexemeId) => toggleSelection(lexemeId)}
          onClose={() => {
            setMap(false);
            setMapSense(null);
            const back = articleReturn.current;
            articleReturn.current = null;
            if (back) openLexeme(back.lexeme, back.sense);
          }}
        /> : stories && snapshot && vocabulary ? <StoryView
          graph={snapshot} vocabulary={vocabulary} languageName={active.name} query={madeQuery} opening={storyPlace}
          onClose={() => { setStories(false); setMadeQuery(""); }}
          onMark={(id, marks) => void markMade("stories", id, marks)}
          onDelete={removeStory}
        /> : loops && snapshot && vocabulary ? <LoopView
          graph={snapshot} vocabulary={vocabulary} languageName={active.name} query={madeQuery} opening={loopPlace}
          onClose={() => { setLoops(false); setMadeQuery(""); }}
          onMark={(id, marks) => void markMade("loops", id, marks)}
          onDelete={removeLoop}
          onChooseMusic={setMusicFor}
          onToggleKeep={(loop) => void toggleKeptBed(loop)}
        /> : addTab ? <AddView
            // A new composition is a fresh view, not a prop change: remounting is what makes "add
            // this word, then that one" start clean rather than editing the previous draft. The key
            // is the composition's own count rather than its headword, because keying on the word
            // meant two goes at the same word shared a draft — and because switching tabs must not
            // change it, so the text you typed survives reading the article it produced.
            key={composition}
            tab={addTab} onTab={setAddTab} graph={snapshot} problems={problems} busy={saving}
            seed={addSeed} captureHealth={captureHealth}
            onClose={closeCapture}
            vocabularyId={vocabularyId}
            onCreate={(draft, into) => void createFromYaml(draft, into)}
            onCapture={captureText}
            onOpenLexeme={(id) => { closeCapture(); openLexeme(id); }}
            onFoldIn={foldIn}
            onChat={captureHealth?.available === false ? undefined : askAboutDraft}
            onChatRefused={reportProposal}
            onReadPhoto={has.photo ? readPhoto : undefined}
            onStorePhoto={storePhoto}
            onLookUp={lookUp}
            onWarmPhoto={warmPhoto}
            offline={syncStatus.state === "offline"}
            onNotify={notify}
          /> : article && mode === "edit" ? <Suspense fallback={<p className="empty">Loading the editor…</p>}>
            <YamlEditor
              // Remounts for a different entry, and only then: the draft must survive a sync.
              key={article.lexeme.id}
              name={article.lexeme.headword} yaml={yamlFor(article)}
              problems={problems} notice={null} busy={saving}
              onCancel={() => { setProblems([]); setMode("read"); }}
              onSave={(draft) => void saveArticleYaml(draft)}
            />
          </Suspense> : <div className={`pane ${asking ? "ask-only" : ""}`}>
            {external && <div className="art-bar">
              <button className="icon-btn" aria-label="Back to the list" onClick={() => setExternal(null)}><BackIcon /></button>
              <span className="label">Other dictionaries</span>
              <span className="spacer" />
            </div>}
            {/* Live for as long as a proposal is. Nothing is written until Save changes, and
                Discard leaves the stored entry untouched because nothing ever reached it. */}
            {proposal && <ReviewBar
              count={proposal.diff.count}
              order={proposal.diff.order}
              saving={saving}
              scroller={main}
              onDiscard={discardProposal}
              onSave={() => void saveProposal()}
            />}
            {article && <div className={`art-bar${carding ? " carding" : ""}`}>
              <button className="icon-btn" aria-label="Back to the list" onClick={closeArticle}><BackIcon /></button>
              <span className="label art-where">{topicLabel}</span>
              {/* On a phone in Cards the word is the toolbar's title, which is what gives the card below
                  its room; wider screens set it under the toolbar instead, and hide this. */}
              {carding && <div className="art-title">
                <span className="art-title-word" lang={article.lexeme.language} data-length={article.lexeme.headword.length > 24 ? "long" : article.lexeme.headword.length > 14 ? "mid" : "short"}>
                  {article.lexeme.headword}
                </span>
                <HeadwordListen lexeme={article.lexeme} onNotify={notify} />
              </div>}
              <span className="spacer" />
              <div className="seg art-views">
                <button className={reading && view === "page" ? "on" : ""} onClick={() => { setViewChoice("page"); setMode("read"); }}>Page</button>
                <button
                  className={reading && view === "cards" ? "on" : ""}
                  // Cards has nowhere to draw a proposal's marks, so it waits until one is saved or
                  // discarded — and re-flows as results land, so it waits for a word to fill in too.
                  disabled={Boolean(proposal) || enriching}
                  title={proposal ? "Save or discard the proposed changes first"
                    : enriching ? "Cards open when pictures and clips are ready" : undefined}
                  onClick={() => { setViewChoice("cards"); setMode("read"); }}
                >Cards</button>
                <button className={mode !== "read" ? "on" : ""} onClick={() => setMode("yaml")}>YAML</button>
              </div>
              {/* Editing is a thing you do to the document, so its button appears where the document is.
                  Hand-editing drops a live proposal: two sets of unsaved changes over one entry is not a
                  state worth having. */}
              {mode === "yaml" && <button className="icon-btn" aria-label="Edit as YAML" title="Edit as YAML" onClick={() => { setProposal(null); setMode("edit"); }}><PencilIcon /></button>}
              {/* Reading the word is what takes it out of the Inbox, so the button is here, where you
                  have just read it — and in the bar rather than on the page, because Cards has no
                  masthead and the Inbox is exactly where an unread word is opened. */}
              {article.lexeme.status === "inbox" && <button
                className="icon-btn art-file" aria-label="File it" title="File it — out of the Inbox"
                onClick={() => void fileWords([article.lexeme.id])}
              ><FileIcon /></button>}
              {/* Reading is when words are gathered, so the selection is a button here too. A proposal
                  is not a word yet, so it has none. */}
              {!proposal && (() => {
                const on = selectedSet.has(article.lexeme.id);
                return <button
                  className={`icon-btn art-pick${on ? " on" : ""}`} aria-pressed={on}
                  aria-label={on ? "Remove from selection" : "Add to selection"}
                  title={on ? "In your selection — remove it" : "Add to selection"}
                  onClick={() => toggleSelection(article.lexeme.id, true)}
                ><SelectIcon on={on} /></button>;
              })()}
              {/* Setting aside and Delete live here at every width, rather than as two more buttons in a
                  bar that has enough; a phone, with room for one control beside the word, folds the
                  views, File it and the selection in too. */}
              <div className="art-more" onClick={(event) => event.stopPropagation()}>
                <button className="icon-btn" aria-label="Article menu" aria-haspopup="menu" aria-expanded={articleMenu}
                  onClick={() => setArticleMenu((open) => !open)}><MoreIcon /></button>
                {articleMenu && <div className="menu open" role="menu">
                  {([["page", "Page"], ["cards", "Cards"], ["yaml", "YAML"]] as const).map(([id, name]) => {
                    const on = id === "yaml" ? mode !== "read" : reading && view === id;
                    return <button key={id} role="menuitemradio" aria-checked={on} className={`phone-only${on ? " on" : ""}`}
                      disabled={id === "cards" && (Boolean(proposal) || enriching)}
                      onClick={() => {
                        setArticleMenu(false);
                        if (id === "yaml") setMode("yaml");
                        else { setViewChoice(id); setMode("read"); }
                      }}>{name}</button>;
                  })}
                  <div className="menu-sep phone-only" />
                  {article.lexeme.status === "inbox" && <button role="menuitem" className="phone-only"
                    onClick={() => { setArticleMenu(false); void fileWords([article.lexeme.id]); }}
                  >File it</button>}
                  {!proposal && <button role="menuitem" className="phone-only"
                    onClick={() => { setArticleMenu(false); toggleSelection(article.lexeme.id, true); }}
                  >{selectedSet.has(article.lexeme.id) ? "Remove from selection" : "Add to selection"}</button>}
                  {/* A proposal is an edit of the stored word, and setting it aside would make that edit
                      stale, so it waits until the proposal is saved or discarded. */}
                  {!proposal && (article.lexeme.status === "aside"
                    ? <button role="menuitem" onClick={() => { setArticleMenu(false); void setAside([article.lexeme.id], false); }}>Bring it back</button>
                    : <button role="menuitem" onClick={() => { setArticleMenu(false); void setAside([article.lexeme.id], true); }}>Set it aside</button>)}
                  <div className="menu-sep" />
                  <button role="menuitem" className="danger" onClick={() => { setArticleMenu(false); void removeLexeme(article.lexeme.id); }}>Delete this word</button>
                </div>}
              </div>
            </div>}

            {/* An external entry replaces the list the way one of your own does, and reads in the
                same column: a word being looked up is the work, wherever it came from. */}
            {external ? <ExternalArticle entry={external} busy={saving}
                onAdd={() => addFromDictionary(external.word)} />
              : !article ? <>
                {starting && <QuickStart
                  hasVocabulary={!isNew} captureHealth={captureHealth} onSettings={(page) => setSettings({ page })}
                  onClose={isNew ? undefined : () => { setStartOpen(false); setQuickStartOpen(false); }}
                />}
                {!(starting && isNew) && <LexemeList
                  rows={listed.rows} aside={listed.aside} languageName={active.name} topic={topic}
                  topicLabel={topicLabel} topicIcon={topicIcon} query={query} sort={sort}
                  onSort={setSort} onOpen={openLexeme} onFileAll={(ids) => void fileWords(ids)}
                  external={externalSearch}
                  working={(id) => isEnriching(jobsStatus, id)}
                  selected={(id) => selectedSet.has(id)}
                  onToggleSelected={(id) => toggleSelection(id)}
                  onSetAside={(id, aside) => void setAside([id], aside)}
                  onDelete={(id) => void removeLexeme(id)}
                />}
              </>
              : mode === "read" ? <LexemeArticle
                  article={article} view={view} onNotify={notify} pictures={pictures} clips={clips}
                  marks={markSlot} ask={askSlot} onReference={setReference}
                  focusSense={focusSense}
                  progress={proposal ? null : <ProgressStrip
                    job={enrichJob}
                    onRetry={() => retryEnrichment(article.lexeme.id)}
                    onDismiss={() => dismissEnrichment(article.lexeme.id)}
                  />}
                  onWordTap={(tapped) => articleLook.open({
                    tapped, language: article.lexeme.language, vocabularyId: article.lexeme.vocabularyId,
                    sourceTitle: `Entry · ${article.lexeme.headword}`,
                    self: proposal ? null : article.lexeme.id
                  })}
                  onTapAway={closeArticleLook}
                  lookSheet={docked ? null
                    : <LookUpSheet state={articleLook} placement={view === "cards" ? "over" : "stuck"} />}
                  onMap={!has.map || proposal || article.lexeme.status === "aside" ? null : (senseId) => {
                    if (article.lexeme.vocabularyId !== vocabularyId) setVocabularyId(article.lexeme.vocabularyId);
                    setMapSense(senseId);
                    setMapFly(senseId);
                    openMap();
                    articleReturn.current = { lexeme: article.lexeme.id, sense: senseId };
                  }}
                />
              // Editing is a composer above, so only reading and the read-only projection get here.
              : <Suspense fallback={<p className="empty">Loading the editor…</p>}>
                  {/* The proposed document when one is live, and deliberately *unmarked*: someone
                      who opens this wants to read or edit the text, and gutter decorations here
                      would answer a question the Article tab already answered. */}
                  <YamlView
                    name={article.lexeme.headword}
                    yaml={proposal ? yamlForDraft(proposal.after) : yamlFor(article)}
                  />
                </Suspense>}

            {/* The dock, pinned to the bottom of this pane at every width. Present on a stored
                article and on an external entry; never inside AddView, which replaces the pane
                rather than sharing it. Hidden entirely when the server has no model — the capture
                surface already knows how to say that. */}
            {/* Not in Cards: a conversation edits the whole entry, and needs the whole entry in view. */}
            {snapshot && (external || (article && view === "page")) && mode === "read" && captureHealth?.available !== false
              && <AskDock
                above={docked ? <LookUpSheet state={articleLook} placement="docked" /> : null}
                key={subjectKey ?? "none"}
                headword={article ? article.lexeme.headword : external!.word}
                language={(article ? article.lexeme.language : external!.language) || language}
                notesLang={article ? article.notesLang : notesLanguageFor(vocabulary, language)}
                emoji={article ? article.lexeme.emoji : null}
                turns={thread}
                onTurns={rememberTurns}
                ask={askAbout}
                check={article ? checkProposal : undefined}
                report={reportProposal}
                offline={syncStatus.state === "offline"}
                focus={askFocus ? { label: askFocus.label } : null}
                onClearFocus={() => setAskFocus(null)}
                onPropose={article
                  ? (found, modelId) => reviewProposal(found.ops as EditOp[], found.summary, modelId)
                  : undefined}
                onCapture={external ? captureFromChat : undefined}
                seeded={seededTurn}
                onSeedUsed={() => setSeededTurn(null)}
                onDetent={setAskDetent}
              />}
          </div>}
        </main>

        {/* The foot of the window: a row of `.app`, holding the selection bar and the Made bar. */}
        {snapshot && vocabularyId && <div className="foot">
          {showSelection && <SelectionBar
            words={selection} language={language} name={active.name}
            onOpen={(id) => {
              if (map) { mapReturn.current = true; setMap(false); }
              openLexeme(id);
            }}
            onRemove={(id) => toggleSelection(id)}
            onClear={clearSelection}
            onLoop={has.loops ? () => setMakingLoop("selection") : undefined}
            onStory={() => setMakingStory("selection")}
          />}
          {/* The Made bar is drawn over the list, and over the Loops and Stories lists while
              something plays; never over an article, whose column already carries the view segments,
              the delete control, the progress strip and the ask dock (`docs/features/loops.md`
              §2.13). Narrow windows only — a wider one has the rail's card, and `styles.css` is what
              picks; it steps aside while what is playing is open in its own player. With a selection
              it gives the selection bar its place and draws only what is playing. */}
          {!article && !external && !addTab && !map && <MadeBar
            graph={snapshot} vocabularyId={vocabularyId} skin="bar" playerOnly={showSelection || made}
            onLoops={openLoops} onStories={openStories} onMap={has.map ? openMap : undefined} onOpenStory={openPlayingStory}
          />}
        </div>}
      </div>
    </div>

    {makingStory && snapshot && vocabularyId && <StoryDialog
      graph={snapshot}
      query={{ vocabularyId, topic, query: made ? "" : query, sort }}
      selection={selection} from={makingStory}
      deviceId={snapshot.deviceId ?? ""}
      onClose={() => setMakingStory(null)}
      onMade={() => { void syncEngine.syncNow().then(() => setSnapshot(repository.snapshot())); }}
      onNotify={notify}
    />}

    {makingLoop && snapshot && vocabularyId && <LoopDialog
      graph={snapshot} query={{ vocabularyId, topic, query: made ? "" : query, sort }} deviceId={snapshot.deviceId}
      selection={selection} from={makingLoop}
      onClose={() => setMakingLoop(null)}
      onMade={() => notify("Making your loop — it takes a few minutes")}
      onNotify={notify}
      onRemoveBed={(bed) => void removeBed(bed)}
    />}

    {musicFor && snapshot && (() => {
      const loop = snapshot.loops.find((one) => one.id === musicFor && !one.deleted);
      return loop && <LoopMusicDialog
        graph={snapshot} loop={loop}
        onChoose={(music) => void changeLoopMusic(loop.id, music)}
        onClose={() => setMusicFor(null)}
        onNotify={notify}
        onRemoveBed={(bed) => void removeBed(bed)}
      />;
    })()}

    {settings && <Settings
      // Directing the dialog at a section is a fresh open, not a prop change: the section and the
      // armed confirmation are where it starts, and it navigates itself from there.
      key={`${settings.page ?? ""}:${armed ?? ""}`}
      update={update} email={session.email} status={syncStatus} snapshot={snapshot} vocabularyId={vocabularyId}
      captureHealth={captureHealth}
      page={settings.page} arm={armed}
      onSignOut={() => void signOut()}
      onClose={() => { setSettings(null); setArmed(null); }}
      onNotify={notify}
      onChanged={() => setSnapshot(repository.snapshot())}
    />}
    {editingImage && article && <ImageDialog
      // The live row rather than the one the dialog opened on, so a new brief shows when it lands.
      prompt={article.senses.find((entry) => entry.sense.id === editingImage.senseId)?.images[0]
        ?? editingImage.prompt}
      briefing={isOpen(jobFor(jobsStatus, "image.rebrief", article.lexeme.id))}
      // Asked from this sense's dialog, so it is briefed even when it holds a picture of your own.
      onRebrief={() => askForPicture("image.rebrief", { kind: "lexeme", id: article.lexeme.id },
        { senseId: editingImage.senseId })}
      headword={article.lexeme.headword}
      language={article.lexeme.language}
      styles={imageStyles}
      onClose={() => setEditingImage(null)}
      onAttach={(file) => { void replacePicture(editingImage.senseId, () =>
        backendSession.attachImage(editingImage.senseId, snapshot?.deviceId ?? "", file)); }}
      onRemove={() => {
        // The live row, not the one the dialog opened on: a brief may have been written since.
        const held = article.senses.find((entry) => entry.sense.id === editingImage.senseId)?.images[0]
          ?? editingImage.prompt;
        if (held) void replacePicture(editingImage.senseId, () =>
          backendSession.removeImage(held.id, snapshot?.deviceId ?? ""));
      }}
      onDraw={(overrides) => {
        // The dialog closes and the picture says it is redrawing while the server draws it. A sense
        // with no record yet is named, and gets one with its picture.
        const { senseId, prompt } = editingImage;
        askForPicture("image.redraw", { kind: "imagePrompt", id: prompt?.id ?? imagePromptId(senseId) },
          { ...overrides, senseId });
      }}
    />}
    <div className={`toast ${toast ? "show" : ""}`}>
      {toast}
      {toastAction && <button className="toast-action" onClick={() => {
        const run = toastAction.run;
        setToast(""); setToastAction(null);
        run();
      }}>{toastAction.label}</button>}
    </div>
  </LookUpContext.Provider>;
}
