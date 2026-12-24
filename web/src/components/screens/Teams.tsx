"use client";

import { useMemo, useState } from "react";
import { useSaved, useStore } from "@/lib/data";
import { fill, isSpecialist, mark, pct, POS_NAME, POSITIONS, TEAM_COLOR, TIP } from "@/lib/format";
import { pickTargets, teamNeeds, type Needs } from "@/lib/model";
import { link } from "@/lib/route";
import type { FuturePick, Pick, Pos, Target, Team } from "@/lib/types";
import { Bar, button, Card, Page, PlayerLink, PosBadge, Score, Tip } from "../ui";

function useTeamName() {
  const { teams } = useStore();
  return (abbr: string) => teams.find((t) => t.abbr === abbr)?.name ?? abbr;
}

/** Biggest need first, with kicker and punter at the end: no team builds its draft around them. */
const byNeed = (needs: Needs) => [...POSITIONS].sort((a, b) => Number(isSpecialist(a)) - Number(isSpecialist(b)) || needs[b] - needs[a]);
const INPUTS: Record<string, string> = {
  quality: "Weak play",
  contract: "Expiring contracts",
  depth: "Thin depth",
  age: "Aging starters",
  investment: "No recent high picks",
};

export function Teams() {
  const { teams } = useStore();
  const [pos, setPos] = useState<Pos | null>(null);
  const rows = [...teams].sort((a, b) => (pos ? b.needs[pos].need - a.needs[pos].need : (a.picks[0]?.overall ?? 999) - (b.picks[0]?.overall ?? 999)));
  return (
    <Page title="Team needs" intro="Teams in order of their first pick, with their three biggest needs on offense and defense. Pick a position to see who needs it most.">
      <div role="group" aria-label="Sort by need" className="mb-4 flex flex-wrap gap-1.5">
        {[null, ...POSITIONS].map((p) => (
          <button key={p ?? "order"} type="button" aria-pressed={pos === p} onClick={() => setPos(p)} className="h-11 min-w-11 rounded-lg border px-3 text-sm font-semibold sm:h-9"
            style={pos === p ? { background: p ? fill(p) : "var(--ink)", color: p ? "#fff" : "var(--bg)", borderColor: "transparent" } : { background: "var(--card)", borderColor: "var(--line)" }}>
            {p ?? "Draft order"}
          </button>
        ))}
      </div>
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {rows.map((t) => (
          <li key={t.abbr}>
            <a href={link("team", t.abbr)} className="block h-full rounded-lg border border-line border-l-4 bg-card p-4 hover:bg-wash" style={{ borderLeftColor: TEAM_COLOR[t.abbr] }}>
              <span className="flex items-baseline justify-between gap-2">
                <b className="text-lg leading-tight font-semibold">{t.name}</b>
                <span className="text-sm text-muted">{t.record}</span>
              </span>
              <span className="mt-1 block text-sm text-muted">{t.picks.length ? `First pick ${t.picks[0].overall}. ${t.picks.length} picks in all.` : "No picks."}</span>
              <span className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1">
                {(pos ? [pos] : byNeed(teamNeeds(t)).filter((p) => !isSpecialist(p)).slice(0, 3)).map((p) => (
                  <span key={p} className="inline-flex items-center gap-1.5 text-sm"><PosBadge pos={p} /> <b className="font-semibold">{Math.round(t.needs[p].need)}</b></span>
                ))}
              </span>
            </a>
          </li>
        ))}
      </ul>
    </Page>
  );
}

export function TeamPage({ abbr }: { abbr: string }) {
  const { teams } = useStore();
  const team = teams.find((t) => t.abbr === abbr);
  if (!team) return <p>There is no team by that name. <a className="underline" href={link("teams")}>See all teams</a></p>;
  return <Sheet team={team} />;
}

