import { useCallback, useEffect, useMemo, useState } from "react";
import { AcervoApiError, backendSession, type RemoteDictionary } from "../api";
import {
  ANY_LANGUAGE,
  catalogue,
  groupedByLanguage,
  install,
  installed,
  isEnabled,
  knownDictionaries,
  primaryLanguage,
  publishedDictionary,
  serverCopyChanged,
  serverIsHere,
  setEnabled,
  uninstall,
  updateOnServer,
  type CatalogueEntry,
  type InstallProgress
} from "../dictionaries";
import { storageReport, type InstalledDictionary, type StorageReport } from "../dictionaryStore";
import { useFeatures } from "../features";
import { languageOf } from "../languages";
import type { ReplicaSnapshot } from "../repository";
import { vocabularies } from "../selectors";
import { SETTINGS, useServerSetting } from "./cache";
import {
  direction, formatBytes, InstallButton, installLine, InstallRow, useServerInstalls, type ServerInstalls
} from "./dictionaryInstall";
import { Group, More, Notice, Row, Toggle, Value } from "./kit";

/**
 * The Dictionaries pane: what exists, which of it is switched on here, and what this device holds.
 *
 * Acervo ships the *list*, so every row is a set of facts until someone asks for the data. **Install** has
 * the server fetch a published dictionary (`dictionaryInstall.tsx`); **Store** copies one the server has onto
 * this device. Turning a source on is a preference about this device — the phone and the laptop
 * legitimately want different ones.
 *
 * Licence and attribution are shown on every row because the obligation attaches to displaying the
 * content, and this is where someone decides to display it.
 */

/**
 * What to say about room on this device.
 *
 * Measured on the device probe: WebKit updates `estimate().usage` lazily and reports zero straight
 * after a 40 MiB write that plainly happened. Repeating a usage figure lower than what this pane
 * knows it is holding would be worse than saying nothing, so in that case it reports the headroom
 * instead — which is the number someone deciding whether to download is actually asking about.
 */
function storageLine(storage: StorageReport | null, storedBytes: number): string {
  if (!storage?.quotaBytes) return "This browser does not say how much room it gives Acervo";
  if (!storage.usedBytes || storage.usedBytes < storedBytes) {
    return `About ${formatBytes(storage.quotaBytes)} available`;
  }
  return `${formatBytes(storage.usedBytes)} of about ${formatBytes(storage.quotaBytes)} used`;
}

function languageName(code: string): string {
  return code === ANY_LANGUAGE ? "Any language" : languageOf(code).name;
}

function languageFlag(code: string): string {
  return code === ANY_LANGUAGE ? "🌐" : languageOf(code).flag;
}

function progressLabel(progress: InstallProgress): string {
  const stage = progress.stage === "index" ? "index"
    : progress.stage === "payloads" ? "entries"
    : progress.stage === "saving" ? "storing" : "details";
  if (progress.stage === "saving") return "Storing on this device…";
  if (!progress.totalBytes) return `Downloading the ${stage}… ${formatBytes(progress.receivedBytes)}`;
  const percent = Math.round((progress.receivedBytes / progress.totalBytes) * 100);
  return `Downloading the ${stage}… ${percent}%`;
}

