"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { fill, mark, POS_NAME, POSITIONS, shownGrade, TIP } from "@/lib/format";
import { link } from "@/lib/route";
import type { BoardPlayer, Pos } from "@/lib/types";

/** One floating tooltip for every element with data-tip. Shows on hover, keyboard focus and tap. Escape closes it. */
export function Tooltip() {
  const [tip, setTip] = useState<{ text: string; x: number; y: number; above: boolean } | null>(null);
  useEffect(() => {
    let on: Element | null = null;
    const show = (e: Event) => {
      const el = (e.target as Element).closest?.("[data-tip]") ?? null;
      if (el === on && e.type !== "click") return;
      on?.removeAttribute("aria-describedby");
      on = el;
      if (!el) return setTip(null);
      el.setAttribute("aria-describedby", "tooltip");
      const r = el.getBoundingClientRect();
      const above = r.bottom > window.innerHeight - 140;
      const x = Math.min(Math.max(r.left + r.width / 2, 148), window.innerWidth - 148);
      setTip({ text: el.getAttribute("data-tip")!, x, y: above ? r.top - 8 : r.bottom + 8, above });
    };
    const hide = (e: Event) => {
      if (e instanceof KeyboardEvent && e.key !== "Escape") return;
      on?.removeAttribute("aria-describedby");
      on = null;
      setTip(null);
    };
    const shows = ["mouseover", "focusin", "click"] as const;
    const hides = ["scroll", "keydown", "hashchange"] as const;
    shows.forEach((t) => document.addEventListener(t, show));
    hides.forEach((t) => window.addEventListener(t, hide, { passive: true }));
    return () => {
      shows.forEach((t) => document.removeEventListener(t, show));
      hides.forEach((t) => window.removeEventListener(t, hide));
    };
  }, []);
  return (
    <div
      id="tooltip"
      role="tooltip"
      hidden={!tip}
      className="pointer-events-none fixed z-50 w-max max-w-[280px] whitespace-pre-line rounded-lg bg-ink px-3 py-2 text-left text-[13px] leading-snug font-normal text-bg shadow-lg"
      style={tip ? { left: tip.x, top: tip.y, transform: `translate(-50%, ${tip.above ? "-100%" : "0"})` } : undefined}
    >
      {tip?.text}
    </div>
  );
}

export function Tip({ text, children }: { text: string; children: ReactNode }) {
  return (
    <span tabIndex={0} data-tip={text} className="underline decoration-dotted decoration-from-font underline-offset-4">
      {children}
    </span>
  );
}

export function PosBadge({ pos }: { pos: Pos }) {
  return (
    <span
      title={POS_NAME[pos]}
      className="inline-block w-12 rounded px-1 py-0.5 text-center text-xs font-semibold text-white"
      style={{ background: fill(pos) }}
    >
      {pos}
    </span>
  );
}

const step = (v: number) => (v >= 90 ? 5 : v >= 75 ? 4 : v >= 50 ? 3 : v >= 25 ? 2 : 1);

/** A grade or percentile on the slate ramp. Missing is a dash, never zero. */
export function Score({ value, big }: { value: number | null | undefined; big?: boolean }) {
  if (value == null) return <span className="text-muted" aria-label="Not available">–</span>;
  const s = step(Math.round(value));
  return (
    <span
      className={`inline-block rounded text-center font-semibold ${big ? "min-w-16 px-2 py-1 text-3xl" : "w-9 py-0.5 text-sm"}`}
      style={{ background: `var(--g${s})`, color: s >= 4 ? "var(--g-high)" : "var(--g-low)" }}
    >
      {shownGrade(value)}
    </span>
  );
}

export function Grade({ p }: { p: Pick<BoardPlayer, "grade" | "lo" | "hi"> }) {
  if (p.grade == null) return <Score value={null} />;
  return (
    <span className="inline-flex items-center gap-2">
      <Score value={p.grade} />
      <Range lo={p.lo!} hi={p.hi!} value={p.grade} />
    </span>
  );
}

export function Range({ lo, hi, value, width = 64 }: { lo: number; hi: number; value: number; width?: number }) {
  return (
    <span
      className="relative inline-block h-1.5 rounded-full bg-track"
      style={{ width }}
      role="img"
      aria-label={`Likely range ${Math.round(lo)} to ${Math.round(hi)}`}
      title={`Likely range ${Math.round(lo)} to ${Math.round(hi)}`}
    >
      <span className="absolute inset-y-0 rounded-full" style={{ left: `${lo}%`, right: `${100 - hi}%`, background: "var(--g3)" }} />
      <span className="absolute -top-0.5 h-2.5 w-1 -translate-x-1/2 rounded-sm bg-ink" style={{ left: `${Math.min(99, value)}%` }} />
    </span>
  );
}

