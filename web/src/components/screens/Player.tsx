"use client";

import { FilmRoom } from "@/components/film/FilmRoom";
import { useFile, useSaved, useStore } from "@/lib/data";
import { fill, isSpecialist, mark, metricLabel, ordinal, pct, peers, POS_NAME, rankText, rawValue, shownGrade, size, TIP } from "@/lib/format";
import { link } from "@/lib/route";
import type { Metric, Profile } from "@/lib/types";
import { Trend } from "../Charts";
import { Bar, Card, Confidence, field, Loading, Problem, Range, Score, Tip } from "../ui";

const DRILLS: [id: string, label: string, unit: string][] = [
  ["forty", "40-yard dash", " s"], ["vertical", "Vertical jump", " in"], ["broad_jump", "Broad jump", " in"],
  ["cone", "3-cone drill", " s"], ["shuttle", "Short shuttle", " s"], ["bench", "Bench press", " reps"],
];

export function Player({ id }: { id: string }) {
  const { byId } = useStore();
  const file = useFile<Profile>(`players/${id}.json`);
  if (!byId.has(id)) return <p>No player here. He may have left the board since this link was made. <a className="underline" href={link("board")}>Back to the big board</a></p>;
  if (file.state === "loading") return <Loading what="the profile" />;
  if (file.state === "error") return <Problem>This profile did not load.</Problem>;
  return <Sheet p={file.data} />;
}

