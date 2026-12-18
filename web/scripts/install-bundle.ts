/**
 * Import bundles into an account from the laptop, with the app's own import:
 *
 *   printf '%s\n' "$PASSWORD" | npx tsx scripts/install-bundle.ts --server URL --email EMAIL \
 *     [--name NAME | --into NAME] ZIP...
 *
 * (run from `web/`; the password is read from stdin, never an argument.) A laptop tool for installing
 * the starter vocabularies without a browser (`docs/operations/deployment.md`, "Installing the starter
 * vocabularies"), not part of the app. It signs in, keeps a replica in memory (`MemoryDatabase`, the one the tests
 * use), and runs `importThroughServer` — the code Settings ▸ Data ▸ Import runs — so filling an
 * account is also a test of what a person installing a starter gets.
 *
 * Each vocabulary in a bundle comes in as a new vocabulary under the bundle's name, as Settings ▸ Data
 * ▸ Import does until told otherwise; a name the account already shows is refused, naming it, and
 * nothing of that bundle is imported. `--name NAME` gives the new vocabulary another name, and
 * `--into NAME` adds the words to the account's vocabulary of that name instead, skipping the ones it
 * already holds. Both are for a bundle of one vocabulary, such as a starter.
 *
 * An import never queues a job or spends a provider by itself. Nothing here deletes a word.
 */

import { readFileSync } from "node:fs";
import { basename } from "node:path";

/* What the app's modules expect of a browser, and only that: a `window` with no Mac host on it, and
   the `localStorage` the session is kept in. Set before the modules load, so they are imported
   dynamically below. */
const stored = new Map<string, string>();
Object.assign(globalThis, {
  window: globalThis,
  localStorage: {
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => { stored.set(key, value); },
    removeItem: (key: string) => { stored.delete(key); }
  }
});

const { API_PATH, backendSession } = await import("../src/api");
const { bundleArchive, mediaPaths } = await import("../src/bundleZip");
const { importThroughServer } = await import("../src/importRun");
const { MemoryDatabase } = await import("../src/localDatabase");
const { LocalAcervoRepository } = await import("../src/repository");
const { defaultTargets, readBundle, targetProblems } = await import("../src/transfer");
const { presentationOf } = await import("../src/languages");
const { vocabularies } = await import("../src/selectors");
type ImportTarget = import("../src/transfer").ImportTarget;
type BundlePlan = import("../src/transfer").BundlePlan;
type ImportReport = import("../src/transfer").ImportReport;
type VocabularyGraph = import("../src/domain").VocabularyGraph;
type StoredSession = import("../src/session").StoredSession;

function options(argv: string[]) {
  const value = (flag: string) => {
    const at = argv.indexOf(flag);
    if (at < 0 || !argv[at + 1]) throw new Error(`${flag} is required`);
    return argv[at + 1];
  };
  const given = (flag: string) => argv.includes(flag) ? value(flag) : null;
  const flags = new Set(["--server", "--email", "--name", "--into"]);
  // Refused rather than ignored: what it asked for would otherwise silently not happen.
  const unknown = argv.filter((arg, index) => arg.startsWith("--") && !flags.has(arg) && !flags.has(argv[index - 1] ?? ""));
  if (unknown.length) throw new Error(`unknown option: ${unknown.join(", ")}`);
  const zips = argv.filter((arg, index) => !arg.startsWith("--") && !flags.has(argv[index - 1] ?? ""));
  if (!zips.length) throw new Error("name at least one bundle zip");
  const name = given("--name");
  const into = given("--into");
  if (name && into) throw new Error("--name and --into are two different answers; give one");
  return {
    server: value("--server"), email: value("--email"), name, into, zips
  };
}

/**
 * Where each of the bundle's vocabularies goes: in as a new one under the bundle's name, unless the
 * command line said another name, or the account's vocabulary to add it to.
 */
function targetsFor(graph: VocabularyGraph, plan: BundlePlan, name: string | null, into: string | null): Map<string, ImportTarget> {
  const targets = defaultTargets(plan);
  if (!name && !into) return targets;
  if (plan.vocabularies.length !== 1) {
    throw new Error(`this bundle holds ${plan.vocabularies.length} vocabularies; --name and --into are for a bundle of one`);
  }
  const [{ directory }] = plan.vocabularies;
  if (name) return targets.set(directory, { kind: "new", name });
  const held = vocabularies(graph).find((one) => presentationOf(one).name.toLocaleLowerCase() === into!.trim().toLocaleLowerCase());
  if (!held) {
    const names = vocabularies(graph).map((one) => presentationOf(one).name).join(", ") || "none";
    throw new Error(`the account has no vocabulary called ${into} (it has: ${names})`);
  }
  return targets.set(directory, { kind: "existing", vocabularyId: held.id });
}