function Sheet({ team }: { team: Team }) {
  const { meta, current } = useStore();
  const base = teamNeeds(team);
  const [mine, setMine] = useSaved<Partial<Needs>>(`needs:${team.abbr}`, {});
  const needs = useMemo(() => ({ ...teamNeeds(team), ...mine }), [team, mine]);
  const order = byNeed(base);
  const [open, setOpen] = useState<Pos>(order[0]);
  const changed = Object.keys(mine).length > 0;
  const targets = useMemo(() => pickTargets(meta, team, needs, current), [meta, team, needs, current]);
  const need = team.needs[open];
  const demand = team.demand[open];

  return (
    <>
      <header className="mb-6 rounded-lg border border-line border-l-8 bg-card p-5" style={{ borderLeftColor: TEAM_COLOR[team.abbr] }}>
        <h1 className="text-4xl leading-tight font-bold">{team.name}</h1>
        <p className="mt-1 text-muted">{team.record}. Head coach {team.coach}. {team.picks.length} picks in the {meta.draft_year} draft.</p>
      </header>
      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
        <div className="grid min-w-0 gap-4">
          <Card title="Needs" note="Choose a position for the reasons. Drag its slider if you disagree, and the targets change with it.">
            <ul>
              {order.map((p) => (
                <li key={p}>
                  <button type="button" aria-expanded={open === p} onClick={() => setOpen(p)} className={`grid min-h-11 w-full grid-cols-[48px_minmax(0,1fr)] items-center gap-3 rounded-lg px-2 text-left hover:bg-wash ${open === p ? "bg-wash" : ""}`}>
                    <PosBadge pos={p} />
                    <Bar value={needs[p]} color={mark(p)} />
                  </button>
                  {open === p && (
                    <div className="px-2 pt-2 pb-4 text-sm">
                      <label className="grid grid-cols-[auto_minmax(0,1fr)] items-center gap-3">
                        Your view
                        <input type="range" min={0} max={100} value={Math.round(needs[p])} onChange={(e) => setMine({ ...mine, [p]: Number(e.target.value) })} style={{ accentColor: mark(p) }} />
                      </label>
                      {need.starters.length > 0 && (
                        <ul className="mt-3">
                          {need.starters.map((s) => (
                            <li key={s.name} className="border-t border-line py-1.5">
                              <b className="font-semibold">{s.name}</b>
                              <span className="block text-muted">
                                {[isSpecialist(open) ? `played in ${pct(s.share)} of games` : `${pct(s.share)} of snaps`, s.age != null && `age ${Math.floor(s.age)}`, s.through != null ? `signed through ${s.through}` : "no contract found", s.quality != null ? `quality ${Math.round(s.quality)}` : "too few snaps to rate"].filter(Boolean).join(", ")}
                              </span>
                            </li>
                          ))}
                        </ul>
                      )}
                      <p className="mt-2 mb-1 font-semibold"><Tip text={TIP.need}>Why the need is {Math.round(need.need)}</Tip></p>
                      <dl className="grid gap-1">
                        {Object.entries(INPUTS).filter(([k]) => k !== "depth" || !isSpecialist(open)).map(([k, label]) => (
                          <div key={k} className="grid grid-cols-[150px_minmax(0,1fr)] items-center gap-2"><dt className="text-muted">{label}</dt><dd><Bar value={need.inputs[k]} color="var(--g4)" /></dd></div>
                        ))}
                      </dl>
                    </div>
                  )}
                </li>
              ))}
            </ul>
            {changed && <button type="button" className={`${button} mt-3`} onClick={() => setMine({})}>Put the needs back</button>}
          </Card>
          <Card title={`The ${POS_NAME[open].toLowerCase()} they look for`} note={demand.provisional || demand.seasons < 0.5 ? "Provisional. This staff is new or has little history here, so it leans on what the league uses." : `From ${demand.seasons} seasons of who this team played.`}>
            <ul className="space-y-3">
              {Object.entries(demand.shares).sort((a, b) => b[1] - a[1]).map(([name, share]) => (
                <li key={name} className="text-sm">
                  <span className="flex justify-between"><Tip text={meta.archetypes[open][name]?.means ?? ""}>{name}</Tip>{demand.signed.includes(name) && <span className="text-muted">already signed one</span>}</span>
                  <span className="flex items-center gap-2"><span className="h-2.5 flex-1 rounded-r bg-track"><span className="block h-full rounded-r" style={{ width: pct(share), background: mark(open) }} /></span><b className="w-10 text-right font-semibold">{pct(share)}</b></span>
                </li>
              ))}
            </ul>
            <a className="mt-3 inline-block text-sm underline" href={link("archetypes", open)}>What the archetypes mean</a>
          </Card>
        </div>
        <div className="grid min-w-0 gap-4">
          {team.picks.map((pk, i) => <PickCard key={pk.overall} pick={pk} targets={targets[i]} first={i < 3} />)}
          {!team.picks.length && <Card><p>This team has traded away every pick we know about.</p></Card>}
          <LaterDrafts team={team} />
          <p className="text-xs text-muted">Order follows today's records. Compensatory picks are projections until the NFL awards them in March, and trades in rounds 6 and 7 are less certain.</p>
        </div>
      </div>
    </>
  );
}