function DictionaryRow({ entry, local, remote, busy, here, reachable, installs, onToggle, onStore, onRemove, onRemoveFromServer }: {
  entry: CatalogueEntry;
  local: InstalledDictionary | undefined;
  remote: RemoteDictionary | undefined;
  busy: InstallProgress | null;
  /** The server is on this computer, so what it has needs no storing. */
  here: boolean;
  reachable: boolean;
  installs: ServerInstalls;
  onToggle(on: boolean): void;
  onStore(): void;
  onRemove(): void;
  onRemoveFromServer(): void;
}) {
  const [enabled, setLocalEnabled] = useState(() => isEnabled(entry.id));

  // A link-out has nothing to switch on and nothing to store: it is an address.
  if (entry.kind === "link") {
    return <Row label={entry.name} hint={`${direction(entry)} · opens on the web · ${entry.licence}`}>
      <a className="tb-btn" href={entry.url} target="_blank" rel="noreferrer noopener">Open</a>
    </Row>;
  }

  if (entry.kind === "offline" && !local && !remote) {
    return <InstallRow entry={entry} installs={installs} reachable={reachable} />;
  }

  /* Licence and attribution are shown on every row because the obligation attaches to displaying
     the content, and this is where someone decides to display it. */
  const newer = Boolean(!here && local && remote?.builtAt && remote.builtAt !== local.metadata.builtAt);
  const renewable = updateOnServer(remote);
  const installing = installLine(entry, installs);
  const entries = (count: number) => `${count.toLocaleString()} entries`;
  const state = busy ? progressLabel(busy)
    : installing ?? (renewable ? `A newer one is out · ${formatBytes(renewable.bytes)}`
    : newer ? `Stored · ${formatBytes(local?.bytes)} · your server has a newer one`
    : local ? `Stored · ${entries(local.metadata.entryCount)} · ${formatBytes(local.bytes)}`
    : entry.kind === "online" ? "Looked up as you need it"
    : here ? `${entries(remote!.entryCount)} · ${formatBytes(remote!.blobBytes + remote!.indexBytes)}`
    : `On your server · ${entries(remote!.entryCount)}`);

  const renewing = Boolean(renewable) || installs.running(entry.id) !== null;
  return <Toggle
    label={entry.name} hint={`${direction(entry)} · ${entry.licence} · ${state}`}
    checked={enabled} onChange={(on) => { setLocalEnabled(on); onToggle(on); }}
  >
    {renewing && <InstallButton entry={entry} installs={installs} label="Update" />}
    {entry.kind === "offline" && !local && !here && !renewing
      && <button type="button" className="tb-btn" disabled={!!busy} onClick={onStore}>Store</button>}
    {newer && !renewing && <button type="button" className="tb-btn" disabled={!!busy} onClick={onStore}>Update</button>}
    {entry.kind === "offline" && local
      && <button type="button" className="tb-btn danger" disabled={!!busy} onClick={onRemove}>Remove</button>}
    {here && !local && remote?.fromRelease && installs.running(entry.id) === null
      && <button type="button" className="tb-btn danger" onClick={onRemoveFromServer}>Remove</button>}
  </Toggle>;
}

