/**
 * What Settings ▸ Clips says about how the corpus grows: a night in words, and how long there is still
 * to go. Pure, so every sentence can be tested without a page.
 */

import type { ClipGrowth, CorpusReadout, GrowthDay } from "../api";
import { byLanguageName, languageName } from "../languages";

/** The largest number the server takes for each, and what the page says when it is passed. */
export const MOST = { nightlyVideos: 1_000, videosPerLanguage: 10_000 };

const videos = (count: number) => `${count.toLocaleString()} new video${count === 1 ? "" : "s"}`;
const names = (codes: string[]) => [...codes].sort(byLanguageName).map(languageName).join(", ");

const dayOf = (day: string) => new Date(`${day}T00:00:00Z`);
const daysBetween = (from: string, to: string) => Math.round((dayOf(to).getTime() - dayOf(from).getTime()) / 86_400_000);

/** "28 Dec", under a bar. Days are the server's, written as they come. */
export const shortDay = (day: string, today: string) => day === today ? "Today"
  : dayOf(day).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

const longDay = (day: string) =>
  dayOf(day).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });

export const stoppedEarly = (day: GrowthDay) => day.refused || day.failed.length > 0 || day.error !== null;

/** The newest day that had an update, which is the one chosen when the page opens. */
export function lastNight(days: GrowthDay[]): GrowthDay | undefined {
  return [...days].reverse().find((day) => day.added !== null);
}

/** "Last night: 200 new videos", for the update that ended last. An afternoon's update is "Today". */
export function lastWords(growth: ClipGrowth): string {
  const day = lastNight(growth.days);
  if (!growth.last || !day) return "No update yet";
  const ago = daysBetween(day.day, growth.today);
  const when = ago === 0 ? (new Date(growth.last.at).getHours() < 12 ? "Last night" : "Today")
    : ago === 1 ? "Yesterday" : shortDay(day.day, growth.today);
  return `${when}: ${videos(growth.last.added)}`;
}

/** What to know about the last update, when it did not simply end. */
export function lastTrouble(growth: ClipGrowth): string | undefined {
  if (growth.last?.refused) return "YouTube refused, so it stopped early. The next update goes on from there.";
  if (growth.last?.failed) return "Something went wrong. Tap its bar below to see what.";
  return undefined;
}

/** One night in words: its date and count, then what it brought and why it stopped. */
export function nightWords(day: GrowthDay): { head: string; body: string } {
  if (day.added === null) return { head: longDay(day.day), body: "No update ran." };
  const said = [];
  const brought = Object.keys(day.byLanguage).sort(byLanguageName);
  if (brought.length) said.push(`${brought.map((code) => `${languageName(code)} ${day.byLanguage[code]}`).join(", ")}.`);
  if (day.refused) said.push("YouTube refused, so the update stopped early.");
  if (day.failed.length) said.push(`Nothing could be fetched for ${names(day.failed)}.`);
  if (day.exhausted.length) said.push(`No more videos in the channels of ${names(day.exhausted)}.`);
  if (day.error) said.push(day.error);
  return {
    head: `${longDay(day.day)}: ${videos(day.added)}${day.total === null ? "" : `, ${day.total.toLocaleString()} in all`}`,
    body: said.join(" ")
  };
}

/**
 * How long the corpus still grows at these numbers.
 *
 * A night's videos are shared equally between the languages that are below their number, and what one
 * cannot use goes to the next, so the nights left are simply the videos missing over the videos a night.
 */
export function growthWords(
  languages: NonNullable<CorpusReadout["languages"]>, nightly: number, wanted: number
): string {
  const missing = languages.map((one) => Math.max(0, wanted - one.videos)).filter((count) => count > 0);
  if (missing.length === 0) return `Every language has its ${wanted.toLocaleString()} videos, so nothing more is added.`;
  const nights = Math.ceil(missing.reduce((sum, count) => sum + count, 0) / nightly);
  const about = nights < 20 ? nights : Math.round(nights / 10) * 10;
  const each = nightly / missing.length;
  const share = each < 1 ? "Less than 1" : `About ${Math.round(each)}`;
  return `${share} per language each night; ${wanted.toLocaleString()} in about ${about.toLocaleString()} night${about === 1 ? "" : "s"}.`;
}