function LaterDrafts({ team }: { team: Team }) {
  const name = useTeamName();
  const line = (p: FuturePick, text: string) => (
    <li key={`${p.round}${p.original}${p.comp}`} className="border-t border-line py-1.5">
      Round {p.round} {text}
      {p.source && <> (<a className="underline" href={p.source}>source</a>)</>}
      {p.note && <span className="block text-muted">{p.note}</span>}
    </li>
  );
  return (
    <Card title="Later drafts" note="The order is not set yet, so these have no pick numbers.">
      <div className="grid gap-5 text-sm sm:grid-cols-2">
        {team.future.map(({ year, owned, sent }) => {
          const own = owned.filter((p) => p.original === team.abbr && !p.comp).map((p) => p.round);
          const extra = owned.filter((p) => p.original !== team.abbr || p.comp);
          return (
            <section key={year}>
              <h3 className="font-semibold">{year}: {owned.length} picks</h3>
              <p className="mb-2 text-muted">{own.length === 7 ? "All seven of their own." : `Their own in rounds ${own.join(", ")}.`}</p>
              <ul>
                {extra.map((p) => line(p, p.comp === "special" ? `special pick, for losing ${p.player}` : p.comp ? "compensatory pick" : `from ${name(p.original)}`))}
                {sent.map((p) => line(p, `traded to ${name(p.owner)}`))}
              </ul>
            </section>
          );
        })}
      </div>
    </Card>
  );
}

const LABEL_TIP: Record<string, string> = {
  Target: "A good fit who should still be there.",
  "Trade up": "A strong fit who will probably be gone. They would have to move up.",
  Reach: "The mocks have him going well after this pick.",
  "Can wait": "He should still be there at their next pick.",
};

function PickCard({ pick, targets, first }: { pick: Pick; targets: Target[]; first: boolean }) {
  const { byId } = useStore();
  const name = useTeamName();
  const why = [
    pick.comp === "special" && `Special compensatory pick, for losing ${pick.player} to another team.`,
    pick.comp && pick.comp !== "special" && `${pick.comp === "projected" ? "Projected compensatory" : "Compensatory"} pick${pick.player && `, likely for losing ${pick.player}`}.`,
    pick.original !== pick.owner && `From ${name(pick.original)}.`,
    pick.note && `${pick.note}.`,
  ].filter(Boolean).join(" ");
  const [all, setAll] = useState(false);
  const shown = all ? targets : targets.slice(0, first ? 5 : 3);
  return (
    <section className="rounded-lg border border-line bg-card p-4 sm:p-5">
      <h2 className="text-lg font-semibold">Round {pick.round}, pick {pick.overall}</h2>
      {why && <p className="text-sm text-muted">{why}{pick.source && <> (<a className="underline" href={pick.source}>source</a>)</>}</p>}
      <table className="mt-3 w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-muted">
            <th scope="col" className="pb-1 font-medium">Player</th>
            <th scope="col" className="hidden pb-1 pl-3 font-medium sm:table-cell"><Tip text={TIP.need}>Need</Tip></th>
            <th scope="col" className="hidden pb-1 pl-3 font-medium sm:table-cell"><Tip text={TIP.match}>Match</Tip></th>
            <th scope="col" className="pb-1 pl-3 font-medium"><Tip text={TIP.avail}>Still there</Tip></th>
            <th scope="col" className="pb-1 pl-3 font-medium"><Tip text={TIP.target}>Target score</Tip></th>
          </tr>
        </thead>
        <tbody>
          {shown.map((t) => {
            const p = byId.get(t.id)!;
            return (
              <tr key={t.id} className="border-t border-line">
                <td className="py-2">
                  <span className="flex items-center gap-2"><PosBadge pos={p.pos} />
                    <span className="min-w-0 leading-tight"><PlayerLink p={p} />{t.label && <span className="ml-2 whitespace-nowrap text-xs text-muted"><Tip text={LABEL_TIP[t.label]}>{t.label}</Tip></span>}
                      <span className="block text-xs text-muted">{p.archetype?.join(" / ") ?? p.school}</span></span>
                  </span>
                </td>
                <td className="hidden pl-3 sm:table-cell">{Math.round(t.need)}</td>
                <td className="hidden pl-3 sm:table-cell">{Math.round(t.match)}</td>
                <td className="pl-3">{pct(t.avail)}</td>
                <td className="pl-3"><Score value={t.score} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {!targets.length && <p className="mt-2 text-sm text-muted">No ranked player is likely to be there.</p>}
      {targets.length > shown.length && <button type="button" className="mt-1 min-h-11 text-sm font-medium underline" onClick={() => setAll(true)}>Show {targets.length - shown.length} more</button>}
    </section>
  );
}
