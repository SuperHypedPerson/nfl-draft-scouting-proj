"use client";

import { useStore } from "@/lib/data";
import { day, POS_NAME } from "@/lib/format";
import type { Pos } from "@/lib/types";
import { Card, Page, PosBadge } from "../ui";

export function Model() {
  const { meta } = useStore();
  const [all, ...rows] = meta.model_report;
  const w = meta.targeting.weights;
  const two = (x: number) => x.toFixed(2);
  return (
    <Page title="How it works" intro="What the numbers mean, how often they have been right, and what they cannot see.">
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card title="From stats to a grade">
          <ol className="list-decimal space-y-2 pl-5">
            <li>Each stat is steadied for small samples and compared with other college regulars that season.</li>
            <li>The last three seasons are blended 55, 30 and 15, with credit for tougher schedules.</li>
            <li>The result becomes a percentile against players drafted at the position since 2019.</li>
            <li>Percentiles are weighted by position. A free stand-in for a paid stat counts half, and missing stats are left out, never scored as zero.</li>
            <li>A grade of 80 means better than 80% of drafted players at that position.</li>
          </ol>
          <p className="mt-3">Mock drafts and recruiting never change the grade of a {meta.draft_year} prospect. Recruiting only helps project the younger classes. Injuries and off-field reports are not in the grades at all.</p>
        </Card>
        <Card title="From grade to board and targets">
          <p><b>Board rank</b> is {100 * meta.board_value.grade}% grade and {100 * meta.board_value.position}% position value. The grade is first pulled toward 50 where data is thin or where past grades at the position said little about NFL careers. That is why safeties and corners sit lower here than in most mocks.</p>
          <p className="mt-3"><b>Target score</b> is {100 * w.need}% team need, {100 * w.match}% archetype match, {100 * w.grade}% grade and {100 * w.value}% value against the mock drafts.</p>
          <p className="mt-3"><b>Chance he is there</b> comes from {meta.mocks.length} public mock drafts. It is rough, and rougher for players few of them name.</p>
        </Card>
        <Card className="lg:col-span-2" title="How often it has been right" note={`Trained on earlier classes, then tested on the ${meta.test_classes[0]} to ${meta.test_classes.at(-1)} drafts: did the player become a starter? 0.50 is a coin flip and 1.00 is perfect.`}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-muted">
                  {["Position", "Players tested", "Became starters", "This grade", "NFL draft slot", "Trust on the board"].map((h) => <th key={h} scope="col" className="pr-4 pb-2 font-medium">{h}</th>)}
                </tr>
              </thead>
              <tbody>
                <tr className="h-11 border-t border-line font-semibold"><td>All</td><td>{all.n}</td><td>{all.starters}</td><td>{two(all["Weighted score"])}</td><td>{two(all["Draft slot"])}</td><td /></tr>
                {rows.map((r) => (
                  <tr key={r.pos} className="h-11 border-t border-line">
                    <td className="pr-4"><span className="flex items-center gap-2"><PosBadge pos={r.pos as Pos} /><span className="hidden sm:inline">{POS_NAME[r.pos as Pos]}</span></span></td>
                    <td>{r.n}</td><td>{r.starters}</td><td className="font-semibold">{two(r["Weighted score"])}</td><td>{two(r["Draft slot"])}</td><td>{Math.round(100 * meta.trust[r.pos as Pos]!)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3">NFL teams, who see film, medicals and workouts, still beat this grade. It is most useful at quarterback, running back and linebacker. At safety and corner it has been close to a coin flip.</p>
        </Card>
        <Card className="lg:col-span-2" title="Kickers and punters" note="About half of the NFL's kickers and punters were never drafted, so they are graded and placed differently.">
          <ul className="list-disc space-y-1.5 pl-5">
            <li>Every kick is judged against what an average college kicker or punter did from the same spot. A grade of 80 means better than 80% of those who reached the NFL since 2019, drafted or not.</li>
            <li>The board places them by their chance of being drafted. Anyone unlikely to be picked sits past the last pick, however good his grade.</li>
            <li>Tested on every college kicker and punter since 2019, the grade is good at saying who gets a chance. It says little about who keeps the job, and accuracy on field goals hardly repeats from one college season to the next.</li>
          </ul>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs text-muted">{["Position", "Drafted in 12 years", "Usual pick", "NFL regulars undrafted", "College players tested", "Finds who is drafted", "Finds who reaches the NFL"].map((h) => <th key={h} scope="col" className="pr-4 pb-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>
                {meta.specialists.map((r) => (
                  <tr key={r.pos} className="h-11 border-t border-line">
                    <td className="pr-4"><span className="flex items-center gap-2"><PosBadge pos={r.pos} /><span className="hidden sm:inline">{POS_NAME[r.pos]}</span></span></td>
                    <td>{r.picked}</td><td>{r.median_pick}</td><td>{r.regulars_undrafted} of {r.regulars}</td><td>{r.n}</td><td className="font-semibold">{two(r.drafted_auc)}</td><td className="font-semibold">{two(r.nfl_auc)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-muted">0.50 is a coin flip and 1.00 is perfect. This test covers all of college football, so it is easier than the one above and the two should not be compared.</p>
        </Card>
        <Card title="What free data cannot see">
          <ul className="list-disc space-y-1.5 pl-5">
            <li>Blocks won, separation, coverage, contested catches, drops and missed tackles need film.</li>
            <li>Arm length, hand size and all testing arrive at the combine in March {meta.draft_year}.</li>
            <li>Linemen are judged mostly on results of the whole line. These are the weakest grades here.</li>
            <li>Hang time, holds, snaps, wind and altitude are not in the kicker and punter grades. Long snappers are not ranked.</li>
          </ul>
        </Card>
        <Card title="Mock drafts used">
          <ul className="text-sm">
            {meta.mocks.map(([source, author, date, url]) => (
              <li key={source} className="flex justify-between gap-3 border-t border-line py-1.5 first:border-0"><a className="underline" href={url}>{source}{author && author !== source && `, ${author}`}</a><span className="whitespace-nowrap text-muted">{day(date)}</span></li>
            ))}
          </ul>
          <p className="mt-3 text-xs text-muted">Model versions: positions {meta.versions.positions}, archetypes {meta.versions.archetypes}, teams {meta.versions.teams}. Built {day(meta.generated)}.</p>
        </Card>
      </div>
    </Page>
  );
}
