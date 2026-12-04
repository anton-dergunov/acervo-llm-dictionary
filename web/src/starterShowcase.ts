/**
 * Carrying a starter's showcase — its stories and loops, made on a scratch server by
 * `scripts/starter/make_showcase.py` and taken out by `web/scripts/starter-showcase-collect.ts` — into
 * the starter's own bundle (`web/scripts/starter-bundle.ts`).
 *
 * The scratch account named each word's file by its own numbering (`namedWords` numbers two words with
 * one slug in the order of their ids, and a scratch account's ids are not the builder's), so a story's
 * `es/pan-2.yaml` may be a different word in the starter than there. A word is therefore found again by
 * what it is, its lemma and part of speech, and refused where that names none or several: a story
 * that points at the wrong word cannot be told from the right one afterwards.
 *
 * Nothing here reads a file; the builder does, which keeps this the part that is tested.
 */

import { loopPath, storyPath, wordPath, type BundleContent, type BundleLoop, type BundleStory } from "./transfer";

/** What the collector wrote to `showcase.json`: each story and loop without its directory. */
export interface Showcase {
  at: string;
  stories: Array<{ name: string; story: BundleStory }>;
  loops: Array<{ name: string; loop: BundleLoop }>;
}

export interface WordIdentity {
  lemma: string;
  pos: string;
}

export interface StarterWord extends WordIdentity {
  /** The word's file in the starter's bundle, as `wordPath` writes it. */
  path: string;
}

export interface Carried {
  stories: NonNullable<BundleContent["stories"]>;
  loops: NonNullable<BundleContent["loops"]>;
  /** Each file to put in the zip: where it goes in the bundle, and where the collector put it under `media/`. */
  media: Array<{ path: string; from: string }>;
}

/**
 * The showcase as the starter's bundle carries it. `accountWords` is the collector's `words.json`
 * (the scratch account's word file → the word), `starterWords` the starter's own, `media` the files
 * the collector fetched, as paths under its `media/` directory (`stories/<name>/part-1.webp`,
 * `loops/<name>.mp3`). Throws, naming every problem at once, rather than carry a showcase that does not
 * hold together: a word that is not found, a picture or a track that was not fetched.
 */
export function carryShowcase(
  showcase: Showcase, accountWords: Record<string, WordIdentity>, starterWords: StarterWord[],
  directory: string, media: string[]
): Carried {
  const problems: string[] = [];
  const fetched = new Set(media);
  const used = new Set<string>();

  const wordFile = (accountPath: string | null, where: string): string | null => {
    if (accountPath === null) {
      problems.push(`${where}: a word has no file`);
      return null;
    }
    const identity = accountWords[accountPath];
    if (!identity) {
      problems.push(`${where}: ${accountPath} is not a word the collector listed`);
      return null;
    }
    const matches = starterWords.filter((word) => word.lemma === identity.lemma && word.pos === identity.pos);
    if (matches.length !== 1) {
      problems.push(`${where}: ${matches.length} starter words are ${identity.lemma} (${identity.pos}), not one`);
      return null;
    }
    return matches[0].path;
  };
  const need = (file: string, where: string): string => {
    if (!fetched.has(file)) problems.push(`${where}: ${file} was not collected`);
    used.add(file);
    return file;
  };

  const stories = showcase.stories.map(({ name, story }) => ({
    directory, name,
    story: {
      ...story,
      words: story.words.map((word) => ({ ...word, word: wordFile(word.word, `story ${name}`) })),
      parts: story.parts.map((part) => {
        if (part.picture) need(`stories/${name}/${part.picture}`, `story ${name}`);
        part.passages.forEach((passage) => need(`stories/${name}/${passage.file}`, `story ${name}`));
        return part;
      })
    }
  }));
  const loops = showcase.loops.map(({ name, loop }) => {
    need(`loops/${loop.track}`, `loop ${name}`);
    return {
      directory, name,
      loop: { ...loop, items: loop.items.map((item) => ({ ...item, word: wordFile(item.word, `loop ${name}`) })) }
    };
  });
  const stray = media.filter((file) => !used.has(file));
  if (stray.length) problems.push(`${stray.length} collected files belong to no story or loop (${stray[0]})`);
  if (problems.length) throw new Error(`the showcase does not hold together:\n  ${problems.join("\n  ")}`);

  return {
    stories, loops,
    media: [...used].sort().map((from) => {
      const [kind, ...rest] = from.split("/");
      const path = kind === "stories"
        ? storyPath(directory, rest[0], rest.slice(1).join("/"))
        : loopPath(directory, rest.join("/"));
      return { path, from };
    })
  };
}

/** A starter's word, for `carryShowcase`: where the builder wrote it and what it is. */
export function starterWord(directory: string, name: string, draft: WordIdentity): StarterWord {
  return { path: wordPath(directory, name), lemma: draft.lemma, pos: draft.pos };
}
