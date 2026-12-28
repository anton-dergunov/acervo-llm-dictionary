/**
 * What every page of Settings is built from, so that every page looks and behaves alike.
 *
 * A **group** is a titled card of rows. A **row** is a label with at most one short hint under it on
 * the left and its control on the right. The hint says what the setting does for you, in a dozen
 * words — never how it works inside; that is what the feature's document is for. A **notice** is a
 * fact the owner has to act on (no provider, a service that does not answer), never an explanation.
 *
 * The markup is the prototype's (`design/ui-prototype/settings.js`), and so is the CSS.
 */

import { createContext, useContext, useState, type ReactNode } from "react";
import { AlertIcon, CheckIcon, ChevronIcon, DownIcon, DownloadIcon, ForwardIcon, PauseIcon, PlayIcon } from "../icons";

export function Group({ title, count, foot, aligned = false, choice, children }: {
  title?: string;
  /** A short tally at the right of the title, such as "18 of 23 on". */
  count?: string;
  foot?: ReactNode;
  /** A form: every field and select starts at the same place, whatever its label's length. */
  aligned?: boolean;
  /** Its rows are `Choice`s, of which one is chosen: what they choose, for a screen reader. */
  choice?: string;
  children: ReactNode;
}) {
  return <section className="pref-group" aria-label={title}>
    {title && <h4>{title}{count && <span className="count">{count}</span>}</h4>}
    <div className={`pref-card${aligned ? " aligned" : ""}`} role={choice && "radiogroup"} aria-label={choice}>{children}</div>
    {foot && <p className="pref-foot">{foot}</p>}
  </section>;
}

function Text({ label, hint, mono = false }: { label: ReactNode; hint?: ReactNode; mono?: boolean }) {
  return <span className="pref-text">
    <span className={`pref-label${mono ? " mono" : ""}`}>{label}</span>
    {hint && <span className="pref-hint">{hint}</span>}
  </span>;
}

/** A row whose control is whatever it is given: a button, a value, a badge. */
export function Row({ label, hint, children, stack = false, mono = false }: {
  label: ReactNode;
  hint?: ReactNode;
  children?: ReactNode;
  /** The control goes under the label rather than beside it: a segmented choice, a text area. */
  stack?: boolean;
  /** The label is a name in someone else's spelling: a model's id. */
  mono?: boolean;
}) {
  return <div className={`pref-row${stack ? " stack" : ""}`}><Text label={label} hint={hint} mono={mono} />{children}</div>;
}

/** Whether something works: an icon that carries the state, then a few words. */
export function StateMark({ ok, children }: { ok: boolean; children: ReactNode }) {
  return <span className={`pref-state ${ok ? "ok" : "bad"}`}>{ok ? <CheckIcon /> : <AlertIcon />}{children}</span>;
}

/** A row that is not a setting at all, only something to read: "12,340 videos · 5 languages". */
export function Value({ children, mono = false }: { children: ReactNode; mono?: boolean }) {
  return <span className={`pref-value${mono ? " mono" : ""}`}>{children}</span>;
}

/** The switch. A checkbox underneath, so the whole row toggles it and a test can tick it. */
export function Toggle({ label, hint, checked, disabled, onChange, children }: {
  label: string;
  hint?: ReactNode;
  checked: boolean;
  disabled?: boolean;
  onChange(checked: boolean): void;
  /** Anything that goes before the switch, such as a button that belongs to the same thing. */
  children?: ReactNode;
}) {
  const input = <input
    type="checkbox" role="switch" className="toggle" checked={checked} disabled={disabled}
    aria-label={label} onChange={(event) => onChange(event.target.checked)}
  />;
  /* A label's control is its first labelable descendant, and a button is one — so a row that also
     holds a button cannot be a label, or tapping its text would press the button. */
  if (children) return <div className="pref-row"><Text label={label} hint={hint} />{children}{input}</div>;
  return <label className="pref-row"><Text label={label} hint={hint} />{input}</label>;
}

