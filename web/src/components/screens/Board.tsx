"use client";

import { useMemo, useState } from "react";
import { useSaved, useStore } from "@/lib/data";
import type { BoardPlayer, Pos } from "@/lib/types";
import { COLUMNS as C, ColumnPicker, PlayerTable } from "../PlayerTable";
import { button, Page, PosPicker, Select } from "../ui";

const BASE = [C.rank, C.player, C.pos, C.grade, C.archetype, C.confidence, C.edp];
const EXTRA = [C.gap, C.posRank, C.size, C.board, C.coverage, C.change, C.status];
const ANY = "Any";

export function Board() {
  const { players, meta } = useStore();
  const [year, setYear] = useState(String(meta.draft_year));
  const [pos, setPos] = useState<Pos | null>(null);
  const [archetype, setArchetype] = useState(ANY);
  const [school, setSchool] = useState(ANY);
  const [confidence, setConfidence] = useState(ANY);
  const [pure, setPure] = useState(false);
  const [open, setOpen] = useState(false);
  const [extra, setExtra] = useSaved<string[]>("columns", []);

  const classes = useMemo(() => [...new Set(players.map((p) => p.draft_year))], [players]);
  const inClass = players.filter((p) => String(p.draft_year) === year);
  const schools = [...new Set(inClass.map((p) => p.school))].sort();
  let rows: BoardPlayer[] = inClass.filter(
    (p) =>
      (!pos || p.pos === pos) &&
      (archetype === ANY || p.archetype?.includes(archetype)) &&
      (school === ANY || p.school === school) &&
      (confidence === ANY || p.confidence === confidence),
  );
  if (pure) {
    const order = [...inClass].sort((a, b) => (b.grade ?? -1) - (a.grade ?? -1));
    const at = new Map(order.map((p, i) => [p.id, i + 1]));
    rows = rows.map((p) => ({ ...p, rank: p.grade === null ? null : at.get(p.id)! }));
  }
  const active = [pos, archetype !== ANY, school !== ANY, confidence !== ANY, pure].filter(Boolean).length;
  const filtered = pos || archetype !== ANY || school !== ANY || confidence !== ANY;
  const clear = () => (setPos(null), setArchetype(ANY), setSchool(ANY), setConfidence(ANY));

  return (
    <Page
      title={`${year} big board`}
      intro={
        pure
          ? "Ranked on grade alone, so a safety and a quarterback with the same grade are level."
          : "Ranked on grade and how much the position is worth, with less faith in grades that rest on thin data. Kickers and punters are placed by their chance of being drafted."
      }
      aside={
        <div className="flex w-full justify-between gap-3 md:w-auto">
          <div role="group" aria-label="Draft class" className="flex rounded-lg border border-line bg-card p-1">
            {classes.map((y) => (
              <button key={y} type="button" aria-pressed={String(y) === year} onClick={() => (setYear(String(y)), clear())} className="h-9 rounded px-3 text-sm font-medium aria-pressed:bg-ink aria-pressed:text-bg">
                {y}
              </button>
            ))}
          </div>
          {/* On phones the filters fold away so the players come first. */}
          <button type="button" aria-expanded={open} aria-controls="board-filters" onClick={() => setOpen(!open)} className={`${button} md:hidden`}>
            Filters{active > 0 && ` (${active})`} <span aria-hidden>{open ? "−" : "+"}</span>
          </button>
        </div>
      }
    >
      <div id="board-filters" className={`${open ? "" : "hidden"} mb-4 space-y-3 md:block`}>
        <PosPicker all value={pos} onChange={(p) => (setPos(p), setArchetype(ANY))} />
        <div className="grid grid-cols-2 items-end gap-3 sm:flex sm:flex-wrap">
          <Select
            label="Archetype"
            value={archetype}
            onChange={setArchetype}
            options={[ANY, ...(pos ? Object.keys(meta.archetypes[pos]) : Object.values(meta.archetypes).flatMap((a) => Object.keys(a)))]}
          />
          <Select label="School" value={school} onChange={setSchool} options={[ANY, ...schools]} />
          <Select label="Confidence" value={confidence} onChange={setConfidence} options={[ANY, "High", "Medium", "Low"]} />
          <label className="flex h-11 items-center gap-2 text-sm">
            <input type="checkbox" className="size-4" checked={pure} onChange={(e) => setPure(e.target.checked)} />
            Rank on grade alone
          </label>
          <div className="hidden flex-1 md:block" />
          {filtered && <button type="button" className={button} onClick={clear}>Clear filters</button>}
          <ColumnPicker options={EXTRA} value={extra} onChange={setExtra} />
        </div>
      </div>
      <PlayerTable key={`${year}${pure}`} players={rows} columns={[...BASE, ...EXTRA.filter((c) => extra.includes(c.id))]} tiers={!pure && !filtered} />
    </Page>
  );
}
