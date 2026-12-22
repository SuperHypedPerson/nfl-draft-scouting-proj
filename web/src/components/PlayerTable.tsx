"use client";

import { Fragment, useState, type ReactNode } from "react";
import { useStore } from "@/lib/data";
import { gapText, ordinal, pct, rankText, signed, size, TIP } from "@/lib/format";
import type { BoardPlayer } from "@/lib/types";
import { button, Confidence, Grade, PlayerLink, PosBadge, Score } from "./ui";

export interface Column {
  id: string;
  label: string;
  tip?: string;
  /** Sort key. Missing values always sort last. */
  sort: (p: BoardPlayer) => number | string | null | undefined;
  cell: (p: BoardPlayer) => ReactNode;
  /** Lowest first on the first click, for ranks and names. */
  up?: boolean;
  wide?: boolean;
}

const dash = <span className="text-muted">–</span>;

export const COLUMNS = {
  rank: { id: "rank", label: "Rank", tip: TIP.board, up: true, sort: (p) => p.rank, cell: (p) => <span className="font-semibold">{rankText(p.rank)}</span> },
  player: {
    id: "player", label: "Player", up: true, wide: true, sort: (p) => p.name,
    cell: (p) => (
      <span className="block leading-tight">
        <PlayerLink p={p} />
        <span className="block text-xs text-muted">{p.school}</span>
      </span>
    ),
  },
  pos: { id: "pos", label: "Position", up: true, sort: (p) => p.pos, cell: (p) => <PosBadge pos={p.pos} /> },
  grade: { id: "grade", label: "Grade", tip: TIP.grade, sort: (p) => p.grade, cell: (p) => <Grade p={p} /> },
  archetype: { id: "archetype", label: "Archetype", tip: TIP.archetype, up: true, wide: true, sort: (p) => p.archetype?.[0], cell: (p) => p.archetype?.join(" / ") ?? <span className="text-muted">No clear fit</span> },
  confidence: { id: "confidence", label: "Confidence", tip: TIP.confidence, sort: (p) => p.coverage, cell: (p) => <Confidence level={p.confidence} /> },
  edp: { id: "edp", label: "Mock pick", tip: TIP.edp, up: true, sort: (p) => p.edp, cell: (p) => (p.edp ? Math.round(p.edp) : dash) },
  gap: { id: "gap", label: "Against mocks", tip: TIP.gap, sort: (p) => p.gap, cell: (p) => (gapText(p)) },
  posRank: { id: "posRank", label: "Position rank", up: true, sort: (p) => p.pos_rank, cell: (p) => (p.pos_rank ? ordinal(p.pos_rank) : dash) },
  board: { id: "board", label: "Board value", tip: TIP.board, sort: (p) => p.board, cell: (p) => p.board?.toFixed(1) ?? dash },
  size: { id: "size", label: "Size", sort: (p) => p.weight_lb, cell: (p) => size(p) },
  coverage: { id: "coverage", label: "Data", tip: TIP.coverage, sort: (p) => p.coverage, cell: (p) => `${Math.round(100 * p.coverage)}%` },
  change: { id: "change", label: "Change", tip: TIP.change, sort: (p) => p.change, cell: (p) => (p.change == null ? dash : signed(p.change)) },
  draftChance: { id: "draftChance", label: "Draft chance", tip: TIP.draftChance, sort: (p) => p.draft_chance, cell: (p) => (p.draft_chance == null ? dash : pct(p.draft_chance)) },
  nflChance: { id: "nflChance", label: "NFL chance", tip: TIP.nflChance, sort: (p) => p.nfl_chance, cell: (p) => (p.nfl_chance == null ? dash : pct(p.nfl_chance)) },
  status: { id: "status", label: "Status", up: true, sort: (p) => p.status, cell: (p) => p.status },
} satisfies Record<string, Column>;

export function metricColumn(id: string, label: string, tip: string): Column {
  return { id: `m:${id}`, label, tip: `${tip}\n${TIP.percentile}`, sort: (p) => p.pcts[id], cell: (p) => <Score value={p.pcts[id]} /> };
}

