"use client";

import { useEffect, useMemo, useState } from "react";
import { useStore } from "@/lib/data";
import { rankText, TEAM_COLOR } from "@/lib/format";
import { simulatePick, targetScore, teamNeeds, type Needs } from "@/lib/model";
import { link } from "@/lib/route";
import type { BoardPlayer, Pick, Team } from "@/lib/types";
import { button, Card, Page, PlayerLink, PosBadge, Score, Select } from "../ui";

interface Made { pick: Pick; player: BoardPlayer }

export function MockDraft() {
  const { teams, current, meta } = useStore();
  const [mine, setMine] = useState("");
  const [made, setMade] = useState<Made[]>([]);
  const [running, setRunning] = useState(false);
  const [rounds, setRounds] = useState(3);

  const order = useMemo(() => teams.flatMap((t) => t.picks).filter((p) => p.round <= rounds).sort((a, b) => a.overall - b.overall), [teams, rounds]);
  const team = useMemo(() => new Map(teams.map((t) => [t.abbr, t])), [teams]);
  const pool = useMemo(() => {
    const gone = new Set(made.map((m) => m.player.id));
    return current.filter((p) => p.grade !== null && !gone.has(p.id));
  }, [current, made]);

  /** A team that has just drafted a position needs it less. */
  const needsNow = (t: Team, done: Made[]): Needs => {
    const n = teamNeeds(t);
    for (const m of done) if (m.pick.owner === t.abbr) n[m.player.pos] *= 0.35;
    return n;
  };
  const next = order[made.length];
  const myTurn = !!next && next.owner === mine;

  const step = () => {
    const t = team.get(next.owner)!;
    setMade([...made, { pick: next, player: simulatePick(meta, t, needsNow(t, made), pool, next.overall, Math.random) }]);
  };
  useEffect(() => {
    if (!running) return;
    if (!next || myTurn) return setRunning(false);
    const id = setTimeout(step, 60);
    return () => clearTimeout(id);
  });

  const choices = myTurn
    ? pool.map((p) => ({ p, s: targetScore(meta, team.get(mine)!, needsNow(team.get(mine)!, made), p) })).sort((a, b) => b.s.score - a.s.score).slice(0, 12)
    : [];
  const list = mine ? made.filter((m) => m.pick.owner === mine) : [];

  return (
    <Page title="Mock draft" intro={`The ${meta.draft_year} draft, with traded picks and projected compensatory picks. Teams weigh need, archetype, grade and who is due to go, with some luck, so every run differs.`}>
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <Select label="Pick for" value={mine} onChange={(v) => (setMine(v), setMade([]), setRunning(false))} options={[["", "Nobody, just watch"], ...[...teams].sort((a, b) => a.name.localeCompare(b.name)).map((t): [string, string] => [t.abbr, t.name])]} />
        <Select label="Rounds" value={String(rounds)} onChange={(v) => (setRounds(Number(v)), setMade([]), setRunning(false))} options={[1, 2, 3, 4, 5, 6, 7].map((n): [string, string] => [String(n), String(n)])} />
        <button type="button" className={`${button} bg-ink text-bg hover:bg-ink`} disabled={!next || myTurn} onClick={() => setRunning(!running)}>
          {running ? "Pause" : made.length ? "Carry on" : "Start the draft"}
        </button>
        <button type="button" className={button} disabled={!next || myTurn || running} onClick={step}>Next pick</button>
        <button type="button" className={button} disabled={!made.length} onClick={() => (setMade([]), setRunning(false))}>Start over</button>
      </div>

      {myTurn && (
        <Card className="mb-4" title={`${team.get(mine)!.name}, you are on the clock at pick ${next.overall}`} note="Your best fits still on the board, by target score.">
          <ul className="grid gap-x-6 sm:grid-cols-2">
            {choices.map(({ p, s }) => (
              <li key={p.id} className="flex min-h-12 items-center gap-2 border-t border-line text-sm">
                <PosBadge pos={p.pos} />
                <span className="min-w-0 flex-1 leading-tight"><PlayerLink p={p} /><span className="block text-xs text-muted">Board {rankText(p.rank)}{p.edp && `, mocks ${Math.round(p.edp)}`}</span></span>
                <Score value={s.score} />
                <button type="button" className="min-h-9 rounded-lg border border-line px-3 font-medium hover:bg-wash" onClick={() => (setMade([...made, { pick: next, player: p }]), setRunning(true))}>Draft<span className="sr-only"> {p.name}</span></button>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {!next && list.length > 0 && <p className="mb-4 font-semibold" role="status">Your class: {list.map((m) => `${m.player.name} (${m.player.pos}, pick ${m.pick.overall})`).join(", ")}.</p>}

      {Array.from({ length: rounds }, (_, r) => r + 1).map((round) => {
        const picks = order.filter((p) => p.round === round);
        if (round > 1 && !made.some((m) => m.pick.round === round)) return null;
        return (
          <section key={round} className="mb-6">
            <h2 className="mb-2 text-lg font-semibold">Round {round}</h2>
            <ol className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
              {picks.map((pk) => {
                const m = made.find((x) => x.pick === pk);
                return (
                  <li key={pk.overall} className={`flex min-h-14 items-center gap-3 rounded-lg border border-l-4 border-line bg-card px-3 py-2 text-sm ${pk.owner === mine ? "outline-2 outline-ink" : ""}`} style={{ borderLeftColor: TEAM_COLOR[pk.owner] }}>
                    <b className="w-7 text-right font-semibold">{pk.overall}</b>
                    <span className="w-14 leading-tight">
                      <a href={link("team", pk.owner)} className="text-muted hover:underline">{pk.owner}</a>
                      {pk.original !== pk.owner && <span className="block text-xs text-muted">via {pk.original}</span>}
                      {pk.comp && <span className="block text-xs text-muted">{pk.comp === "special" ? "special" : "comp."}</span>}
                    </span>
                    {m ? <><span className="min-w-0 flex-1 leading-tight"><PlayerLink p={m.player} /><span className="block truncate text-xs text-muted">{m.player.school}</span></span><PosBadge pos={m.player.pos} /></> : <span className="text-muted">{pk === next ? "On the clock" : ""}</span>}
                  </li>
                );
              })}
            </ol>
          </section>
        );
      })}
    </Page>
  );
}