export default function DictionaryPanel({ snapshot, onNotify }: {
  snapshot: ReplicaSnapshot | null;
  onNotify(message: string): void;
}) {
  const [local, setLocal] = useState<InstalledDictionary[]>([]);
  // What the server has is the one thing here that needs it. Failing is ordinary: the rows still
  // render, and the ones already stored here still work.
  const { value: remote, error: remoteError, set: setRemote } = useServerSetting(SETTINGS.dictionaries);
  const [storage, setStorage] = useState<StorageReport | null>(null);
  const [busy, setBusy] = useState<Record<string, InstallProgress>>({});
  const installs = useServerInstalls(onNotify);
  const here = serverIsHere();

  const refresh = useCallback(async () => {
    setLocal(await installed());
    setStorage(await storageReport());
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  // The catalogue plus anything already stored here, because a server can compile a dictionary the
  // shipped list does not name and it would be strange for the pane to deny it exists. Of the catalogue,
  // only what can be had: one nobody holds and nobody publishes is a row with nothing to press.
  // With nowhere for a server to keep one, only those looked up on the web can be offered.
  const has = useFeatures().dictionaries;
  const groups = useMemo(() => {
    const held = new Set([...local, ...(remote ?? [])].map((one) => one.id));
    return groupedByLanguage([
      ...knownDictionaries(local).filter((entry) => entry.kind !== "offline"
        || (has && (held.has(entry.id) || publishedDictionary(entry.id)))),
      ...catalogue.filter((entry) => entry.kind === "link")]);
  }, [local, remote, has]);

  /* The languages the person keeps come first, in their vocabularies' order, and the rest behind More
     languages, open when they keep none. */
  const { yours, others } = useMemo(() => {
    const kept = [...new Set((snapshot ? vocabularies(snapshot) : []).map((one) => primaryLanguage(one.language)))];
    const order = [...kept, ANY_LANGUAGE];
    return {
      yours: order.flatMap((code) => groups.filter(([language]) => language === code)),
      others: groups.filter(([language]) => !order.includes(language)),
    };
  }, [groups, snapshot]);
  const [opened, setOpened] = useState<boolean | null>(null);
  const showOthers = opened ?? yours.every(([language]) => language === ANY_LANGUAGE);

  async function storeLocally(entry: CatalogueEntry) {
    try {
      await install(entry.id, (progress) => setBusy((current) => ({ ...current, [entry.id]: progress })));
      onNotify(`${entry.name} is stored on this device.`);
    } catch (error) {
      onNotify(error instanceof Error ? error.message : "That dictionary could not be stored.");
    } finally {
      setBusy(({ [entry.id]: _done, ...rest }) => rest);
      await refresh();
    }
  }

  async function removeLocally(entry: CatalogueEntry) {
    await uninstall(entry.id);
    onNotify(`${entry.name} was removed from this device. Every other dictionary is untouched.`);
    await refresh();
  }

  async function removeFromServer(entry: Pick<CatalogueEntry, "id" | "name">) {
    try {
      setRemote((await backendSession.removeDictionary(entry.id)).dictionaries);
      serverCopyChanged(entry.id);
      onNotify(`${entry.name} was removed. You can install it again.`);
    } catch (error) {
      onNotify(error instanceof AcervoApiError ? error.message : "That dictionary could not be removed.");
    }
  }

  const storedCount = local.length;
  const storedBytes = local.reduce((total, record) => total + record.bytes, 0);
  // Only what Settings put there: one that came with a deploy is not this page's to remove.
  const onServer = (remote ?? []).filter((one) => one.fromRelease);
  const serverBytes = (remote ?? []).reduce((total, one) => total + one.blobBytes + one.indexBytes, 0);
  const counted = (count: number) => `${count} ${count === 1 ? "dictionary" : "dictionaries"}`;

  const group = ([code, entries]: [string, CatalogueEntry[]]) => <Group
    key={code} title={`${languageFlag(code)} ${languageName(code)}`}
  >
    {entries.map((entry) => <DictionaryRow
      key={entry.id}
      entry={entry}
      local={local.find((record) => record.id === entry.id)}
      remote={remote?.find((record) => record.id === entry.id)}
      busy={busy[entry.id] ?? null}
      here={here}
      reachable={remote !== undefined}
      installs={installs}
      onToggle={(on) => setEnabled(entry.id, on)}
      onStore={() => void storeLocally(entry)}
      onRemove={() => void removeLocally(entry)}
      onRemoveFromServer={() => void removeFromServer(entry)}
    />)}
  </Group>;

  return <>
    {has && here && <Group foot="Each is someone else's work, under the licence beside it.">
      <Row label={remote?.length ? `${counted(remote.length)} installed` : "No dictionary installed"}
        hint="To look words up, see their forms, and check what a model wrote">
        {serverBytes > 0 && <Value>{formatBytes(serverBytes)}</Value>}
      </Row>
    </Group>}
    {has && !here && <Group foot={storage?.persisted ? "Storage here is protected from being cleared."
      : "This device may clear its storage if Acervo goes unused for a while."}>
      <Row
        label={storedCount === 0 ? "Nothing stored on this device" : `${counted(storedCount)} on this device`}
        hint={storageLine(storage, storedBytes)}
      >{storedCount > 0 && <Value>{formatBytes(storedBytes)}</Value>}</Row>
    </Group>}

    {has && remoteError && <Notice>{remoteError}</Notice>}

    {yours.map(group)}
    {others.length > 0 && yours.some(([language]) => language !== ANY_LANGUAGE) && <Group>
      <More label="More languages" value={String(others.length)} open={showOthers} onToggle={() => setOpened(!showOthers)} />
    </Group>}
    {showOthers && others.map(group)}
    {/* Apart from the rows above, where Remove means this device and a phone has no room for a second one. */}
    {has && !here && onServer.length > 0 && <Group
      title="Installed on your server" foot="Removing one here takes it from the server, not from a device that stored it."
    >
      {onServer.map((one) => <Row key={one.id} label={one.name} hint={formatBytes(one.blobBytes + one.indexBytes)}>
        <button type="button" className="tb-btn danger" aria-label={`Remove ${one.name} from the server`}
          disabled={installs.running(one.id) !== null} onClick={() => void removeFromServer(one)}>Remove</button>
      </Row>)}
    </Group>}
    <p className="pref-foot">Switched on applies to this device only.</p>
  </>;
}
