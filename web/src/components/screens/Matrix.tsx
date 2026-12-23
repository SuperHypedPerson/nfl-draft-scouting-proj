"use client";

import { useState } from "react";
import { useFile, useStore } from "@/lib/data";
import { fill, isSpecialist, TIP } from "@/lib/format";
import { link } from "@/lib/route";
import type { Matrix as Data, Pos } from "@/lib/types";
import { Loading, Page, PosPicker, Problem, Score, Tip } from "../ui";

export function Matrix() {
  const { byId, teams, meta } = useStore();
  const file = useFile<Data>("matrix.json");
  const [pos, setPos] = useState<Pos | null>(null);
  const order = [...teams].sort((a, b) => (a.picks[0]?.overall ?? 999) - (b.picks[0]?.overall ?? 999));
  if (file.state === "loading") return <Loading what="the matrix" />;
  if (file.state === "error") return <Problem>The target matrix did not load.</Problem>;
  const cols = file.data.players.map((id, i) => ({ p: byId.get(id)!, i })).filter(({ p }) => !pos || p.pos === pos);
  return (
    <Page title="Target matrix" intro={<>How well each of the top 50 players in {meta.draft_year} suits every team. The boldest cells are the <Tip text={TIP.target}>best matches</Tip>. Teams are in draft order.</>}>
      <PosPicker all value={pos} onChange={setPos} />
      {cols.length ? (
        <div className="mt-4 max-h-[75dvh] overflow-auto rounded-lg border border-line bg-card" tabIndex={0} role="region" aria-label="Target matrix, scrolls sideways">
          <table className="border-separate border-spacing-0 text-sm">
            <thead>
              <tr>
                <th scope="col" className="sticky top-0 left-0 z-20 bg-card px-3 text-left align-bottom font-medium">Team</th>
                {cols.map(({ p }) => (
                  <th key={p.id} scope="col" className="sticky top-0 z-10 h-36 bg-card px-0.5 pb-1 align-bottom font-medium">
                    <a href={link("player", p.id)} className="mx-auto flex rotate-180 items-center gap-1 leading-tight whitespace-nowrap hover:underline [writing-mode:vertical-rl]">{p.rank}. {p.name}</a>
                    <span className="mt-1 block rounded text-[10px] font-semibold text-white" style={{ background: fill(p.pos) }}>{p.pos}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {order.map((t) => (
                <tr key={t.abbr}>
                  <th scope="row" className="sticky left-0 z-10 bg-card px-3 text-left font-semibold"><a href={link("team", t.abbr)} className="hover:underline">{t.abbr}</a></th>
                  {cols.map(({ p, i }) => <td key={p.id} className="px-0.5 py-0.5"><Score value={file.data.scores[t.abbr][i]} /></td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <p className="mt-4 rounded-lg border border-line bg-card p-6 text-muted">No {pos} is in the top 50.{pos && isSpecialist(pos) && " Kickers and punters go late or undrafted, so look for them under each team's last picks."}</p>}
    </Page>
  );
}
