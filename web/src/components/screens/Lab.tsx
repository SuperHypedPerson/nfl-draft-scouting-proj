"use client";

import { useMemo, useState } from "react";
import { useFile, useSaved, useStore } from "@/lib/data";
import { isSpecialist, mark, peers, POS_NAME, signed } from "@/lib/format";
import { gradeWith, rawScore, type Weights } from "@/lib/model";
import { link } from "@/lib/route";
import type { Pos, Reference } from "@/lib/types";
import { button, Card, field, Loading, Page, PlayerLink, PosPicker, Problem, Score, Tip } from "../ui";

export function Lab({ pos }: { pos: Pos }) {
  const { meta } = useStore();
  const file = useFile<Reference>("reference.json");
  if (!meta.positions[pos]) return <p>There is no position by that name. <a className="underline" href={link("lab")}>Open the weight lab</a></p>;
  if (file.state === "loading") return <Loading what="the weight lab" />;
  if (file.state === "error") return <Problem>The weight lab did not load.</Problem>;
  return <Bench pos={pos} reference={file.data} />;
}

function Bench({ pos, reference }: { pos: Pos; reference: Reference }) {
  const { meta, current } = useStore();
  const metrics = meta.positions[pos];
  const start: Weights = useMemo(() => Object.fromEntries(metrics.map((m) => [m.id, m.w])), [metrics]);
  const [weights, setWeights] = useState(start);
  const [saved, setSaved] = useSaved<Record<string, Weights>>(`weights:${pos}`, {});
  const [name, setName] = useState("");
  const live = metrics.filter((m) => m.kind === "direct" || m.kind === "proxy");
  const waiting = metrics.filter((m) => !live.includes(m));
  const total = live.reduce((s, m) => s + weights[m.id], 0);

  const { rows, moved } = useMemo(() => {
    const players = current.filter((p) => p.pos === pos && p.grade !== null).sort((a, b) => b.grade! - a.grade!);
    const { metrics: ids, rows: past } = reference[pos];
    const bar = past.map((r) => rawScore(metrics, weights, meta.availability, Object.fromEntries(ids.map((id, i) => [id, r[i]])), meta.fill[pos])).filter((x): x is number => x !== null).sort((a, b) => a - b);
    const same = metrics.every((m) => weights[m.id] === m.w);
    const scored = players.map((p, i) => {
      const raw = rawScore(metrics, weights, meta.availability, p.pcts, meta.fill[pos]);
      return { p, was: i + 1, grade: same ? p.grade! : raw === null || !bar.length ? null : gradeWith(raw, bar) };
    });
    return { rows: scored.sort((a, b) => (b.grade ?? -1) - (a.grade ?? -1)), moved: !same };
  }, [current, meta, metrics, pos, reference, weights]);

  return (
    <Page title="Weight lab" intro="Decide what matters at a position and watch the ranking change. Nothing here changes the main board.">
      <PosPicker value={pos} onChange={(p) => (window.location.hash = link("lab", p!))} />
      <div className="mt-4 grid items-start gap-4 lg:grid-cols-2">
        <Card title={`${POS_NAME[pos]} weights`} note="Only the balance between them matters. The total does not have to be 100.">
          <ul className="space-y-1">
            {live.map((m) => (
              <li key={m.id}>
                <label className="grid min-h-11 grid-cols-[minmax(0,1fr)_minmax(80px,140px)_40px] items-center gap-3 text-sm">
                  <span>{m.label}{m.kind === "proxy" && <span className="block text-xs text-muted">stand-in, counts half</span>}</span>
                  <input type="range" min={0} max={40} value={weights[m.id]} onChange={(e) => setWeights({ ...weights, [m.id]: Number(e.target.value) })} style={{ accentColor: mark(pos) }} />
                  <b className="text-right font-semibold">{weights[m.id]}</b>
                </label>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">{meta.fill[pos] != null && "All-America honors keep a fixed share of the whole, next to the combine rows that are still missing. "}Waiting for {waiting.some((m) => m.kind === "film") ? "film or the combine" : "the combine"}: {waiting.map((m) => m.label.toLowerCase()).join(", ")}.</p>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <button type="button" className={button} disabled={!moved} onClick={() => setWeights(start)}>Reset</button>
            <form className="flex flex-1 gap-2" onSubmit={(e) => { e.preventDefault(); if (name.trim()) { setSaved({ ...saved, [name.trim()]: weights }); setName(""); } }}>
              <input aria-label="Name for these weights" placeholder="Name this version" className={`${field} min-w-0 flex-1`} value={name} onChange={(e) => setName(e.target.value)} />
              <button type="submit" className={button} disabled={!name.trim()}>Save</button>
            </form>
          </div>
          {Object.keys(saved).length > 0 && (
            <ul className="mt-3 border-t border-line text-sm">
              {Object.entries(saved).map(([n, w]) => (
                <li key={n} className="flex min-h-11 items-center justify-between border-b border-line">
                  <button type="button" className="min-h-11 font-medium underline" onClick={() => setWeights({ ...start, ...w })}>{n}</button>
                  <button type="button" className="min-h-11 px-2 text-muted underline" onClick={() => setSaved(Object.fromEntries(Object.entries(saved).filter(([k]) => k !== n)))}>Delete<span className="sr-only"> {n}</span></button>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title={moved ? "Your ranking" : "Current ranking"} note={total ? `Grades are compared with ${isSpecialist(pos) ? peers(pos) : "past draft picks"}, scored with the same weights.` : undefined}>
          {total ? (
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs text-muted"><th scope="col" className="w-10 pb-2 font-medium">Rank</th><th scope="col" className="w-14 pb-2 font-medium">Move</th><th scope="col" className="pb-2 font-medium">Player</th><th scope="col" className="pb-2 text-right font-medium">Grade</th></tr></thead>
              <tbody>
                {rows.slice(0, 25).map(({ p, was, grade }, i) => (
                  <tr key={p.id} className="h-11 border-t border-line">
                    <td className="font-semibold">{i + 1}</td>
                    <td className="text-muted">{was === i + 1 ? "–" : <Tip text={`Was ${was}.`}>{signed(was - i - 1)}</Tip>}</td>
                    <td className="leading-tight"><PlayerLink p={p} /><span className="block text-xs text-muted">{p.school}</span></td>
                    <td className="text-right"><Score value={grade} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <p className="text-muted">Give at least one measure some weight.</p>}
        </Card>
      </div>
    </Page>
  );
}
