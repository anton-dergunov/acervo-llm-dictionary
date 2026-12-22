/**
 * Settings ▸ Data ▸ Back up to git: the repository the server pushes this account's words and
 * pictures to every night, and how the last run went (`docs/features/export.md`, "Backup to git").
 *
 * The token is pasted once and kept on the server; only its first and last four characters come back.
 * Back up now is a job like any other, so the line follows it to its outcome.
 */

import { useEffect, useState, useSyncExternalStore } from "react";
import { AcervoApiError, backendSession, type BackupStatus } from "../api";
import { isOpen, jobFor, jobStream } from "../jobs";
import { refresh, SETTINGS, useServerSetting } from "./cache";
import { Action, Group, Notice, Placeholder, Row, TextField, Value } from "./kit";
import { Buttons } from "./ProviderPages";

const EXAMPLE = "https://github.com/you/acervo-backup.git";

function when(instant: string | null | undefined): string {
  if (!instant) return "";
  const at = new Date(instant);
  return Number.isNaN(at.getTime()) ? "" : at.toLocaleString();
}

const counted = (n: number | null | undefined, one: string, many: string) =>
  `${(n ?? 0).toLocaleString()} ${n === 1 ? one : many}`;

/** The last run, in a line. A failure carries its own sentence. */
export function lastRunLine(status: BackupStatus): string {
  const run = status.lastRun;
  if (!run) return "Not run yet. It runs every night.";
  const held = `${counted(run.words, "word", "words")}, ${counted(run.pictures, "picture", "pictures")}`;
  if (run.outcome === "failed") return `Failed ${when(run.at)}: ${run.error ?? "no reason given."}`;
  if (run.outcome === "unchanged") return `Up to date, checked ${when(run.at)} · ${held}`;
  return `Backed up ${when(run.at)} · ${held}`;
}

export default function BackupPanel({ onNotify }: { onNotify(message: string): void }) {
  const { value: status, error, set } = useServerSetting(SETTINGS.backup);
  const live = useSyncExternalStore(jobStream.subscribe, jobStream.getStatus);
  const [editing, setEditing] = useState(false);
  const [remote, setRemote] = useState("");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<"save" | "now" | "remove" | null>(null);
  const [refused, setRefused] = useState<string | null>(null);

  const job = jobFor(live, "backup", "backup");
  const running = isOpen(job);
  // A run that has just finished wrote a new last run on the server.
  useEffect(() => {
    if (job && !isOpen(job)) void refresh(SETTINGS.backup).catch(() => undefined);
  }, [job?.id, job?.state]);

  if (!status) return error ? <Notice>{error}</Notice> : <Placeholder rows={2} />;

  const open = () => { setRemote(status.remote ?? ""); setToken(""); setRefused(null); setEditing(true); };
  const save = async () => {
    setBusy("save");
    setRefused(null);
    try {
      set(await backendSession.saveBackup({ remote: remote.trim(), ...(token.trim() ? { token: token.trim() } : {}) }));
      setEditing(false);
      setToken("");
    } catch (failure) {
      setRefused(failure instanceof AcervoApiError ? failure.message : "That was not saved.");
    } finally {
      setBusy(null);
    }
  };
  const now = async () => {
    setBusy("now");
    try {
      jobStream.apply(await backendSession.enqueueJob({ kind: "backup", subject: { kind: "backup", id: "backup" } }));
    } catch (failure) {
      onNotify(failure instanceof AcervoApiError ? failure.message : "The backup could not be started.");
    } finally {
      setBusy(null);
    }
  };
  const remove = async () => {
    setBusy("remove");
    try { set(await backendSession.removeBackup()); }
    catch (failure) { onNotify(failure instanceof AcervoApiError ? failure.message : "That was not saved."); }
    finally { setBusy(null); }
  };

  if (editing) return <>
    {refused && <Notice>{refused}</Notice>}
    <Group title="Back up to git" aligned
      foot="A fine-grained token with Contents: read and write on that repository only. It is kept on your server.">
      <TextField label="Repository" value={remote} mono placeholder={EXAMPLE} onChange={setRemote} />
      <TextField label="Token" value={token} secret mono
        placeholder={status.token ? "Keep the current one" : "Paste it here"} onChange={setToken} />
    </Group>
    <Buttons busy={busy === "save"} label="Check and save"
      onCancel={() => { setEditing(false); setRefused(null); }} onSubmit={() => void save()} />
  </>;

  if (!status.remote) return <Group title="Back up to git"
    foot="Your words and pictures, every night, to a private repository of yours.">
    <Row label="Not set up">
      <button type="button" className="tb-btn" onClick={open}>Set up…</button>
    </Row>
  </Group>;

  return <>
    <Group title="Back up to git" foot="Every night, when something has changed.">
      {/* The address as the hint, which wraps: as a value it would not, and a long one widens the card. */}
      <Row label="Repository" hint={status.remote}>
        <button type="button" className="tb-btn" onClick={open}>Change</button>
      </Row>
      <Row label="Token"><Value mono>{status.token ?? "None"}</Value></Row>
      <Row label="Last backup" hint={running ? "Backing up now." : lastRunLine(status)}>
        <button type="button" className="tb-btn" disabled={busy !== null || running} onClick={() => void now()}>
          {running || busy === "now" ? "Backing up…" : "Back up now"}
        </button>
      </Row>
    </Group>
    <Group foot="The repository and what is in it are left as they are.">
      <Action danger disabled={busy !== null} onClick={() => void remove()}>Stop backing up</Action>
    </Group>
  </>;
}
