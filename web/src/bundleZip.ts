/**
 * A bundle as a zip: the archive's bytes in, its text files, pictures and clips out.
 *
 * Pure — no DOM, no transport — so the Settings panel and the laptop's installer for the starter
 * vocabularies (`web/scripts/install-bundle.ts`) read an archive the same way. What a bundle *is*
 * lives in `transfer.ts`; this is only the archive around it.
 */

import { strFromU8, unzipSync } from "fflate";
import { AUDIO_DIRECTORY, LOOPS_DIRECTORY, MEDIA_DIRECTORY, STORIES_DIRECTORY, type BundleFile } from "./transfer";

/** Whatever the archiver on the other machine felt like adding. None of it is vocabulary. */
const NOISE = /(^|\/)(__MACOSX\/|\.DS_Store$|\._)/;

/** A directory anywhere in the path, so a bundle zipped inside a folder keeps its pictures. */
const under = (directory: string) => new RegExp(`(^|/)${directory}/`);
const MEDIA = under(MEDIA_DIRECTORY);
const AUDIO = under(AUDIO_DIRECTORY);
const STORIES = under(STORIES_DIRECTORY);
const LOOPS = under(LOOPS_DIRECTORY);

export interface BundleArchive {
  files: BundleFile[];
  pictures: Map<string, Uint8Array>;
  recordings: Map<string, Uint8Array>;
  /** A story's pictures and passages, under `stories/`; its `story.yaml` is text like any other. */
  storyMedia: Map<string, Uint8Array>;
  /** Each loop's track, under `loops/`; its `.yaml` is text like any other. */
  loopTracks: Map<string, Uint8Array>;
}

/**
 * A file's name in the zip. A zip says whether a name is UTF-8, and a Mac's own archiver writes UTF-8
 * without saying so (Safari unpacks a download, and its folder is then compressed again), which `fflate`
 * reads a byte to a letter. The server reads the same names the same way (`services/bundle_import.py`).
 */
function nameOf(path: string): string {
  if (!/[\u0080-\u00ff]/.test(path) || /[^\u0000-\u00ff]/.test(path)) return path;
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(Uint8Array.from(path, (letter) => letter.charCodeAt(0)));
  } catch { return path; }
}

/**
 * The bundle's text files, and its pictures and clips kept as bytes.
 *
 * Split because `strFromU8` on a WebP or an MP3 produces mojibake — everything under `media/`, and
 * every recording under `audio/`, every story's picture and passage under `stories/` and every loop's
 * track under `loops/`, has to stay binary all the way to the route that stores it. A clip's
 * `clips.yaml`, a story's `story.yaml` and a loop's `.yaml` are text like any other. A single YAML file, not a zip, is one word document.
 */
export function bundleArchive(name: string, bytes: Uint8Array): BundleArchive {
  if (!/\.zip$/i.test(name)) {
    return { files: [{ path: name, text: strFromU8(bytes) }], pictures: new Map(), recordings: new Map(), storyMedia: new Map(), loopTracks: new Map() };
  }
  const files: BundleFile[] = [];
  const pictures = new Map<string, Uint8Array>();
  const recordings = new Map<string, Uint8Array>();
  const storyMedia = new Map<string, Uint8Array>();
  const loopTracks = new Map<string, Uint8Array>();
  Object.entries(unzipSync(bytes))
    .map(([path, content]) => [nameOf(path), content] as const)
    .filter(([path, content]) => !path.endsWith("/") && !NOISE.test(path) && content.length > 0)
    .forEach(([path, content]) => {
      if (MEDIA.test(path)) pictures.set(path, content);
      else if (AUDIO.test(path) && !/\.ya?ml$/i.test(path)) recordings.set(path, content);
      else if (STORIES.test(path) && !/\.ya?ml$/i.test(path)) storyMedia.set(path, content);
      else if (LOOPS.test(path) && !/\.ya?ml$/i.test(path)) loopTracks.set(path, content);
      else files.push({ path, text: strFromU8(content) });
    });
  return { files, pictures, recordings, storyMedia, loopTracks };
}

/** Every file of the archive that is not text, by its path in the zip: what an import plan names a file by. */
export function mediaPaths(archive: Omit<BundleArchive, "files">): Set<string> {
  return new Set([archive.pictures, archive.recordings, archive.storyMedia, archive.loopTracks].flatMap((files) => [...files.keys()]));
}
