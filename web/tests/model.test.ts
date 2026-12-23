import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { available, boardValue, gradeWith, pickTargets, rawScore, teamNeeds } from "../src/lib/model.ts";
import type { BoardPlayer, Meta, Pos, Reference, Target, Team } from "../src/lib/types.ts";

const read = (name: string) => JSON.parse(readFileSync(new URL(`../public/data/${name}`, import.meta.url), "utf8"));
const meta: Meta = read("meta.json");
const players: BoardPlayer[] = read("board.json").players;
const teams: Team[] = read("teams.json");
const reference: Reference = read("reference.json");
const now = players.filter((p) => p.draft_year === meta.draft_year);

function bar(pos: Pos) {
  const metrics = meta.positions[pos];
  const weights = Object.fromEntries(metrics.map((m) => [m.id, m.w]));
  const { metrics: ids, rows } = reference[pos];
  const raws = rows.map((r) => rawScore(metrics, weights, meta.availability, Object.fromEntries(ids.map((id, i) => [id, r[i]])), meta.fill[pos])!);
  return { metrics, weights, raws: raws.sort((a, b) => a - b) };
}

test("the weight lab's default weights give the pipeline's grades and board values", () => {
  const bars = new Map<Pos, ReturnType<typeof bar>>();
  for (const p of now) {
    if (p.grade === null || Object.keys(p.pcts).some((k) => meta.positions[p.pos].find((m) => m.id === k)?.kind === "combine")) continue;
    if (!bars.has(p.pos)) bars.set(p.pos, bar(p.pos));
    const b = bars.get(p.pos)!;
    const grade = gradeWith(rawScore(b.metrics, b.weights, meta.availability, p.pcts, meta.fill[p.pos])!, b.raws);
    assert.ok(Math.abs(grade - p.grade) < 2.5, `${p.name}: ${grade} against ${p.grade}`);
    // Kickers and punters are placed by draft chance instead.
    if (p.slot == null) assert.ok(Math.abs(boardValue(meta, p, p.grade) - p.board!) < 0.1, p.name);
  }
});

test("an unsure position ranks on the lower of its two grades", () => {
  const unsure = now.filter((p) => p.alt);
  assert.ok(unsure.length > 10);
  for (const p of unsure) assert.ok(p.board! <= p.alt!.board + 0.001, p.name);
});

test("honors keep their share and a gap counts as average", () => {
  const w = Object.fromEntries(meta.positions.OT.map((m) => [m.id, m.w]));
  const raw = (pcts: Record<string, number>) => rawScore(meta.positions.OT, w, meta.availability, pcts, 50)!;
  assert.ok(Math.abs(raw({ honors: 95, youth: 50, weight: 50 }) - 59) < 1e-9);
  assert.ok(Math.abs(raw({ honors: 95 }) - raw({ honors: 95, youth: 50, weight: 50 })) < 1e-9);
});

test("targets match the pipeline for every pick of every team", () => {
  for (const t of teams) {
    const got = pickTargets(meta, t, teamNeeds(t), now);
    t.picks.forEach((pick, i) => {
      // Players tied for the last place in a list can swap in and out on rounding, so a tie with that place counts as a match.
      const later = (x: Target) => x.label === "Can wait" || x.label === "Reach";
      const last = (x: Target) => Math.min(...got[i].filter((y) => later(y) === later(x) && y.label !== "Trade up").map((y) => y.score));
      const same = pick.targets.filter((x) => {
        const y = got[i].find((g) => g.id === x.id);
        return y ? Math.abs(y.score - x.score) < 0.3 && y.label === x.label : Math.abs(last(x) - x.score) < 0.3;
      });
      assert.ok(same.length >= pick.targets.length - 1, `${t.abbr} pick ${pick.overall}: ${same.length} of ${pick.targets.length}`);
    });
  }
});

test("raising a need raises that position's targets", () => {
  const t = teams[0];
  const isWR = new Set(now.filter((p) => p.pos === "WR").map((p) => p.id));
  const count = (need: number) => pickTargets(meta, t, { ...teamNeeds(t), WR: need }, now).flat().filter((x) => isWR.has(x.id)).length;
  assert.ok(count(100) > count(0));
});

test("a kicker's availability comes from his draft chance", () => {
  const kickers = now.filter((p) => p.draft_chance != null);
  assert.ok(kickers.length > 10);
  for (const p of kickers) assert.ok(Math.abs(1 - available(meta, p, 257.5) - p.draft_chance!) < 0.005, p.name);
});
