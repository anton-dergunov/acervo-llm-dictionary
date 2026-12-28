/**
 * New videos per night: a bar a night with its number, scrolling sideways to older ones, and under them
 * the chosen night in words. A line rather than a tooltip, because why a night stopped early is a
 * sentence, and on a phone a tooltip has neither the room nor a pointer to follow.
 */

import { useLayoutEffect, useRef, useState } from "react";
import type { GrowthDay } from "../api";
import { AlertIcon } from "../icons";
import { lastNight, nightWords, shortDay, stoppedEarly } from "./clipGrowth";

export default function NightChart({ days, today }: { days: GrowthDay[]; today: string }) {
  const scroller = useRef<HTMLDivElement>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const chosen = days.find((day) => day.day === picked) ?? lastNight(days) ?? days[days.length - 1];
  const peak = Math.max(1, ...days.map((day) => day.added ?? 0));
  const words = nightWords(chosen);

  /* Newest first in view: the oldest night is at the left, where a chart's time begins. */
  useLayoutEffect(() => {
    const box = scroller.current;
    if (box) box.scrollLeft = box.scrollWidth;
  }, [days.length]);

  /** One stop for the Tab key, and the arrows move along the nights. */
  function onKeyDown(event: React.KeyboardEvent, index: number) {
    const next = index + (event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0);
    if (next === index || !days[next]) return;
    event.preventDefault();
    setPicked(days[next].day);
    (event.currentTarget.parentElement?.children[next] as HTMLElement).focus();
  }

  return <div className="pref-chart">
    {days.some(stoppedEarly) && <div className="pref-legend">
      <span><i className="seg-ok" />Completed</span><span className="night-mark"><AlertIcon />Stopped early</span>
    </div>}
    <div className="pref-nights" ref={scroller} role="group" aria-label="New videos per night">
      {days.map((day, index) => {
        const said = nightWords(day);
        const early = stoppedEarly(day);
        return <button
          key={day.day} type="button" className="pref-night" aria-pressed={day === chosen}
          aria-label={`${said.head}. ${said.body}`} tabIndex={day === chosen ? 0 : -1}
          onClick={() => setPicked(day.day)} onKeyDown={(event) => onKeyDown(event, index)}
        >
          <span className="pref-night-plot">
            {early && <span className="night-mark"><AlertIcon /></span>}
            {day.added !== null && <>
              <span className="pref-night-n">{day.added}</span>
              <span className={`pref-night-bar ${early ? "seg-failed" : "seg-ok"}`} style={{ height: `${(day.added / peak) * 100}px` }} />
            </>}
          </span>
          <span className="pref-night-day">{shortDay(day.day, today)}</span>
        </button>;
      })}
    </div>
    <p className="pref-night-words" aria-live="polite"><b>{words.head}</b>{words.body && <span>{words.body}</span>}</p>
  </div>;
}
