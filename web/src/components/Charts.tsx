"use client";

import { useState } from "react";
import { mark } from "@/lib/format";
import { link } from "@/lib/route";
import type { Pos } from "@/lib/types";
import { useWidth } from "./ui";

export interface Dot {
  id: string;
  name: string;
  pos: Pos;
  x: number;
  y: number;
}

/** Scatter of two measures. The nearest dot to the pointer is named; every dot is a link. */
export function Scatter({ dots, xLabel, yLabel, x, y, flipY, diagonal, named = 6, showPos }: {
  dots: Dot[];
  xLabel: string;
  yLabel: string;
  x: [number, number];
  y: [number, number];
  /** Low values at the top, for ranks. */
  flipY?: boolean;
  /** Label at the end of a line of equal values. */
  diagonal?: string;
  named?: number;
  showPos?: boolean;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [near, setNear] = useState<Dot | null>(null);
  const h = Math.min(460, Math.max(300, width * 0.6));
  const m = { l: 44, r: 16, t: 14, b: 42 };
  const px = (v: number) => m.l + ((v - x[0]) / (x[1] - x[0])) * (width - m.l - m.r);
  const py = (v: number) => {
    const f = (v - y[0]) / (y[1] - y[0]);
    return m.t + (flipY ? f : 1 - f) * (h - m.t - m.b);
  };
  const ticks = ([a, b]: [number, number]) => [0, 1, 2, 3, 4].map((i) => Math.round(a + ((b - a) * i) / 4));

  // Name the first few dots, skipping any whose label would land on another label or dot.
  const placed: { x: number; y: number; w: number }[] = [];
  const labels = dots.slice(0, named * 3).flatMap((d) => {
    const w = d.name.length * 6.6;
    const left = px(d.x) + 8 + w > width - m.r;
    const box = { x: left ? px(d.x) - 8 - w : px(d.x) + 8, y: py(d.y), w };
    const covers = dots.some((o) => o !== d && Math.abs(py(o.y) - box.y) < 10 && px(o.x) > box.x - 5 && px(o.x) < box.x + w + 5);
    if (covers || placed.length >= (width < 500 ? 4 : named) || placed.some((o) => Math.abs(o.y - box.y) < 14 && box.x < o.x + o.w + 6 && o.x < box.x + box.w + 6)) return [];
    placed.push(box);
    return [{ d, left }];
  });

  return (
    <div ref={ref} className="relative">
      {width > 0 && (
        <svg
          width={width}
          height={h}
          role="group"
          aria-label={`${yLabel} against ${xLabel}`}
          onPointerMove={(e) => {
            const r = e.currentTarget.getBoundingClientRect();
            const [cx, cy] = [e.clientX - r.left, e.clientY - r.top];
            let best: Dot | null = null;
            let dist = 28 ** 2;
            for (const d of dots) {
              const q = (px(d.x) - cx) ** 2 + (py(d.y) - cy) ** 2;
              if (q < dist) [best, dist] = [d, q];
            }
            setNear(best);
          }}
          onPointerLeave={() => setNear(null)}
          onClick={() => near && (window.location.hash = link("player", near.id))}
          className={near ? "cursor-pointer" : ""}
        >
          {ticks(y).map((t) => (
            <g key={`y${t}`}>
              <line x1={m.l} x2={width - m.r} y1={py(t)} y2={py(t)} stroke="var(--line)" />
              <text x={m.l - 8} y={py(t) + 4} textAnchor="end" fontSize="12" fill="var(--muted)">{t}</text>
            </g>
          ))}
          {ticks(x).map((t) => <text key={`x${t}`} x={px(t)} y={h - m.b + 18} textAnchor="middle" fontSize="12" fill="var(--muted)">{t}</text>)}
          <text x={m.l + (width - m.l - m.r) / 2} y={h - 4} textAnchor="middle" fontSize="12" fill="var(--ink)">{xLabel}</text>
          {diagonal && (
            <>
              <line x1={px(x[0])} y1={py(y[0])} x2={px(x[1])} y2={py(y[1])} stroke="var(--muted)" strokeWidth="1.5" strokeDasharray="6 4" />
            </>
          )}
          {dots.map((d) => (
            <a key={d.id} href={link("player", d.id)} aria-label={`${d.name}, ${d.pos}: ${xLabel} ${Math.round(d.x)}, ${yLabel} ${Math.round(d.y)}`} onFocus={() => setNear(d)} onBlur={() => setNear(null)}>
              <circle cx={px(d.x)} cy={py(d.y)} r={near?.id === d.id ? 7 : 5} fill={mark(d.pos)} stroke="var(--card)" strokeWidth="1.5" />
            </a>
          ))}
          {labels.map(({ d, left }) => (
            <text key={d.id} x={px(d.x) + (left ? -9 : 9)} y={py(d.y) + 4} textAnchor={left ? "end" : "start"} fontSize="12" fill="var(--ink)" className="pointer-events-none" stroke="var(--card)" strokeWidth="3" paintOrder="stroke">
              {d.name}
            </text>
          ))}
        </svg>
      )}
      <p className="absolute top-0 left-0 -translate-y-full text-xs">{yLabel}</p>
      {near && (
        <div
          className="pointer-events-none absolute z-10 rounded-lg bg-ink px-3 py-2 text-[13px] leading-snug whitespace-nowrap text-bg"
          style={{ left: Math.min(Math.max(px(near.x), 90), width - 90), top: py(near.y) + (py(near.y) > h / 2 ? -12 : 12), transform: `translate(-50%, ${py(near.y) > h / 2 ? "-100%" : "0"})` }}
        >
          <b>{near.name}</b>{showPos && `, ${near.pos}`}
          <br />{xLabel}: {Math.round(near.x)}
          <br />{yLabel}: {Math.round(near.y)}
        </div>
      )}
      {diagonal && <p className="mt-2 text-xs text-muted">{diagonal}</p>}
    </div>
  );
}

export function Trend({ points, pos }: { points: { season: number; grade: number }[]; pos: Pos }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const h = 170;
  const m = { l: 32, r: 36, t: 16, b: 26 };
  const n = points.length;
  const px = (i: number) => m.l + 12 + (n === 1 ? 0.5 : i / (n - 1)) * (width - m.l - m.r - 24);
  const py = (v: number) => m.t + (1 - v / 100) * (h - m.t - m.b);
  return (
    <div ref={ref}>
      {width > 0 && (
        <svg width={width} height={h} role="img" aria-label={points.map((p) => `${p.season}: ${Math.round(p.grade)}`).join(", ")}>
          {[0, 50, 100].map((t) => (
            <g key={t}>
              <line x1={m.l} x2={width - m.r} y1={py(t)} y2={py(t)} stroke="var(--line)" />
              <text x={m.l - 8} y={py(t) + 4} textAnchor="end" fontSize="12" fill="var(--muted)">{t}</text>
            </g>
          ))}
          <polyline points={points.map((p, i) => `${px(i)},${py(p.grade)}`).join(" ")} fill="none" stroke={mark(pos)} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
          {points.map((p, i) => (
            <g key={p.season}>
              <circle cx={px(i)} cy={py(p.grade)} r="5" fill={mark(pos)} stroke="var(--card)" strokeWidth="2" />
              <text x={px(i)} y={p.grade > 85 ? py(p.grade) + 20 : py(p.grade) - 10} textAnchor="middle" fontSize="13" fontWeight="600" fill="var(--ink)">{Math.min(99, Math.round(p.grade))}</text>
              <text x={px(i)} y={h - 6} textAnchor="middle" fontSize="12" fill="var(--muted)">{p.season}</text>
            </g>
          ))}
        </svg>
      )}
    </div>
  );
}

/** Two players of the same position on the same axes. The second line is dashed so color is not the only cue. */
export function Radar({ axes, a, b, pos }: { axes: string[]; a: { name: string; values: number[] }; b: { name: string; values: number[] }; pos: Pos }) {
  const R = 110;
  const [cx, cy] = [230, 160];
  const at = (i: number, r: number) => {
    const t = (2 * Math.PI * i) / axes.length - Math.PI / 2;
    return [cx + r * Math.cos(t), cy + r * Math.sin(t)];
  };
  const shape = (v: number[]) => v.map((x, i) => at(i, (R * x) / 100).join(",")).join(" ");
  return (
    <div>
      <svg viewBox="0 0 460 320" className="mx-auto w-full max-w-xl" role="img" aria-label={`${a.name} and ${b.name}: ${axes.map((x, i) => `${x} ${a.values[i]} and ${b.values[i]}`).join("; ")}`}>
        {[25, 50, 75, 100].map((r) => <polygon key={r} points={axes.map((_, i) => at(i, (R * r) / 100).join(",")).join(" ")} fill="none" stroke="var(--line)" />)}
        {axes.map((label, i) => {
          const [x, y] = at(i, R + 14);
          const words = label.split(" ");
          const half = Math.ceil(words.length / 2);
          const lines = label.length > 16 ? [words.slice(0, half).join(" "), words.slice(half).join(" ")] : [label];
          return (
            <text key={label} x={x} y={y + 4 - (lines.length - 1) * 6} textAnchor={x > cx + 8 ? "start" : x < cx - 8 ? "end" : "middle"} fontSize="11" fill="var(--muted)">
              {lines.map((l, k) => <tspan key={l} x={x} dy={k ? 12 : 0}>{l}</tspan>)}
            </text>
          );
        })}
        <polygon points={shape(a.values)} fill={mark(pos)} fillOpacity="0.15" stroke={mark(pos)} strokeWidth="2" strokeLinejoin="round" />
        <polygon points={shape(b.values)} fill="none" stroke="var(--ink)" strokeWidth="2" strokeDasharray="5 4" strokeLinejoin="round" />
      </svg>
      <p className="flex flex-wrap justify-center gap-x-6 text-sm">
        <span className="inline-flex items-center gap-2"><svg width="24" height="4" aria-hidden><line x2="24" y1="2" y2="2" stroke={mark(pos)} strokeWidth="2" /></svg>{a.name}</span>
        <span className="inline-flex items-center gap-2"><svg width="24" height="4" aria-hidden><line x2="24" y1="2" y2="2" stroke="var(--ink)" strokeWidth="2" strokeDasharray="5 4" /></svg>{b.name}</span>
      </p>
    </div>
  );
}
