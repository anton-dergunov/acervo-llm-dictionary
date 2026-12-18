/**
 * An import against the server: the bundle's zip up once, the plan `transfer.importPlan` built
 * applied in one transaction, and one pull to bring the result in (`docs/features/export.md`,
 * "Import"). Nothing else: an import asks for no enrichment and no model call, now or later.
 *
 * `transfer.ts` decides what an import does and holds no transport; this module supplies the
 * transport, so Settings ▸ Data ▸ Import and the laptop's installer for the starter vocabularies
 * (`web/scripts/install-bundle.ts`) run one import, not two. It imports nothing that needs a browser:
 * the caller brings the repository, the pull and the upload, which in the app are the replica, the
 * sync engine and the file the person picked.
 */

import { backendSession } from "./api";
import type { AcervoRepository } from "./repository";
import { importPlan, namedFiles, type BundleMedia, type BundlePlan, type ImportReport, type ImportTarget } from "./transfer";

/** Where an import is: sending the zip, then the server writing what it brings. */
export type ImportProgress = { at: "uploading"; fraction: number } | { at: "adding" };

export interface ImportRun {
  repository: AcervoRepository;
  /** Brings the server's records into the repository: `syncEngine.syncNow` in the app. */
  pull(): Promise<unknown>;
  plan: BundlePlan;
  /** Where each of the bundle's vocabularies goes, by its directory, as the owner chose (`transfer.targetProblems` must find nothing). */
  targets: ReadonlyMap<string, ImportTarget>;
  /** Every file of the zip that is not text, by its path there (`bundleZip.mediaPaths`). */
  media: BundleMedia;
  /** Whether the bundle's recordings are put back, or left for the server to record again. */
  restoreClips: boolean;
  /** Sends the zip as it is (`backendSession.uploadImport` in the app) and answers its import id. */
  upload(onProgress: (fraction: number) => void, signal?: AbortSignal): Promise<string>;
  onProgress?(progress: ImportProgress): void;
  /** Stops the upload. Once the server is writing, it finishes or writes nothing. */
  signal?: AbortSignal;
}

export const IMPORT_RUNNING = "An import is already running in this window.";
export const IMPORT_STOPPED = "The import was stopped, and nothing was added.";
let importing = false;

/**
 * Refused with `IMPORT_RUNNING` while another import from this window is still going: "already held"
 * is decided from the replica when the plan is built, and the replicated collections carry no
 * uniqueness constraint, so two runs would each add every word. A run outlives the Settings window
 * that started it, so reopening Settings could otherwise start a second.
 *
 * Throws, naming why, when the import is refused or stopped; then nothing was written.
 */
export async function importThroughServer(run: ImportRun): Promise<ImportReport> {
  if (importing) throw new Error(IMPORT_RUNNING);
  importing = true;
  try {
    const { ownerId, deviceId } = run.repository.state();
    const { plan, report } = importPlan(
      run.repository.snapshot(), run.plan, run.targets, run.media, { ownerId, deviceId }, run.restoreClips
    );
    // A lone word file, or a bundle whose files are all left out, names none and needs no upload.
    let importId: string | null = null;
    if (namedFiles(plan).length) {
      run.onProgress?.({ at: "uploading", fraction: 0 });
      importId = await run.upload((fraction) => run.onProgress?.({ at: "uploading", fraction }), run.signal)
        .catch((error: unknown) => { throw run.signal?.aborted ? new Error(IMPORT_STOPPED) : error; });
    }
    if (run.signal?.aborted) throw new Error(IMPORT_STOPPED);
    run.onProgress?.({ at: "adding" });
    const written = await backendSession.applyImport(deviceId, plan, importId);
    // The server wrote everything at once, so one pull brings all of it.
    await run.pull();
    return {
      ...report, added: written.words, picturesRestored: written.pictures, pronunciationsRestored: written.recordings,
      storiesAdded: written.stories, loopsAdded: written.loops
    };
  } finally {
    importing = false;
  }
}