function Sheet({ p }: { p: Profile }) {
  const { meta } = useStore();
  const future = p.draft_year > meta.draft_year;
  const facts = [
    ["Board rank", p.rank && p.rank <= 450 ? ordinal(p.rank) : rankText(p.rank), TIP.board],
    [`${p.pos} rank`, p.pos_rank ? ordinal(p.pos_rank) : "–", p.alt ? "His place among this class at the position. Where it is unclear which position a player plays, his lower grade counts." : "His place among this class at the position, on grade alone."],
    ["Mock pick", p.edp ? String(Math.round(p.edp)) : "None", p.edp ? `${TIP.edp}\nNamed in ${p.mocks} of ${meta.mocks.length} mocks${p.mock_range ? `, from pick ${p.mock_range[0]} to ${p.mock_range[1]}` : ""}.` : TIP.edp],
    ["Data", `${Math.round(100 * p.coverage)}%`, TIP.coverage],
  ];
  if (p.starter_chance != null) facts.push(["Starter chance", pct(p.starter_chance), "Chance he becomes an NFL starter, from a simple model trained on past drafted players. It assumes he is drafted."]);

  if (p.draft_chance != null && !future) facts.push(["Draft chance", pct(p.draft_chance), TIP.draftChance], ["NFL chance", pct(p.nfl_chance!), TIP.nflChance]);

  return (
    <article>
      <header className="-mx-4 -mt-2 mb-6 px-4 py-6 text-white sm:-mx-8 sm:px-8 xl:mx-0 xl:mt-0 xl:rounded-lg" style={{ background: fill(p.pos) }}>
        <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-5">
          <div className="min-w-0">
            <p className="font-medium">{POS_NAME[p.pos]}{p.pos_alt && ` or ${POS_NAME[p.pos_alt].toLowerCase()}`}, {p.school}{p.jersey && ` #${p.jersey}`}</p>
            <h1 className="text-4xl leading-tight font-bold sm:text-5xl">{p.name}</h1>
            <p className="mt-1">
              {size(p)}. {p.draft_year} class, {p.status.toLowerCase()}
              {p.latest_draft > p.earliest_draft && p.status === "Eligible" && " but not declared"}.
            </p>
            <p className="mt-2 text-lg font-semibold">{p.archetype?.join(" / ") ?? (meta.fill[p.pos] != null ? "Archetype: not enough evidence yet" : "No clear archetype yet")}</p>
          </div>
          <div className="rounded-lg bg-card p-4 text-ink">
            <div className="flex items-center gap-4">
              <Score value={p.grade} big />
              <div className="text-sm">
                <p className="font-semibold"><Tip text={isSpecialist(p.pos) ? TIP.special : TIP.grade}>{future ? "Projected grade" : "Grade"}</Tip></p>
                {p.lo != null && <p className="text-muted">Likely {Math.round(p.lo)} to {Math.round(p.hi!)}</p>}
              </div>
            </div>
            {p.grade != null && <div className="mt-3"><Range lo={p.lo!} hi={p.hi!} value={p.grade} width={220} /></div>}
            {p.alt && <p className="mt-2 text-sm"><Tip text="His exact position is not clear, so he is graded at both. The board ranks him on the lower one.">As {p.alt.pos}</Tip> <b className="font-semibold">{shownGrade(p.alt.grade)}</b><span className="text-muted">, as {p.pos} {shownGrade(p.grade!)}</span></p>}
            <p className="mt-3 flex items-center gap-2 text-sm"><Confidence level={p.confidence} /> <Tip text={TIP.confidence}>confidence</Tip></p>
          </div>
        </div>
        <dl className="mt-5 flex flex-wrap gap-x-10 gap-y-3 border-t border-white/30 pt-4">
          {facts.map(([label, value, tip]) => (
            <div key={label}>
              <dt className="text-sm"><Tip text={tip}>{label}</Tip></dt>
              <dd className="text-xl font-semibold">{value}</dd>
            </div>
          ))}
          <div className="ml-auto self-end">
            <a href={link("compare", p.id)} className="inline-flex min-h-11 items-center rounded-lg border border-white/60 px-4 text-sm font-medium hover:bg-white/15">Compare him</a>
          </div>
        </dl>
      </header>

      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
        <div className="grid min-w-0 gap-4">
          <Breakdown p={p} />
          <Trial p={p} />
          <Around p={p} />
          <Card><FilmRoom player={{ id: p.id }} /></Card>
          <Similar p={p} />
        </div>
        <div className="grid min-w-0 gap-4">
          <Card title="Archetype fit" note="100 means he meets every target for that style.">
            <ul className="space-y-3">
              {p.fits.map((f) => (
                <li key={f.name}>
                  <p className="text-sm"><Tip text={`${meta.archetypes[p.pos][f.name].means} NFL example: ${meta.archetypes[p.pos][f.name].like}.`}>{f.name}</Tip>
                    {f.measured < 1 && <span className="text-muted"> ({pct(f.measured)} measured)</span>}</p>
                  <Bar value={f.fit} color={mark(p.pos)} />
                </li>
              ))}
              {!p.fits.length && <li className="text-muted">{meta.fill[p.pos] != null ? "Not enough evidence yet. A lineman's style shows in his combine numbers." : "Not enough playing time to judge."}</li>}
            </ul>
            {p.fits.some((f) => f.estimated) && <p className="mt-3 text-xs text-muted">Some traits use a stand-in stat until better data arrives.</p>}
          </Card>
          <Fits p={p} />
          {p.trend.length > 0 && (
            <Card title="Grade by season" note={future && p.current_grade != null ? `On play so far he grades ${Math.round(p.current_grade)}. The headline grade projects growth.` : undefined}>
              <Trend points={p.trend} pos={p.pos} />
            </Card>
          )}
          <Measurements p={p} />
          <Notes id={p.id} />
        </div>
      </div>
    </article>
  );
}

const SOURCE: Record<string, string> = { hand: "a check by hand", play: "his weight and where he makes his tackles", recruiting: "his recruiting label", "size estimate": "his size", nfl: "the NFL" };
const WAIT: Record<string, string> = { combine: "Arrives at the combine in March", film: "Needs film", direct: "No data for him", proxy: "No data for him" };