export function Select<T extends string>({ label, hint, value, options, disabled, onChange, children }: {
  label: string;
  hint?: ReactNode;
  value: T;
  options: { value: T; label: string }[];
  disabled?: boolean;
  onChange(value: T): void;
  /** Something at the row's start that belongs to the same thing, such as a `Listen` button. */
  children?: ReactNode;
}) {
  const select = <select
    className="pref-select" value={value} disabled={disabled} aria-label={label}
    onChange={(event) => onChange(event.target.value as T)}
  >
    {options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
  </select>;
  /* `Toggle`'s reason: a row that holds a button cannot be a label. */
  if (children) return <div className="pref-row split">{children}<Text label={label} hint={hint} />{select}</div>;
  return <label className="pref-row"><Text label={label} hint={hint} />{select}</label>;
}

/** A line of text to type or paste, its label on the left. */
export function TextField({ label, hint, value, placeholder, maxLength, secret = false, mono = false, clash = false, onChange }: {
  label: string;
  hint?: ReactNode;
  value: string;
  placeholder?: string;
  maxLength?: number;
  /** A key: hidden as it is typed, and never offered to a password manager to keep. */
  secret?: boolean;
  /** Something spelled exactly: a key, a model's id, an address. */
  mono?: boolean;
  /** What is typed is taken by something else; a notice beside the field says what. */
  clash?: boolean;
  onChange(value: string): void;
}) {
  return <label className="pref-row">
    <Text label={label} hint={hint} />
    <input
      className={`pref-input${mono ? " mono" : ""}${clash ? " clash" : ""}`} aria-invalid={clash || undefined}
      value={value} placeholder={placeholder} aria-label={label}
      maxLength={maxLength} type={secret ? "password" : "text"} autoComplete={secret ? "new-password" : "off"}
      spellCheck={false} onChange={(event) => onChange(event.target.value)}
    />
  </label>;
}

/**
 * A whole number to type. It is saved on leaving the field or pressing Enter, never digit by digit, and
 * one out of range is marked and says the range instead of being sent. `onTyped` hears every usable
 * number on the way, for a sentence that follows what is typed.
 */
export function NumberField({ label, hint, value, most, onTyped, onSave }: {
  label: string;
  hint?: ReactNode;
  value: number;
  most: number;
  onTyped?(value: number): void;
  onSave(value: number): void;
}) {
  const [typed, setTyped] = useState<string | null>(null);
  const read = (text: string) => /^\d+$/.test(text.trim()) && Number(text) >= 1 && Number(text) <= most ? Number(text) : null;
  const wrong = typed !== null && read(typed) === null;
  const leave = () => {
    const number = typed === null ? null : read(typed);
    if (number === null) return;
    setTyped(null);
    if (number !== value) onSave(number);
  };
  return <label className="pref-row">
    <Text label={label} hint={wrong ? <span className="warn">A whole number from 1 to {most.toLocaleString()}</span> : hint} />
    <input
      className={`pref-input number${wrong ? " clash" : ""}`} type="text" inputMode="numeric" autoComplete="off"
      aria-label={label} aria-invalid={wrong || undefined} value={typed ?? String(value)}
      onChange={(event) => {
        setTyped(event.target.value);
        const number = read(event.target.value);
        if (number !== null) onTyped?.(number);
      }}
      onBlur={leave} onKeyDown={(event) => { if (event.key === "Enter") event.currentTarget.blur(); }}
    />
  </label>;
}

/** A paragraph to write, under its label, with its length against its bound. */
export function TextArea({ label, value, placeholder, limit, onChange }: {
  label: string;
  value: string;
  placeholder?: string;
  limit: number;
  onChange(value: string): void;
}) {
  const over = value.trim().length > limit;
  return <div className="pref-row stack">
    <Text label={label} />
    <textarea
      className="pref-text-area short" aria-label={label} value={value} placeholder={placeholder}
      onChange={(event) => onChange(event.target.value)}
    />
    <span className={`pref-hint pref-count${over ? " warn" : ""}`}>{value.trim().length} / {limit}</span>
  </div>;
}

/** The round play button a voice is chosen by: press to hear it, press again to stop. */
export function Listen({ name, playing, busy, disabled, onPlay }: {
  /** What is heard, for a screen reader: "Hear Kore". */
  name: string;
  playing: boolean;
  busy: boolean;
  disabled?: boolean;
  onPlay(): void;
}) {
  return <button
    type="button" className={`icon-btn listen${busy ? " busy" : ""}`} disabled={disabled}
    aria-label={playing ? `Stop ${name}` : `Hear ${name}`} aria-busy={busy || undefined}
    onClick={(event) => { event.preventDefault(); onPlay(); }}
  >{playing ? <PauseIcon /> : <PlayIcon />}</button>;
}

/** One of several, chosen by tapping it: a voice on its page. `before` is its `Listen` button. */
export function Choice({ label, hint, checked, before, onSelect }: {
  label: string;
  hint?: ReactNode;
  checked: boolean;
  before?: ReactNode;
  onSelect(): void;
}) {
  return <div className="pref-row split">
    {before}
    <button type="button" role="radio" aria-checked={checked} className="pref-open" onClick={onSelect}>
      <Text label={label} hint={hint} />
      {checked && <span className="pref-check"><CheckIcon /></span>}
    </button>
  </div>;
}

/** Two or three choices, side by side; the hint is the chosen one's, so it says what it means. */
export function Segmented<T extends string>({ label, value, options, labelHidden = false, onChange }: {
  label: string;
  value: T;
  options: { value: T; label: string; hint?: string }[];
  /** The choices say what they are on their own — Today, This month — so the label is only read
      out, not shown. */
  labelHidden?: boolean;
  onChange(value: T): void;
}) {
  const chosen = options.find((option) => option.value === value);
  return <div className="pref-row stack">
    {!labelHidden && <Text label={label} hint={chosen?.hint} />}
    <div className="seg" role="radiogroup" aria-label={label}>
      {options.map((option) => <button
        key={option.value} type="button" role="radio" aria-checked={option.value === value}
        className={option.value === value ? "on" : ""} onClick={() => onChange(option.value)}
      >{option.label}</button>)}
    </div>
  </div>;
}

/** A row that leads somewhere: a sub-page of this page, with what is there as its value. `before`
    is a button at the row's start that does something else, such as a `Listen`. */
export function Link({ label, hint, value, mark, before, mono = false, onOpen }: {
  label: string;
  hint?: ReactNode;
  value?: ReactNode;
  /** A `StateMark` in place of a value: whether the thing behind the row works. */
  mark?: ReactNode;
  before?: ReactNode;
  mono?: boolean;
  onOpen(): void;
}) {
  const inside = <>
    <Text label={label} hint={hint} mono={mono} />
    {value !== undefined && <Value>{value}</Value>}
    {mark}
    <span className="chev"><ForwardIcon /></span>
  </>;
  if (before) return <div className="pref-row split">
    {before}
    <button type="button" className="pref-open" onClick={onOpen}>{inside}</button>
  </div>;
  return <button type="button" className="pref-row" onClick={onOpen}>{inside}</button>;
}

/** A file to download from elsewhere. The row is a link, so the browser fetches it, not the app. */
export function Download({ label, hint, value, href }: {
  label: string;
  hint?: ReactNode;
  value?: ReactNode;
  href: string;
}) {
  return <a className="pref-row" href={href} target="_blank" rel="noopener">
    <Text label={label} hint={hint} />
    {value !== undefined && <Value>{value}</Value>}
    <span className="chev"><DownloadIcon /></span>
  </a>;
}

/** A row that opens more rows in place under it, with how many as its value. */
export function More({ label, value, open, onToggle }: {
  label: string;
  value?: ReactNode;
  open: boolean;
  onToggle(): void;
}) {
  return <button type="button" className="pref-row pref-more" aria-expanded={open} onClick={onToggle}>
    <Text label={label} />
    {value !== undefined && <Value>{value}</Value>}
    <span className="chev">{open ? <ChevronIcon /> : <DownIcon />}</span>
  </button>;
}

/** A whole-row button: an action in the accent, or in the warning colour when it destroys. */
export function Action({ children, danger = false, disabled, onClick }: {
  children: ReactNode;
  danger?: boolean;
  disabled?: boolean;
  onClick(): void;
}) {
  return <button type="button" className={`pref-row pref-action${danger ? " danger" : ""}`} disabled={disabled} onClick={onClick}>
    {children}
  </button>;
}

/** The two arrows of an ordered list. Each names what it moves, for a screen reader. */
export function Reorder({ name, first, last, disabled, onMove }: {
  name: string;
  first: boolean;
  last: boolean;
  disabled?: boolean;
  onMove(direction: -1 | 1): void;
}) {
  return <span className="pref-reorder">
    <button type="button" className="icon-btn" aria-label={`Move ${name} up`} disabled={disabled || first}
      onClick={(event) => { event.preventDefault(); onMove(-1); }}><ChevronIcon /></button>
    <button type="button" className="icon-btn" aria-label={`Move ${name} down`} disabled={disabled || last}
      onClick={(event) => { event.preventDefault(); onMove(1); }}><DownIcon /></button>
  </span>;
}

/**
 * A radio group whose options may carry what belongs to them — a name to type, a warning — under
 * the chosen one's label. A drawn dot rather than a check at the end: these are alternatives to pick
 * between, not a list with one marked.
 */
export function Options({ title, label, children }: { title: string; label: string; children: ReactNode }) {
  return <section className="pref-group" aria-label={title}>
    <h4>{title}</h4>
    <div className="pref-card" role="radiogroup" aria-label={label}>{children}</div>
  </section>;
}

export function Option({ label, hint, checked, onChoose, children }: {
  label: string;
  hint?: string;
  checked: boolean;
  onChoose(): void;
  /** Shown while this option is chosen. */
  children?: ReactNode;
}) {
  return <div className={`pref-option${checked ? " on" : ""}`}>
    <button type="button" className="pref-row pref-radio" role="radio" aria-checked={checked} onClick={onChoose}>
      <span className="pref-dot" aria-hidden="true" /><Text label={label} hint={hint} />
    </button>
    {checked && children && <div className="pref-option-body">{children}</div>}
  </div>;
}

/** A field inside an option, its label above it. */
export function OptionField({ label, value, clash = false, onChange }: {
  label: string;
  value: string;
  clash?: boolean;
  onChange(value: string): void;
}) {
  return <label className="pref-field"><span>{label}</span>
    <input
      className={`pref-input${clash ? " clash" : ""}`} aria-invalid={clash || undefined} value={value}
      autoComplete="off" spellCheck={false} onChange={(event) => onChange(event.target.value)}
    />
  </label>;
}

export function Notice({ children }: { children: ReactNode }) {
  return <div className="pref-notice" role="status"><AlertIcon /><span>{children}</span></div>;
}

/** Between what a page sets and what it reports. */
export function Divider({ children }: { children: string }) {
  return <div className="pref-divider" role="separator">{children}</div>;
}

/** A page before its first answer: the shape it will have, never a line of text. */
export function Placeholder({ rows = 3 }: { rows?: number }) {
  return <section className="pref-group" aria-busy="true" aria-label="Loading">
    <div className="pref-card">
      {Array.from({ length: rows }, (_, index) => <div key={index} className="pref-row">
        <span className="pref-text"><span className="pref-skel" /><span className="pref-skel" /></span>
      </div>)}
    </div>
  </section>;
}

/**
 * A page's own sub-pages: Clips ▸ Channels, a provider's page, a vocabulary being edited.
 *
 * The window owns the back button and the title, so a page opens a sub-page by naming it here and
 * renders it when `sub` says so. Leaving the page closes it.
 */
export interface SubPage {
  id: string;
  title: string;
  /** The sub-page this one was opened from, which Back returns to: a vocabulary, from its languages. */
  parent?: SubPage;
}

export const SubPageContext = createContext<{
  sub: SubPage | null;
  open(sub: SubPage): void;
  close(): void;
}>({ sub: null, open: () => undefined, close: () => undefined });

export function useSubPage() {
  return useContext(SubPageContext);
}
