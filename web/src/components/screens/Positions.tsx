"use client";

import { useState } from "react";
import { useStore } from "@/lib/data";
import { fill, isSpecialist, mark, peers, POS_NAME, POSITIONS, TIP } from "@/lib/format";
import { link } from "@/lib/route";
import type { Pos } from "@/lib/types";
import { Scatter } from "../Charts";
import { COLUMNS as C, metricColumn, PlayerTable } from "../PlayerTable";
import { Card, Page, PlayerLink, PosPicker, Score, Select, Tip } from "../ui";

const BANDS: [label: string, from: number][] = [["90 and up", 90], ["75 to 89", 75], ["50 to 74", 50]];

export function Positions() {
  const { current, meta } = useStore();
  const groups = POSITIONS.map((pos) => {
    const ps = current.filter((p) => p.pos === pos && p.grade != null).sort((a, b) => a.pos_rank! - b.pos_rank!);
    return { pos, ps, counts: BANDS.map(([, from], i) => ps.filter((p) => p.grade! >= from && (i === 0 || p.grade! < BANDS[i - 1][1])).length) };
  });
  const most = Math.max(...groups.map((g) => g.counts.reduce((a, b) => a + b, 0)));
  return (
    <Page title="Position rankings" intro={`Each position has its own measures, weights and archetypes. The bars show how deep the ${meta.draft_year} class is.`}>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {groups.map(({ pos, ps, counts }) => (
          <section key={pos} className="overflow-hidden rounded-lg border border-line bg-card">
            <a href={link("position", pos)} className="flex min-h-12 items-center justify-between px-4 text-white" style={{ background: fill(pos) }}>
              <h2 className="text-lg font-semibold">{POS_NAME[pos]}</h2>
              <span aria-hidden>→</span>
            </a>
            <div className="p-4">
              <ol className="space-y-1.5">
                {ps.slice(0, 4).map((p) => (
                  <li key={p.id} className="flex items-center justify-between gap-2">
                    <span className="min-w-0 truncate"><PlayerLink p={p} /> <span className="text-sm text-muted">{p.school}</span></span>
                    <Score value={p.grade} />
                  </li>
                ))}
              </ol>
              <div className="mt-4 flex h-3 gap-0.5" role="img" aria-label={BANDS.map(([l], i) => `${counts[i]} graded ${l}`).join(", ")}>
                {counts.map((n, i) => n > 0 && <span key={i} className="first:rounded-l last:rounded-r" style={{ width: `${(100 * n) / most}%`, background: `var(--g${5 - i})` }} />)}
              </div>
              <p className="mt-1.5 text-xs text-muted">{BANDS.map(([l], i) => `${counts[i]} at ${l}`).join(", ")}</p>
            </div>
          </section>
        ))}
      </div>
    </Page>
  );
}

export function Position({ pos }: { pos: Pos }) {
  const { players, meta } = useStore();
  const [year, setYear] = useState(String(meta.draft_year));
  const metrics = meta.positions[pos] ?? [];
  const usable = metrics.filter((m) => m.kind === "direct" || m.kind === "proxy").sort((a, b) => b.w - a.w);
  const spread = usable.filter((m) => m.group !== "honors"); // yes or no, so it has nothing to plot
  const [x, setX] = useState(spread[0]?.id);
  const [y, setY] = useState(spread[1]?.id);
  if (!POSITIONS.includes(pos)) return <p>There is no position by that name. <a className="underline" href={link("positions")}>See all positions</a></p>;

  const record = meta.specialists.find((r) => r.pos === pos);
  const rows = players.filter((p) => p.pos === pos && String(p.draft_year) === year);
  const name = (id: string) => metrics.find((m) => m.id === id)!.label;
  const dots = rows.filter((p) => p.pcts[x] != null && p.pcts[y] != null).slice(0, 80).map((p) => ({ id: p.id, name: p.name, pos, x: p.pcts[x], y: p.pcts[y] }));
  const options = spread.map((m): [string, string] => [m.id, m.label]);
  const years = [...new Set(players.map((p) => String(p.draft_year)))];

  return (
    <>
      <header className="-mx-4 -mt-2 mb-6 px-4 py-6 text-white sm:-mx-8 sm:px-8 xl:mx-0 xl:mt-0 xl:rounded-lg" style={{ background: fill(pos) }}>
        <h1 className="text-4xl leading-tight font-bold">{POS_NAME[pos]}s</h1>
        <p className="mt-1">
          {rows.length} players on the {year} board. <a className="underline" href={link("archetypes", pos)}>See the archetypes</a> or <a className="underline" href={link("lab", pos)}>change the weights</a>.
        </p>
      </header>
      {record && (
        <p className="mb-4 rounded-lg border border-line bg-card p-4 text-sm">
          <b className="font-semibold">Most are never drafted.</b> Only {record.picked} {POS_NAME[pos].toLowerCase()}s were picked in the last {record.classes} drafts,
          half of them at pick {record.median_pick} or later, and {record.regulars_undrafted} of the NFL's {record.regulars} current regulars went undrafted.
        </p>
      )}
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <PosPicker value={pos} onChange={(p) => (window.location.hash = link("position", p!))} />
        <Select label="Class" value={year} onChange={setYear} options={years} />
      </div>
      <PlayerTable
        players={rows}
        sort="posRank"
        columns={[C.posRank, C.player, { ...C.grade, cell: (p) => <Score value={p.grade} /> }, C.archetype, ...(isSpecialist(pos) && year === String(meta.draft_year) ? [C.draftChance, C.nflChance] : []), ...usable.slice(0, 7).map((m) => metricColumn(m.id, m.label, m.tip))]}
      />
      <div className="mt-4 grid items-start gap-4 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Card title="Any two measures" note={`Percentiles against ${peers(pos)}. The best players sit at the top right.`}>
          <div className="mb-8 flex flex-wrap gap-3">
            <Select label="Across" value={x} onChange={setX} options={options} />
            <Select label="Up" value={y} onChange={setY} options={options} />
          </div>
          <Scatter dots={dots} xLabel={name(x)} yLabel={name(y)} x={[0, 100]} y={[0, 100]} />
        </Card>
        <Card title="What counts at this position" note="Share of the score in points out of 100.">
          <ul className="space-y-2 text-sm">
            {[...metrics].sort((a, b) => b.w - a.w).map((m) => (
              <li key={m.id} className="grid grid-cols-[minmax(0,1fr)_96px_24px] items-center gap-2">
                <Tip text={m.tip}>{m.label}</Tip>
                <span className={`h-2.5 rounded-r ${m.kind === "film" || m.kind === "combine" ? "hatched border border-line" : ""}`} style={{ width: `${(100 * m.w) / Math.max(25, ...metrics.map((x) => x.w))}%`, background: m.kind === "film" || m.kind === "combine" ? undefined : mark(pos) }} />
                <span className="text-right font-semibold">{m.w}</span>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-xs text-muted">Hatched bars wait for {isSpecialist(pos) ? "film" : metrics.some((m) => m.kind === "film") ? "film or the combine" : "the combine"}.{" "}
            {isSpecialist(pos) ? "The board places him by his chance of being drafted, not by position value." : <>Trust in this position's past grades: <Tip text={TIP.board}>{Math.round(100 * meta.trust[pos]!)}%</Tip>.</>}</p>
        </Card>
      </div>
    </>
  );
}
