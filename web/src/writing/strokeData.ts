/**
 * How one character is written, as the pinned dataset describes it (`docs/features/writing.md`).
 *
 * For each stroke, in the standard order, its **outline** — an SVG path, the shape it leaves — and its
 * **median**, the centre line in the direction the stroke is written. A Chinese character is Make Me a
 * Hanzi's, as packaged by hanzi-writer-data (Arphic Public License), and has both. A Japanese one is
 * KanjiVG's (CC BY-SA 3.0), which has centre lines alone, so its outlines are drawn here from those and
 * from how each stroke ends. Everything is in one box,
 * 1024 units wide, with y pointing *up* from a baseline: x runs 0…1024 and y −124…900. The page
 * draws in that space through one transform, and a pointer is brought into it by `toCharacter`, so
 * nothing that checks a stroke ever sees a pixel.
 */

import { isJapanese } from "../furigana";
import { isMandarin } from "../languages";

export interface Point { x: number; y: number }

/** What the server answers for one character, as the dataset ships it. */
export interface CharacterStrokes {
  /** The outlines, where the dataset has them. */
  strokes?: string[];
  medians: [number, number][][];
  /** Where it has none, how each stroke ends: `s` swept off the paper, `h` flicked, `.` stopped. */
  ends?: string;
  /** The strokes that make up the radical, where the dataset names one. */
  radStrokes?: number[];
}

/** One stroke, ready to be drawn and matched against. */
export interface Stroke {
  index: number;
  outline: string;
  median: Point[];
  inRadical: boolean;
  /** How wide it is to be shown being written: a line's own width, or null for a brush shape. */
  line: number | null;
}

export interface Character {
  symbol: string;
  strokes: Stroke[];
}

export const BOX = 1024;
/** The top of the box in the dataset's own coordinates; its foot is `TOP - BOX`. */
export const TOP = 900;
/** Room around the box, in the same units, so a stroke that starts at an edge can still be drawn. */
export const MARGIN = 40;
/** The SVG transform that takes the dataset's y-up space into the page's y-down one. */
export const FLIP = `translate(0 ${TOP}) scale(1 -1)`;

/** The width of a stroke known only by its centre line. */
export const LINE = 62;
/** How thin a swept or flicked stroke is where it leaves the paper, and over how much of its end. */
const TIP = 14;
const SWEEP = { share: 0.6, most: 420 };
const FLICK = { share: 0.35, most: 90 };

/**
 * The outline of a stroke known only by its centre line: round at both ends and as wide throughout,
 * except that one leaving the paper thins towards its end. It is a path of overlapping pieces, one for
 * each step of the line and all wound the same way, so it is whole at any bend or crossing.
 */
export function outlineOf(median: Point[], end = "."): string {
  const along = [0];
  for (let index = 1; index < median.length; index += 1) {
    along.push(along[index - 1] + Math.hypot(median[index].x - median[index - 1].x, median[index].y - median[index - 1].y));
  }
  const total = along[along.length - 1];
  const thinning = end === "s" ? SWEEP : end === "h" ? FLICK : null;
  const over = thinning ? Math.min(total * thinning.share, thinning.most) : 0;
  const radius = (index: number) => {
    const into = over ? Math.max(0, 1 - (total - along[index]) / over) : 0;
    return (LINE - (LINE - TIP) * into ** 1.3) / 2;
  };
  const at = (x: number, y: number) => `${x.toFixed(1)} ${y.toFixed(1)}`;
  const pieces: string[] = [];
  for (let index = 1; index < median.length; index += 1) {
    const a = median[index - 1];
    const b = median[index];
    const span = along[index] - along[index - 1];
    if (!span) continue;
    const nx = -(b.y - a.y) / span;
    const ny = (b.x - a.x) / span;
    const ra = radius(index - 1);
    const rb = radius(index);
    pieces.push(`M ${at(a.x + nx * ra, a.y + ny * ra)} L ${at(b.x + nx * rb, b.y + ny * rb)} `
      + `A ${rb.toFixed(1)} ${rb.toFixed(1)} 0 0 0 ${at(b.x - nx * rb, b.y - ny * rb)} L ${at(a.x - nx * ra, a.y - ny * ra)} `
      + `A ${ra.toFixed(1)} ${ra.toFixed(1)} 0 0 0 ${at(a.x + nx * ra, a.y + ny * ra)} Z`);
  }
  return pieces.join(" ");
}

export function character(symbol: string, data: CharacterStrokes): Character {
  const radical = new Set(data.radStrokes ?? []);
  return {
    symbol,
    strokes: data.medians.map((points, index) => {
      const median = points.map(([x, y]) => ({ x, y }));
      return {
        index,
        outline: data.strokes?.[index] ?? outlineOf(median, data.ends?.[index]),
        median,
        inRadical: radical.has(index),
        line: data.strokes ? null : LINE
      };
    })
  };
}

/** A point on the drawn square, given as a fraction of its width and height, in dataset units. */
export function toCharacter(fractionX: number, fractionY: number): Point {
  const span = BOX + 2 * MARGIN;
  return { x: fractionX * span - MARGIN, y: TOP - (fractionY * span - MARGIN) };
}

/** A dataset point in the page's y-down space, for whatever is drawn outside the flipped group. */
export function toPage(point: Point): Point {
  return { x: point.x, y: TOP - point.y };
}

/** The characters of a text in the Han script. */
const HAN = /\p{Script=Han}/u;
export function isHan(symbol: string): boolean {
  return HAN.test(symbol);
}

export function hanCharacters(text: string): string[] {
  return Array.from(text).filter(isHan);
}

/** The stroke data a language is written with, or null for one there is none for. */
export type StrokeLanguage = "zh" | "ja";
export function strokeLanguage(language: string): StrokeLanguage | null {
  return isMandarin(language) ? "zh" : isJapanese(language) ? "ja" : null;
}

const JAPANESE = /[\p{Script=Han}〆ぁ-ゖゝゞァ-ヺーヽヾ]/u;

/** The characters of a word that can be practised on the Write sheet: in Japanese, its kana too. */
export function writableCharacters(text: string, language: string): string[] {
  const written = strokeLanguage(language);
  if (written === "ja") return Array.from(text.normalize("NFC")).filter((symbol) => JAPANESE.test(symbol));
  return written ? hanCharacters(text) : [];
}
