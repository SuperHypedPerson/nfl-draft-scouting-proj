"use client";

import { useStore } from "@/lib/data";
import { mark, metricLabel, peers, POS_NAME } from "@/lib/format";
import { link } from "@/lib/route";
import type { Pos } from "@/lib/types";
import { Card, Page, PlayerLink, PosPicker, Score, Tip } from "../ui";

export function Archetypes({ pos }: { pos: Pos }) {
  const { meta, current, teams } = useStore();
  const defs = Object.entries(meta.archetypes[pos] ?? {});
  return (
    <Page title="Archetypes" intro={`The kinds of ${POS_NAME[pos]?.toLowerCase() ?? "player"} teams look for, who fits each one, and who wants him.`}>
      <PosPicker value={pos} onChange={(p) => (window.location.hash = link("archetypes", p!))} />
      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        {defs.map(([name, a]) => {
          const best = current.filter((p) => p.pos === pos && p.archetype?.includes(name)).sort((x, y) => y.grade! - x.grade!);
          const want = teams
            .map((t) => ({ t, share: t.demand[pos].shares[name] ?? 0, need: t.needs[pos].need }))
            .sort((x, y) => y.share * y.need - x.share * x.need)
            .slice(0, 4);
          return (
            <Card key={name} title={name} note={`${a.means} NFL example: ${a.like}.`}>
              <h3 className="text-sm font-semibold">What it takes</h3>
              <ul className="mt-2 space-y-2 text-sm">
                {a.traits.map(([m, target, , standIn]) => (
                  <li key={m} className="grid grid-cols-[minmax(0,1fr)_110px_64px] items-center gap-2">
                    <span>{metricLabel(meta, pos, m)}{standIn && standIn !== m && <span className="block text-xs text-muted">or {metricLabel(meta, pos, standIn).toLowerCase()}</span>}</span>
                    <span className="h-2.5 rounded-r bg-track"><span className="block h-full rounded-r" style={{ width: `${target}%`, background: mark(pos) }} /></span>
                    <Tip text={`His percentile among ${peers(pos)} should reach ${target}.`}>top {100 - target}%</Tip>
                  </li>
                ))}
              </ul>
              <div className="mt-5 grid gap-5 sm:grid-cols-2">
                <div>
                  <h3 className="text-sm font-semibold">Best fits in {meta.draft_year}</h3>
                  <ol className="mt-1 text-sm">
                    {best.slice(0, 5).map((p) => <li key={p.id} className="flex items-center justify-between gap-2 border-t border-line py-1.5 first:border-0"><span className="min-w-0 truncate"><PlayerLink p={p} /></span><Score value={p.grade} /></li>)}
                    {!best.length && <li className="text-muted">Nobody in this class fits well.</li>}
                  </ol>
                  {best.length > 5 && <p className="mt-1 text-xs text-muted">{best.length - 5} more on the board</p>}
                </div>
                <div>
                  <h3 className="text-sm font-semibold"><Tip text="Teams with the biggest mix of need at the position and use of this style.">Teams that want one</Tip></h3>
                  <ul className="mt-1 text-sm">
                    {want.map(({ t, need }) => <li key={t.abbr} className="flex items-center justify-between gap-2 border-t border-line py-1.5 first:border-0"><a className="font-medium hover:underline" href={link("team", t.abbr)}>{t.name}</a><span className="whitespace-nowrap text-muted">need {Math.round(need)}</span></li>)}
                  </ul>
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </Page>
  );
}