function Breakdown({ p }: { p: Profile }) {
  const { meta } = useStore();
  const metrics = [...meta.positions[p.pos]].sort((a, b) => Number(p.pcts[a.id] == null) - Number(p.pcts[b.id] == null) || b.w - a.w);
  const have = metrics.filter((m) => p.pcts[m.id] != null);
  const missing = metrics.filter((m) => p.pcts[m.id] == null);
  const latest = p.stats.at(-1);
  const filled = meta.fill[p.pos];
  const why = (m: Metric) => `${m.tip}${m.kind === "proxy" && m.ideal ? `\nStands in for ${m.ideal.toLowerCase()}, which free data lacks, so it counts half.` : ""}`;
  if (p.benched) return <Card title="What the grade is made of"><p>He started fewer than a quarter of the games where his team's lineup was recorded, so he is not graded on his own record yet.</p></Card>;
  return (
    <Card title="What the grade is made of" note={`Bars are percentiles against ${peers(p.pos)} since 2019${isSpecialist(p.pos) ? "" : ", or this season's regulars where the tip says so"}.`}>
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-muted">
            <th scope="col" className="pb-2 font-medium">Measure</th>
            <th scope="col" className="pb-2 pl-3 text-right font-medium">Weight</th>
            <th scope="col" className="hidden pb-2 pl-3 text-right font-medium sm:table-cell">{latest?.season ?? "Value"}</th>
            <th scope="col" className="w-2/5 pb-2 pl-4 font-medium"><Tip text={TIP.percentile}>Percentile</Tip></th>
          </tr>
        </thead>
        <tbody>
          {have.map((m) => (
            <tr key={m.id} className="border-t border-line">
              <th scope="row" className="py-2 text-left font-normal"><Tip text={why(m)}>{m.label}</Tip></th>
              <td className="pl-3 text-right whitespace-nowrap">{m.kind === "proxy" ? <Tip text="A stand-in stat, so it counts half.">{m.w / 2}</Tip> : m.w}</td>
              <td className="hidden pl-3 text-right whitespace-nowrap text-muted sm:table-cell">{latest?.values[m.id] != null ? rawValue(m.id, latest.values[m.id]) : ""}</td>
              <td className="pl-4">{m.id === "honors" ? (p.honors.length ? `First team, ${p.honors.join(" and ")}` : "None") : <Bar value={p.pcts[m.id]} color={mark(p.pos)} />}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {missing.length > 0 && (
        <div className="mt-4 rounded-lg p-3 text-sm hatched">
          <div className="rounded bg-card p-3">
            <p className="font-semibold">{filled == null || missing.every((m) => m.kind === "combine") && !meta.tested_class ? "Not measured yet, so not counted" : `Not measured, so counted as average (${filled})`}</p>
            <ul className="mt-1 grid gap-x-6 sm:grid-cols-2">
              {missing.map((m) => (
                <li key={m.id} className="flex justify-between gap-3 border-t border-line py-1.5">
                  <Tip text={m.tip}>{m.label} ({m.w})</Tip>
                  <span className="text-right text-muted">{m.kind === "combine" && Object.keys(p.drills).length ? "Did not test" : WAIT[m.kind]}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
      {filled != null && !meta.tested_class && <p className="mt-3 text-sm"><b className="font-semibold">Treat this grade as rough.</b> Until the combine it rests only on honors, age and weight, so a young, heavy lineman nobody is talking about can score very high.</p>}
      <p className="mt-3 text-sm text-muted">
        Weighted average {p.raw_score?.toFixed(1) ?? "–"}, then compared with {isSpecialist(p.pos) ? "those" : "drafted"} players graded the same way.{" "}
        <a className="underline" href={link("lab", p.pos)}>Change the weights</a>
      </p>
      {p.stats.length > 1 && have.some((m) => p.stats.some((s) => s.values[m.id] != null)) && (
        <details className="mt-3 text-sm">
          <summary className="min-h-8 font-medium">All seasons</summary>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full">
              <thead><tr className="text-left text-xs text-muted"><th scope="col" className="pb-1 font-medium">Measure</th>{p.stats.map((s) => <th key={s.season} scope="col" className="pb-1 pl-4 text-right font-medium">{s.season}</th>)}</tr></thead>
              <tbody>
                {have.filter((m) => p.stats.some((s) => s.values[m.id] != null)).map((m) => (
                  <tr key={m.id} className="border-t border-line">
                    <th scope="row" className="py-1.5 text-left font-normal">{metricLabel(meta, p.pos, m.id)}</th>
                    {p.stats.map((s) => <td key={s.season} className="pl-4 text-right whitespace-nowrap">{s.values[m.id] != null ? rawValue(m.id, s.values[m.id]) : "–"}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </Card>
  );
}

function Trial({ p }: { p: Profile }) {
  const { meta } = useStore();
  const metrics = meta.trial[p.pos];
  if (!p.trial || !metrics) return null;
  return (
    <Card title={`Trial grade: ${shownGrade(p.trial.grade)}`} note="A newer way to grade this position. It has not beaten the grade above on enough past drafts, so it does not move the board.">
      <table className="w-full text-sm">
        <tbody>
          {metrics.filter((m) => m.kind !== "combine" || p.trial!.pcts[m.id] != null).map((m) => (
            <tr key={m.id} className="border-t border-line first:border-0">
              <th scope="row" className="py-2 text-left font-normal"><Tip text={m.tip}>{m.label}</Tip></th>
              <td className="pl-3 text-right">{m.w}</td>
              <td className="w-2/5 pl-4">{p.trial!.pcts[m.id] != null ? <Bar value={p.trial!.pcts[m.id]} color={mark(p.pos)} /> : <span className="text-muted">No data, counts as average</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

/** Numbers that describe a lineman's team more than him. */
function Around({ p }: { p: Profile }) {
  const { meta } = useStore();
  const items = (meta.background[p.pos] ?? []).filter((m) => p.pcts[m.id] != null);
  const starts = p.starts.filter((s) => s.lineups > 0);
  if (!items.length && !starts.length) return null;
  const latest = p.stats.at(-1);
  return (
    <Card title="The line around him" note="Not part of the grade. On past drafts these numbers said nothing about who became an NFL starter.">
      <table className="w-full text-sm">
        <tbody>
          {items.map((m) => (
            <tr key={m.id} className="border-t border-line first:border-0">
              <th scope="row" className="py-2 text-left font-normal"><Tip text={m.tip}>{m.label}</Tip></th>
              <td className="pl-3 text-right whitespace-nowrap text-muted">{latest?.values[m.id] != null ? rawValue(m.id, latest.values[m.id]) : ""}</td>
              <td className="w-2/5 pl-4"><Bar value={p.pcts[m.id]} color={mark(p.pos)} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      {starts.map((s) => (
        <p key={s.season} className="mt-2 text-sm">{s.season}: started {s.starts} of the {s.lineups} games where his team's lineup was recorded.</p>
      ))}
    </Card>
  );
}

function Fits({ p }: { p: Profile }) {
  const { teams, meta } = useStore();
  if (p.draft_year > meta.draft_year) return null;
  return (
    <Card title="Best team fits" note="Picks where he is likely to still be there.">
      {p.team_fits.length ? (
        <ul>
          {p.team_fits.map((f) => (
            <li key={f.team} className="border-t border-line py-2 first:border-0 first:pt-0">
              <div className="flex items-center justify-between gap-2">
                <a href={link("team", f.team)} className="font-semibold hover:underline">{teams.find((t) => t.abbr === f.team)!.name}</a>
                <Score value={f.score} />
              </div>
              <p className="text-sm text-muted">Pick {f.pick}, {pct(f.avail)} chance he is there{f.label && `. ${f.label}`}</p>
              <p className="text-sm text-muted"><Tip text={TIP.need}>Need</Tip> {f.need}, <Tip text={TIP.match}>archetype match</Tip> {f.match}</p>
            </li>
          ))}
        </ul>
      ) : <p className="text-muted">No team has a pick where he is a realistic fit.</p>}
    </Card>
  );
}

function Similar({ p }: { p: Profile }) {
  if (!p.similar.length) return null;
  return (
    <Card title={isSpecialist(p.pos) ? "NFL players with similar numbers" : "Drafted players with similar numbers"} note={`Matched on the same percentiles ${isSpecialist(p.pos) ? "when each left college" : "at the time each was drafted"}.`}>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="text-left text-xs text-muted">{["Player", isSpecialist(p.pos) ? "Entered" : "Drafted", "Since then", "Similarity"].map((h) => <th key={h} scope="col" className="pr-3 pb-2 font-medium last:pr-0 last:text-right">{h}</th>)}</tr></thead>
          <tbody>
            {p.similar.map((s) => (
              <tr key={s.name + s.season} className="border-t border-line">
                <td className="py-2 pr-3"><b className="font-semibold">{s.name}</b><span className="block text-xs text-muted">{s.school}</span></td>
                <td className="pr-3">{s.season}, {s.pick ? `pick ${s.pick}` : "undrafted"}<span className="block text-xs text-muted">{s.team}</span></td>
                <td className="pr-3">{s.outcome}</td>
                <td className="text-right font-semibold">{s.similarity}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function Measurements({ p }: { p: Profile }) {
  const tested = Object.keys(p.drills).length > 0;
  return (
    <Card title="Physical profile">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
        <div className="col-span-2 flex justify-between"><dt className="text-muted">Height and weight</dt><dd className="font-semibold">{size(p)}</dd></div>
        <div className="col-span-2"><dt className="text-muted">Size for the position</dt><dd><Bar value={p.pcts.size} color={mark(p.pos)} /></dd></div>
        {tested && DRILLS.map(([id, label, unit]) => (
          <div key={id} className="col-span-2 flex justify-between"><dt className="text-muted">{label}</dt><dd className="font-semibold">{p.drills[id] != null ? `${p.drills[id]}${unit}` : "Did not test"}</dd></div>
        ))}
      </dl>
      {!tested && !isSpecialist(p.pos) && <p className="mt-3 text-sm text-muted">Arm length, hand size, the 40 and jumps come from the combine in March.</p>}
      <h3 className="mt-4 text-sm font-semibold">Career</h3>
      <ul className="mt-1 text-sm">
        {p.seasons.map((s) => <li key={s.season} className="flex justify-between border-t border-line py-1"><span>{s.season}, {s.school}</span><span className="text-muted">{s.games != null && `${s.games} games`}</span></li>)}
      </ul>
      {p.stars != null && <p className="mt-2 text-sm text-muted">{p.stars}-star recruit in {p.hs_year}.{p.draft_year > 2027 ? "" : " Not part of the grade."}</p>}
      {p.pos_source && <p className="mt-1 text-xs text-muted">Position from {SOURCE[p.pos_source] ?? p.pos_source}{p.pos_listed && p.pos_listed !== p.pos && `. His school lists him as ${p.pos_listed}`}.{p.pos_alt && ` He may play ${POS_NAME[p.pos_alt].toLowerCase()} instead.`}</p>}
    </Card>
  );
}

function Notes({ id }: { id: string }) {
  const [note, setNote] = useSaved<{ grade: string; text: string }>(`note:${id}`, { grade: "", text: "" });
  return (
    <Card title="My notes" note="Saved in this browser only. They never change the grade.">
      <label className="grid gap-1 text-sm">
        My grade, 0 to 100
        <input type="number" min={0} max={100} inputMode="numeric" className={`${field} w-28`} value={note.grade} onChange={(e) => setNote({ ...note, grade: e.target.value })} />
      </label>
      <label className="mt-3 grid gap-1 text-sm">
        Notes
        <textarea rows={4} className="rounded-lg border border-line bg-card p-3 text-base sm:text-sm" value={note.text} onChange={(e) => setNote({ ...note, text: e.target.value })} />
      </label>
    </Card>
  );
}