export function Confidence({ level }: { level: BoardPlayer["confidence"] }) {
  return (
    <span className={`inline-block rounded border border-line px-1.5 py-0.5 text-xs ${level === "Low" ? "hatched" : level === "High" ? "bg-ink text-bg" : "bg-wash"}`}>
      <span className={level === "Low" ? "bg-card px-0.5" : ""}>{level}</span>
    </span>
  );
}

/** A horizontal bar from 0 to 100 with its number. */
export function Bar({ value, color, target }: { value: number | null | undefined; color: string; target?: number }) {
  return (
    <span className="flex items-center gap-2">
      <span className="relative h-2.5 flex-1 rounded-r bg-track">
        {value != null && <span className="absolute inset-y-0 left-0 rounded-r" style={{ width: `${value}%`, background: color }} />}
        {target != null && (
          <span title={`Target ${target}`} className="absolute -inset-y-1 w-0.5 bg-ink" style={{ left: `${target}%` }} />
        )}
      </span>
      <span className="w-7 text-right text-sm font-semibold">{value == null ? "–" : Math.min(99, Math.round(value))}</span>
    </span>
  );
}

export function PlayerLink({ p }: { p: Pick<BoardPlayer, "id" | "name"> }) {
  return (
    <a href={link("player", p.id)} className="font-semibold hover:underline">
      {p.name}
    </a>
  );
}

export function Page({ title, intro, children, aside }: { title: string; intro?: ReactNode; children: ReactNode; aside?: ReactNode }) {
  return (
    <>
      <header className="mb-4 flex sm:mb-6 flex-wrap items-end justify-between gap-4">
        <div className="max-w-2xl">
          <h1 className="text-3xl leading-tight font-bold">{title}</h1>
          {intro && <p className="mt-1 text-muted">{intro}</p>}
        </div>
        {aside}
      </header>
      {children}
    </>
  );
}

export function Card({ title, note, children, className = "" }: { title?: ReactNode; note?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-lg border border-line bg-card p-4 sm:p-5 ${className}`}>
      {title && <h2 className="text-lg leading-snug font-semibold">{title}</h2>}
      {note && <p className="mt-0.5 text-sm text-muted">{note}</p>}
      <div className={title ? "mt-4" : ""}>{children}</div>
    </section>
  );
}

export const field = "h-11 rounded-lg border border-line bg-card px-3 text-base sm:text-sm";
export const button = "min-h-11 rounded-lg border border-line bg-card px-4 text-sm font-medium hover:bg-wash disabled:opacity-50";

export function Select({ label, value, onChange, options }: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: (string | [value: string, label: string])[];
}) {
  return (
    <label className="grid min-w-0 gap-1 text-xs text-muted">
      {label}
      <select className={`${field} w-full min-w-0 text-ink`} value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((o) => {
          const [v, l] = Array.isArray(o) ? o : [o, o];
          return <option key={v} value={v}>{l}</option>;
        })}
      </select>
    </label>
  );
}

/** Position chips. `all` adds an "All" chip whose value is null. */
export function PosPicker({ value, onChange, all }: { value: Pos | null; onChange: (p: Pos | null) => void; all?: boolean }) {
  return (
    <div role="group" aria-label="Position" className="flex flex-wrap gap-1.5">
      {[...(all ? [null] : []), ...POSITIONS].map((p) => {
        const on = p === value;
        return (
          <button
            key={p ?? "all"}
            type="button"
            aria-pressed={on}
            title={p ? POS_NAME[p] : "All positions"}
            onClick={() => onChange(p)}
            className="flex h-11 min-w-11 items-center justify-center gap-1.5 rounded-lg border px-3 text-sm font-semibold sm:h-9"
            style={on ? { background: p ? fill(p) : "var(--ink)", borderColor: "transparent", color: p ? "#fff" : "var(--bg)" } : { borderColor: "var(--line)", background: "var(--card)" }}
          >
            {p && !on && <span className="size-2 rounded-full" style={{ background: mark(p) }} />}
            {p ?? "All"}
          </button>
        );
      })}
    </div>
  );
}

export function Loading({ what = "data" }: { what?: string }) {
  return (
    <div role="status" className="space-y-3">
      <p className="text-muted">Loading {what}…</p>
      {[0, 1, 2, 3, 4, 5].map((i) => <div key={i} className="h-11 animate-pulse rounded-lg bg-wash" />)}
    </div>
  );
}

export function Problem({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="rounded-lg border border-line bg-card p-5">
      <p>{children}</p>
      <button type="button" className={`${button} mt-3`} onClick={() => window.location.reload()}>Reload the page</button>
    </div>
  );
}

export function LowConfidence({ p }: { p: Pick<BoardPlayer, "confidence" | "coverage"> }) {
  return <Tip text={TIP.confidence}>{Math.round(p.coverage * 100)}% of the data</Tip>;
}

/** Width of an element, so SVG charts are drawn at their real size. */
export function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    ro.observe(ref.current!);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}
