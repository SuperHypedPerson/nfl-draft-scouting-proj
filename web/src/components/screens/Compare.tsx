"use client";

import { useStore } from "@/lib/data";
import { mark, metricLabel, POS_NAME, rankText, shownGrade, size, TIP } from "@/lib/format";
import { link } from "@/lib/route";
import type { BoardPlayer } from "@/lib/types";
import { Radar } from "../Charts";
import { PlayerSearch } from "../PlayerTable";
import { Bar, Card, Confidence, Grade, Page, PlayerLink, PosBadge, Tip } from "../ui";
import type { ReactNode } from "react";

const dash = <span className="text-muted">–</span>;

export function Compare({ ids }: { ids: string[] }) {
  const { byId, meta, current } = useStore();
  const players = ids.map((id) => byId.get(id)).filter((p): p is BoardPlayer => !!p).slice(0, 4);
  const go = (list: string[]) => (window.location.hash = link("compare", ...list));
  const same = players.length > 1 && players.every((p) => p.pos === players[0].pos);
  const pos = players[0]?.pos;
  const shared = same ? meta.positions[pos].filter((m) => players.some((p) => p.pcts[m.id] != null)).sort((a, b) => b.w - a.w) : [];
  const both = shared.filter((m) => players.every((p) => p.pcts[m.id] != null));

  const rows: [ReactNode, (p: BoardPlayer) => ReactNode][] = [
    [<Tip key="g" text={TIP.grade}>Grade</Tip>, (p) => <Grade p={p} />],
    [<Tip key="b" text={TIP.board}>Board rank</Tip>, (p) => `${rankText(p.rank)} in ${p.draft_year}`],
    [<Tip key="m" text={TIP.edp}>Mock pick</Tip>, (p) => (p.edp ? Math.round(p.edp) : dash)],
    ["Archetype", (p) => p.archetype?.join(" / ") ?? "No clear fit"],
    ["Size", (p) => size(p)],
    [<Tip key="c" text={TIP.confidence}>Confidence</Tip>, (p) => <Confidence level={p.confidence} />],
  ];

  return (
    <Page title="Compare players" intro="Up to four side by side. Pick players at the same position to compare their numbers.">
      <div className="mb-4 max-w-md">
        {players.length < 4 && <PlayerSearch label="Add a player" exclude={players.map((p) => p.id)} onPick={(p) => go([...players.map((x) => x.id), p.id])} />}
      </div>
      {!players.length && (
        <p className="rounded-lg border border-line bg-card p-6">
          Add a player above, or start with <a className="underline" href={link("compare", ...current.filter((p) => p.pos === "WR").slice(0, 3).map((p) => p.id))}>the top three receivers</a>.
        </p>
      )}
      {players.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-line bg-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="align-top">
                <td className="w-44 min-w-32" />
                {players.map((p) => (
                  <th key={p.id} scope="col" className="min-w-44 border-t-4 p-3 text-left font-normal" style={{ borderTopColor: mark(p.pos) }}>
                    <PosBadge pos={p.pos} />
                    <span className="mt-1 block text-lg leading-tight"><PlayerLink p={p} /></span>
                    <span className="text-muted">{p.school}</span>
                    <button type="button" className="mt-1 block min-h-8 text-xs underline" onClick={() => go(players.filter((x) => x !== p).map((x) => x.id))}>Remove<span className="sr-only"> {p.name}</span></button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map(([label, cell], i) => (
                <tr key={i} className="border-t border-line"><th scope="row" className="p-3 text-left font-normal text-muted">{label}</th>{players.map((p) => <td key={p.id} className="p-3">{cell(p)}</td>)}</tr>
              ))}
              {shared.map((m) => {
                const top = Math.max(...players.map((p) => p.pcts[m.id] ?? -1));
                return (
                  <tr key={m.id} className="border-t border-line">
                    <th scope="row" className="p-3 text-left font-normal text-muted"><Tip text={`${m.tip}\n${TIP.percentile}`}>{metricLabel(meta, pos, m.id)}</Tip></th>
                    {players.map((p) => <td key={p.id} className="p-3"><Bar value={p.pcts[m.id]} color={p.pcts[m.id] === top ? mark(pos) : "var(--g3)"} /></td>)}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {players.length > 1 && !same && <p className="mt-3 text-sm text-muted">These players are at different positions, so their measures are not comparable. Grades and board ranks still are.</p>}
      {players.length === 2 && same && both.length >= 3 && (
        <Card className="mt-4" title="Shape of their game" note={`Percentiles against drafted ${POS_NAME[pos].toLowerCase()}s. The outer ring is the best.`}>
          <Radar pos={pos} axes={both.map((m) => m.label)} a={{ name: players[0].name, values: both.map((m) => shownGrade(players[0].pcts[m.id])) }} b={{ name: players[1].name, values: both.map((m) => shownGrade(players[1].pcts[m.id])) }} />
        </Card>
      )}
    </Page>
  );
}