const PAGE = 60;

export function PlayerTable({ players, columns, sort: first = "rank", tiers, empty = "No players match these filters." }: {
  players: BoardPlayer[];
  columns: Column[];
  sort?: string;
  /** Draw a line where a new tier starts, while sorted by rank. */
  tiers?: boolean;
  empty?: string;
}) {
  const [sort, setSort] = useState<{ id: string; down: boolean } | null>(null);
  const [shown, setShown] = useState(PAGE);
  const by = columns.find((c) => c.id === (sort?.id ?? first)) ?? columns[0];
  const down = sort ? sort.down : !by.up;

  const rows = [...players].sort((a, b) => {
    const [x, y] = [by.sort(a), by.sort(b)];
    if (x == null || y == null) return x == null ? (y == null ? 0 : 1) : -1;
    return (x < y ? -1 : x > y ? 1 : 0) * (down ? -1 : 1);
  });
  if (!rows.length) return <p className="rounded-lg border border-line bg-card p-6 text-muted">{empty}</p>;
  const withTiers = tiers && by.id === "rank" && !down;
  const visible = rows.slice(0, shown);

  return (
    <>
      <div className="hidden overflow-x-auto rounded-lg border border-line bg-card md:block">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="border-b border-line text-left">
              {columns.map((c) => (
                <th key={c.id} scope="col" aria-sort={c === by ? (down ? "descending" : "ascending") : "none"} className="p-0 font-medium">
                  <button
                    type="button"
                    data-tip={c.tip}
                    onClick={() => setSort({ id: c.id, down: c === by ? !down : !c.up })}
                    className={`flex min-h-11 w-full items-center gap-1 px-3 py-1.5 text-left leading-tight ${c === by ? "text-ink" : "text-muted hover:text-ink"} ${c.wide ? "" : "min-w-14"}`}
                  >
                    <span className={c.tip ? "underline decoration-dotted decoration-from-font underline-offset-4" : ""}>{c.label}</span>
                    <span aria-hidden className={c === by ? "" : "invisible"}>{down ? "↓" : "↑"}</span>
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map((p, i) => (
              <Fragment key={p.id}>
                {withTiers && (i === 0 || p.tier !== visible[i - 1].tier) && p.tier && (
                  <tr>
                    <td colSpan={columns.length} className="border-b border-line bg-wash px-3 py-1 text-xs font-semibold text-muted">
                      Tier {p.tier}
                    </td>
                  </tr>
                )}
                <tr className="h-11 border-b border-line last:border-0 hover:bg-wash">
                  {columns.map((c) => <td key={c.id} className={`px-3 py-1 ${c.wide ? "min-w-40" : "whitespace-nowrap"}`}>{c.cell(p)}</td>)}
                </tr>
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>

      <div className="md:hidden">
        <label className="mb-3 flex items-center gap-2 text-sm text-muted">
          <span className="whitespace-nowrap">Sort by</span>
          <select className="h-11 min-w-0 flex-1 rounded-lg border border-line bg-card px-3 text-base text-ink" value={by.id} onChange={(e) => setSort({ id: e.target.value, down: !columns.find((c) => c.id === e.target.value)!.up })}>
            {columns.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
          </select>
        </label>
        <ul className="space-y-2">
          {visible.map((p) => <PlayerCard key={p.id} p={p} extra={columns.filter((c) => c.id.startsWith("m:")).slice(0, 4)} />)}
        </ul>
      </div>

      {rows.length > shown && (
        <button type="button" className={`${button} mt-3 w-full`} onClick={() => setShown(shown + PAGE * 2)}>
          Show more ({rows.length - shown} left)
        </button>
      )}
    </>
  );
}

function PlayerCard({ p, extra }: { p: BoardPlayer; extra: Column[] }) {
  return (
    <li className="rounded-lg border border-line bg-card p-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <span className="mr-2 font-semibold">{rankText(p.rank)}</span>
          <PlayerLink p={p} />
          <p className="mt-1 flex flex-wrap items-center gap-x-2 text-sm text-muted">
            <PosBadge pos={p.pos} /> {p.school}
          </p>
        </div>
        <Score value={p.grade} />
      </div>
      <dl className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
        <div className="col-span-2">{p.archetype?.join(" / ") ?? "No clear archetype"}</div>
        <div className="text-muted">{size(p)}</div>
        <div className="text-right text-muted">{p.edp ? `Mock pick ${Math.round(p.edp)}` : p.draft_chance != null ? `${pct(p.draft_chance)} draft chance` : "Not in mocks"}</div>
        {extra.map((c) => (
          <div key={c.id} className="flex items-center justify-between gap-2"><dt className="text-xs text-muted">{c.label}</dt><dd>{c.cell(p)}</dd></div>
        ))}
      </dl>
    </li>
  );
}

/** Extra columns the reader can switch on. */
export function ColumnPicker({ options, value, onChange }: { options: Column[]; value: string[]; onChange: (ids: string[]) => void }) {
  return (
    <details className="relative hidden md:block">
      <summary className={`${button} flex list-none items-center`}>Columns</summary>
      <div className="absolute right-0 z-20 mt-1 w-56 rounded-lg border border-line bg-card p-2 shadow-lg">
        {options.map((c) => (
          <label key={c.id} className="flex min-h-9 items-center gap-2 rounded px-2 text-sm hover:bg-wash">
            <input type="checkbox" checked={value.includes(c.id)} onChange={(e) => onChange(e.target.checked ? [...value, c.id] : value.filter((x) => x !== c.id))} />
            {c.label}
          </label>
        ))}
      </div>
    </details>
  );
}

export function PlayerSearch({ onPick, label = "Find a player", exclude = [] }: { onPick: (p: BoardPlayer) => void; label?: string; exclude?: string[] }) {
  const { players } = useStore();
  const [q, setQ] = useState("");
  const [at, setAt] = useState(0);
  const words = q.trim().toLowerCase();
  const hits = words.length < 2 ? [] : players.filter((p) => !exclude.includes(p.id) && `${p.name} ${p.school}`.toLowerCase().includes(words)).slice(0, 8);
  const pick = (p: BoardPlayer) => {
    setQ("");
    onPick(p);
  };
  return (
    <div className="relative">
      <input
        role="combobox"
        aria-label={label}
        aria-expanded={hits.length > 0}
        aria-controls="player-hits"
        aria-activedescendant={hits[at] ? `hit-${hits[at].id}` : undefined}
        autoComplete="off"
        placeholder={label}
        value={q}
        onChange={(e) => (setQ(e.target.value), setAt(0))}
        onBlur={() => setTimeout(() => setQ(""), 150)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            setAt(Math.max(0, Math.min(hits.length - 1, at + (e.key === "ArrowDown" ? 1 : -1))));
          } else if (e.key === "Enter" && hits[at]) pick(hits[at]);
          else if (e.key === "Escape") setQ("");
        }}
        className="h-11 w-full rounded-lg border border-line bg-card px-3 text-base sm:text-sm"
      />
      {words.length >= 2 && (
        <ul id="player-hits" role="listbox" className="absolute z-30 mt-1 w-full min-w-72 rounded-lg border border-line bg-card p-1 shadow-lg">
          {hits.map((p, i) => (
            <li key={p.id} id={`hit-${p.id}`} role="option" aria-selected={i === at} onMouseDown={() => pick(p)} className={`flex min-h-11 cursor-pointer items-center gap-2 rounded px-2 text-sm ${i === at ? "bg-wash" : ""}`}>
              <PosBadge pos={p.pos} />
              <span className="min-w-0 leading-tight">{p.name}<span className="block text-xs text-muted">{p.school}, {p.draft_year}</span></span>
            </li>
          ))}
          {!hits.length && <li className="p-2 text-sm text-muted">No player by that name.</li>}
        </ul>
      )}
    </div>
  );
}
