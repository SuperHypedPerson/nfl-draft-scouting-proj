"use client";

import { useState } from "react";
import { useStore } from "@/lib/data";
import type { Pos } from "@/lib/types";
import { COLUMNS as C, PlayerTable } from "../PlayerTable";
import { Page, PosPicker } from "../ui";

export function Future() {
  const { players, meta } = useStore();
  const years = [meta.draft_year + 1, meta.draft_year + 2];
  const [view, setView] = useState<number | "rising">(years[0]);
  const [pos, setPos] = useState<Pos | null>(null);
  const future = players.filter((p) => p.draft_year > meta.draft_year && (!pos || p.pos === pos));
  const rows = view === "rising" ? future.filter((p) => (p.change ?? 0) >= 10) : future.filter((p) => p.draft_year === view);
  return (
    <Page
      title="Future classes"
      intro={
        view === "rising"
          ? "Young players whose grade jumped at least ten points from last season to this one."
          : "Projections, not grades. They blend play so far with recruiting rank and typical growth, so the ranges are wide."
      }
    >
      <div className="mb-4 space-y-3">
        <div role="group" aria-label="Class" className="inline-flex rounded-lg border border-line bg-card p-1">
          {[...years, "rising" as const].map((v) => (
            <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)} className="h-9 rounded px-3 text-sm font-medium aria-pressed:bg-ink aria-pressed:text-bg">
              {v === "rising" ? "Breakout watch" : v}
            </button>
          ))}
        </div>
        <PosPicker all value={pos} onChange={setPos} />
      </div>
      <PlayerTable
        key={String(view)}
        players={rows}
        sort={view === "rising" ? "change" : "rank"}
        columns={view === "rising" ? [C.player, C.pos, C.change, C.grade, C.archetype, C.size, { ...C.rank, label: "Class rank" }] : [C.rank, C.player, C.pos, C.grade, C.archetype, C.change, C.size]}
        tiers={view !== "rising" && !pos}
        empty="No one fits yet."
      />
      <p className="mt-3 text-sm text-muted">The class of {years[1] + 1} is still in high school, so it starts next season. Draft years assume each player leaves as soon as he can.</p>
    </Page>
  );
}
