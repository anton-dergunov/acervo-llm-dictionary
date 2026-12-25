/**
 * A panel that explains the word it opens from: the IPA guide's sounds, a character's parts. Under
 * the word on a tablet or desktop; on a phone a sheet over the lower part of the screen, so the word
 * it explains stays in view above it. Chosen by trying the alternatives (docs/features/ipa-guide.md).
 */

import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { CloseIcon } from "./icons";

const PHONE = "(max-width: 720px)";

function usePhone(): boolean {
  const query = () => typeof window.matchMedia === "function" && window.matchMedia(PHONE).matches;
  const [phone, setPhone] = useState(query);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const list = window.matchMedia(PHONE);
    const changed = () => setPhone(list.matches);
    list.addEventListener?.("change", changed);
    return () => list.removeEventListener?.("change", changed);
  }, []);
  return phone;
}

export function WordPanel({ label, heading, opener, className = "", onClose, children }: {
  label: string; heading: ReactNode;
  /** What opened it, by selector: a press there is the opener's to answer, not a press away. */
  opener: string;
  className?: string;
  onClose(): void;
  children: ReactNode;
}) {
  const phone = usePhone();
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    const key = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    const away = (event: PointerEvent) => {
      const target = event.target as Element | null;
      if (!target || panel.current?.contains(target) || target.closest(opener)) return;
      if (!phone) onClose();
    };
    window.addEventListener("keydown", key);
    document.addEventListener("pointerdown", away);
    return () => { window.removeEventListener("keydown", key); document.removeEventListener("pointerdown", away); };
  }, [onClose, opener, phone]);

  const body = <section ref={panel} className={`ipa-panel ${phone ? "sheet" : "pop"}${className}`} role="dialog" aria-label={label}>
    <header className="ipa-head">
      {heading}
      <button type="button" className="icon-btn ipa-close" aria-label="Close" onClick={onClose}><CloseIcon /></button>
    </header>
    {children}
  </section>;

  /* A sheet goes to the document, so nothing the article is inside can clip or move it. */
  return phone ? createPortal(<><div className="ipa-backdrop" onClick={onClose} />{body}</>, document.body) : body;
}