/**
 * The zip sent as `PUT /imports` takes it, with `fetch`: Node has no `XMLHttpRequest`, which the app
 * uses for its progress bar, and a laptop on the server's network needs none.
 */
async function upload(session: StoredSession, bytes: Uint8Array): Promise<string> {
  const response = await fetch(`${session.baseUrl}${API_PATH}/imports`, {
    method: "PUT", body: bytes as unknown as BodyInit,
    headers: { Authorization: `Bearer ${session.token}`, "Content-Type": "application/zip", Accept: "application/json" }
  });
  const envelope = await response.json().catch(() => ({})) as { data?: { importId: string }; error?: { message?: string } };
  if (!response.ok || !envelope.data) throw new Error(envelope.error?.message ?? `the upload failed (HTTP ${response.status})`);
  return envelope.data.importId;
}

async function main(): Promise<number> {
  const { server, email, name, into, zips } = options(process.argv.slice(2));
  const password = readFileSync(0, "utf8").split("\n")[0];
  const session = await backendSession.login(server, email, password);

  const repository = new LocalAcervoRepository(new MemoryDatabase());
  await repository.load(session.userId);
  /* What the sync engine is to the app, without its timers and window events. */
  const pull = async () => {
    const before = repository.state();
    const response = await backendSession.pullGraph(before.cursor);
    await repository.applyRemote(response.changes, response.cursor, response.datasetId);
  };
  await pull();

  let failures = 0;
  for (const zip of zips) {
    const bytes = new Uint8Array(readFileSync(zip));
    const { files, ...archive } = bundleArchive(basename(zip), bytes);
    const plan = readBundle(files);
    if (plan.problems.length) {
      failures += 1;
      console.error(`${basename(zip)}: ${plan.problems.length} files do not read; nothing imported`);
      plan.problems.slice(0, 5).forEach((problem) => console.error(`  ${problem.path}: ${problem.message}`));
      continue;
    }
    let targets: Map<string, ImportTarget>;
    try {
      targets = targetsFor(repository.snapshot(), plan, name, into);
    } catch (error) {
      failures += 1;
      console.error(`${basename(zip)}: ${error instanceof Error ? error.message : String(error)}; nothing imported`);
      continue;
    }
    const refused = [...targetProblems(repository.snapshot(), plan, targets).values()];
    if (refused.length) {
      failures += 1;
      console.error(`${basename(zip)}: nothing imported`);
      refused.forEach((problem) => console.error(`  ${problem} (--name gives it another, --into adds it to yours)`));
      continue;
    }
    const started = Date.now();
    let uploaded = started;
    let report: ImportReport;
    try {
      report = await importThroughServer({
        repository, pull, plan, targets, media: mediaPaths(archive), restoreClips: true,
        upload: () => upload(session, bytes),
        onProgress: (progress) => {
          if (progress.at === "adding") uploaded = Date.now();
        }
      });
    } catch (error) {
      failures += 1;
      console.error(`${basename(zip)}: ${error instanceof Error ? error.message : String(error)}; nothing imported`);
      continue;
    }
    const seconds = (from: number, to: number) => ((to - from) / 1000).toFixed(1);
    const done = Date.now();
    console.log(`${basename(zip)}: ${report.added} words added, ${report.skipped.length} already held, `
      + `${report.picturesRestored} pictures, ${report.pronunciationsRestored} recordings, ${report.storiesAdded} stories, ${report.loopsAdded} loops, `
      + `${report.failed.length} left out; ${seconds(started, done)} s (upload ${seconds(started, uploaded)} s, the rest ${seconds(uploaded, done)} s)`);
    report.failed.slice(0, 10).forEach((problem) => console.error(`  ${problem.path}: ${problem.message}`));
    if (report.failed.length) failures += 1;
  }
  return failures ? 1 : 0;
}

process.exitCode = await main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : String(error));
  return 2;
});
