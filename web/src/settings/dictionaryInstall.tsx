/**
 * Putting a published dictionary on the server from Settings, and the offer of one for a vocabulary's language
 * (`docs/features/dictionaries.md`, "Installing one").
 *
 * The server does the work, as a job. This asks for it, follows it, and says how it ended.
 */

import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { AcervoApiError, backendSession, type Job } from "../api";
import {
  ANY_LANGUAGE, catalogue, offeredFor, publishedDictionary, serverCopyChanged, type CatalogueEntry
} from "../dictionaries";
import { useFeatures } from "../features";
import { isOpen, jobFor, jobStream } from "../jobs";
import { stripOf } from "../ProgressStrip";
import type { ReplicaSnapshot } from "../repository";
import { vocabularies } from "../selectors";
import { refresh, SETTINGS, useServerSetting } from "./cache";
import { Group, Row } from "./kit";

const KIND = "dictionary.install";

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes) return "—";
  if (bytes >= 2 ** 30) return `${(bytes / 2 ** 30).toFixed(1)} GB`;
  if (bytes >= 2 ** 20) return `${Math.round(bytes / 2 ** 20)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export function direction(entry: CatalogueEntry): string {
  const from = entry.sourceLang === ANY_LANGUAGE ? "any" : entry.sourceLang;
  const to = entry.targetLang === ANY_LANGUAGE ? "any" : entry.targetLang;
  return from === to ? `${from}, monolingual` : `${from} → ${to}`;
}

export interface ServerInstalls {
  /** What is happening to this one: a line to show while it is being installed, and its job if it can be stopped. */
  running(id: string): { line: string; job: Job | null } | null;
  /** Why the last attempt failed. */
  failure(id: string): string | null;
  start(entry: CatalogueEntry): void;
  cancel(job: Job): void;
}

export function useServerInstalls(onNotify: (message: string) => void): ServerInstalls {
  const live = useSyncExternalStore(jobStream.subscribe, jobStream.getStatus);
  const followed = useRef(new Set<string>());
  /* Pressed and not yet a job, or finished and not yet in the server's list: neither may show Install again. */
  const [between, setBetween] = useState<ReadonlySet<string>>(new Set());
  const mark = (id: string, on: boolean) => setBetween((current) => {
    const next = new Set(current);
    if (on) next.add(id); else next.delete(id);
    return next;
  });

  useEffect(() => {
    live.bySubject.forEach((job) => {
      if (job.kind !== KIND || !job.subject) return;
      const { id } = job.subject;
      if (isOpen(job)) { followed.current.add(id); return; }
      if (!followed.current.delete(id) || job.state !== "done") return;
      mark(id, true);
      serverCopyChanged(id);
      void refresh(SETTINGS.dictionaries).catch(() => undefined).finally(() => mark(id, false));
      onNotify(`${catalogue.find((entry) => entry.id === id)?.name ?? "The dictionary"} is installed.`);
    });
  }, [live, onNotify]);

  const failed = (error: unknown, fallback: string) =>
    onNotify(error instanceof AcervoApiError ? error.message : fallback);

  return {
    running(id) {
      const job = jobFor(live, KIND, id);
      if (isOpen(job)) {
        const line = stripOf(job)?.phases[0]?.text ?? "Waiting to start";
        return { line, job: job.cancelRequested ? null : job };
      }
      return between.has(id) ? { line: "One moment", job: null } : null;
    },
    failure(id) {
      const job = jobFor(live, KIND, id);
      return job?.state === "failed" ? stripOf(job)?.failure ?? job.message : null;
    },
    start(entry) {
      mark(entry.id, true);
      void backendSession.enqueueJob({ kind: KIND, subject: { kind: "dictionary", id: entry.id } })
        .then((job) => { followed.current.add(entry.id); jobStream.apply(job); },
          (error: unknown) => failed(error, "The dictionary could not be installed."))
        .finally(() => mark(entry.id, false));
    },
    cancel(job) {
      void backendSession.cancelJob(job.id).then((stopped) => jobStream.apply(stopped),
        (error: unknown) => failed(error, "That could not be cancelled."));
    }
  };
}

/** The button a dictionary's row has while it can be, or is being, put on the server. */
export function InstallButton({ entry, installs, label = "Install" }: {
  entry: CatalogueEntry;
  installs: ServerInstalls;
  label?: string;
}) {
  const running = installs.running(entry.id);
  if (running) return running.job
    ? <button type="button" className="tb-btn" aria-label={`Cancel installing ${entry.name}`} onClick={() => installs.cancel(running.job!)}>Cancel</button>
    : null;
  const again = installs.failure(entry.id) !== null;
  return <button type="button" className="tb-btn" aria-label={`${again ? "Try again to install" : label} ${entry.name}`} onClick={() => installs.start(entry)}>
    {again ? "Try again" : label}
  </button>;
}

/** What a row says of the installing itself, or null when there is nothing to say. */
export function installLine(entry: CatalogueEntry, installs: ServerInstalls): string | null {
  return installs.running(entry.id)?.line ?? installs.failure(entry.id);
}

/** A published dictionary the server does not have. There is nothing to switch on yet, so it is not a switch. */
export function InstallRow({ entry, installs, reachable = true }: {
  entry: CatalogueEntry;
  installs: ServerInstalls;
  reachable?: boolean;
}) {
  const state = installLine(entry, installs) ?? formatBytes(publishedDictionary(entry.id)?.bytes);
  return <Row label={entry.name} hint={`${direction(entry)} · ${entry.licence} · ${state}`}>
    {reachable && <InstallButton entry={entry} installs={installs} />}
  </Row>;
}

/** Shown while a vocabulary's language has no dictionary on the server, where a vocabulary has just arrived. */
export function DictionaryOffers({ snapshot, onNotify }: {
  snapshot: ReplicaSnapshot;
  onNotify(message: string): void;
}) {
  const has = useFeatures().dictionaries;
  const { value: onServer } = useServerSetting(SETTINGS.dictionaries);
  const installs = useServerInstalls(onNotify);
  const offered = useMemo(
    () => has && onServer ? offeredFor(vocabularies(snapshot), onServer) : [], [has, onServer, snapshot]);
  if (!offered.length) return null;
  return <Group title="Dictionaries" foot="To look words up, see their forms, and check what a model wrote.">
    {offered.map((entry) => <InstallRow key={entry.id} entry={entry} installs={installs} />)}
  </Group>;
}
