/**
 * Take the stories and loops a starter's showcase made out of the scratch server, for the builder:
 *
 *   printf '%s\n' "$PASSWORD" | npx tsx scripts/starter-showcase-collect.ts --server URL --email EMAIL \
 *     --made made.json --out ../data/starter/showcase/es-MX
 *
 * (run from `web/`; the password is read from stdin.) A laptop tool, run by `scripts/starter/make_showcase.py`
 * and not part of the app. It signs in as `install-bundle.ts` does, pulls the replica into memory, and
 * asks the app's own export code (`storiesIn`, `loopsIn`) for the stories and loops that `--made` names
 * as whole, so the files are exactly what Settings ▸ Data ▸ Export would carry.
 *
 * What it writes, under `--out` (`docs/features/starter-vocabularies.md`, "Stories and loops"):
 *
 * - `showcase.json`: `{ at, stories, loops }`, each `{ name, story | loop }` as `BundleContent` has them,
 *   without a directory. A story's words and a loop's items still name the scratch account's word files;
 * - `words.json`: each of those word files' path → `{ lemma, pos }`, which is what the builder finds the
 *   starter's own word by (the scratch account's numbering of two words with one slug is its own);
 * - `media/stories/<name>/…` and `media/loops/<name>.mp3`: the pictures, the narration and the tracks.
 *
 * `media/` is ignored by Git, like the starters' recordings; the rest is tracked.
 */

import { mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";

const stored = new Map<string, string>();
Object.assign(globalThis, {
  window: globalThis,
  localStorage: {
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => { stored.set(key, value); },
    removeItem: (key: string) => { stored.delete(key); }
  }
});

const { API_PATH, SCHEMA_VERSION, backendSession } = await import("../src/api");
const { MemoryDatabase } = await import("../src/localDatabase");
const { LocalAcervoRepository } = await import("../src/repository");
const { exportBundle, loopsIn, readBundle, storiesIn } = await import("../src/transfer");
type LoopScripts = import("../src/transfer").LoopScripts;

interface Made {
  [starter: string]: {
    vocabularyId: string;
    stories: Record<string, { id: string }>;
    loops: Record<string, { id: string }>;
  };
}

function options(argv: string[]) {
  const value = (flag: string) => {
    const at = argv.indexOf(flag);
    if (at < 0 || !argv[at + 1]) throw new Error(`${flag} is required`);
    return argv[at + 1];
  };
  return { server: value("--server"), email: value("--email"), made: value("--made"), out: value("--out") };
}

/** `stories/<directory>/<rest>` → `stories/<rest>`: the starter puts its own directory back. */
const withoutDirectory = (path: string) => {
  const [root, , ...rest] = path.split("/");
  return [root, ...rest].join("/");
};

async function main(): Promise<number> {
  const { server, email, made: madePath, out } = options(process.argv.slice(2));
  const password = readFileSync(0, "utf8").split("\n")[0];
  const made = JSON.parse(readFileSync(madePath, "utf8")) as Made;
  const [[starter, entry]] = Object.entries(made);

  const session = await backendSession.login(server, email, password);
  const repository = new LocalAcervoRepository(new MemoryDatabase());
  await repository.load(session.userId);
  // The whole graph in one answer, with no timeout: the app's 15 s is for a device catching up, and a
  // scratch account holding every starter (~10,000 words) took longer and was "not reached".
  const pulled = await fetch(`${server}${API_PATH}/graph?schemaVersion=${SCHEMA_VERSION}&since=0`, {
    headers: { ...backendSession.mediaHeaders(), Accept: "application/json" }, cache: "no-store"
  });
  if (!pulled.ok) throw new Error(`the server answered ${pulled.status} for the graph`);
  const response = (await pulled.json()).data;
  await repository.applyRemote(response.changes, response.cursor, response.datasetId);
  const graph = repository.snapshot();

  // Only what the run judged whole: a story partly drawn would be carried as it stands.
  const whole = {
    stories: new Set(Object.values(entry.stories).map((one) => one.id)),
    loops: new Set(Object.values(entry.loops).map((one) => one.id))
  };
  const held = {
    ...graph,
    stories: graph.stories.filter((story) => whole.stories.has(story.id)),
    loops: graph.loops.filter((loop) => whole.loops.has(loop.id))
  };
  const choice = { vocabularyId: entry.vocabularyId };

  const scripts = new Map<string, Record<string, unknown> | null>() as LoopScripts & Map<string, Record<string, unknown> | null>;
  for (const loop of held.loops) scripts.set(loop.id, (await backendSession.loopScript(loop.id)).script);
  const { stories, media: storyMedia } = storiesIn(held, choice);
  const { loops, media: loopMedia } = loopsIn(held, choice, scripts);
  if (stories.length !== whole.stories.size || loops.length !== whole.loops.size) {
    throw new Error(`${starter}: ${stories.length} of ${whole.stories.size} stories and ${loops.length} of ${whole.loops.size} loops `
      + "can be exported; a run that judged them whole should have all");
  }

  // The words by what they are, from the same export that names their files.
  const files = exportBundle(held, {
    vocabularyId: entry.vocabularyId, markdown: false, images: false, pronunciations: false, stories: false, loops: false
  }, new Date().toISOString());
  const words: Record<string, { lemma: string; pos: string }> = {};
  readBundle(files).articles.forEach(({ path, draft }) => { words[path] = { lemma: draft.lemma, pos: draft.pos }; });

  // Written beside `out` and moved into place only when whole, so a run stopped halfway leaves the
  // last collection as it was rather than a folder with half its files.
  const partial = `${out}.partial`;
  rmSync(partial, { recursive: true, force: true });
  const write = (path: string, content: string | Uint8Array) => {
    mkdirSync(dirname(join(partial, path)), { recursive: true });
    writeFileSync(join(partial, path), content);
  };
  for (const { path, reference } of [...storyMedia, ...loopMedia]) {
    const answer = await fetch(backendSession.mediaFileUrl(reference), { headers: backendSession.mediaHeaders() });
    if (!answer.ok) throw new Error(`${path}: the server answered ${answer.status} for ${reference}`);
    write(join("media", withoutDirectory(path)), new Uint8Array(await answer.arrayBuffer()));
  }
  const at = [...held.stories, ...held.loops].map((one) => one.editedAt).sort().at(-1) ?? new Date(0).toISOString();
  write("showcase.json", `${JSON.stringify({
    at,
    stories: stories.map(({ name, story }) => ({ name, story })),
    loops: loops.map(({ name, loop }) => ({ name, loop }))
  }, null, 2)}\n`);
  write("words.json", `${JSON.stringify(words, null, 2)}\n`);
  rmSync(out, { recursive: true, force: true });
  renameSync(partial, out);
  console.log(`${starter}: ${stories.length} stories, ${loops.length} loops, ${storyMedia.length + loopMedia.length} files`);
  return 0;
}

process.exitCode = await main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : String(error));
  return 2;
});
