// The parts of the pipeline's maths that the browser reruns: the weight lab, need sliders and the mock draft.
// tests/model.test.ts checks them against the pipeline's own output.
import type { BoardPlayer, Meta, Metric, Pos, Target, Team } from "./types.ts";

const clip = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x));

/** Mid-rank percentile, 1 to 99. `sorted` must be ascending. */
export function percentile(value: number, sorted: number[]) {
  let below = 0;
  let upTo = 0;
  for (const x of sorted) {
    if (x < value) below++;
    if (x <= value) upTo++;
  }
  return clip((100 * (below + upTo)) / 2 / sorted.length, 1, 99);
}

export type Weights = Record<string, number>;

/**
 * With `fill` (meta.fill[pos]) a missing input counts as that percentile. Combine rows then drop out, as they do in the
 * pipeline before the combine, and a "fixed" row keeps its share of the whole.
 */
export function rawScore(metrics: Metric[], weights: Weights, availability: Record<string, number>, pcts: Record<string, number | null | undefined>, fill?: number) {
  if (fill != null) {
    const sum = (ms: Metric[], value: (m: Metric) => number) => ms.reduce((s, m) => s + (weights[m.id] ?? 0) * value(m), 0);
    const points = (m: Metric) => pcts[m.id] ?? fill;
    const use = metrics.filter((m) => m.kind === "combine" || availability[m.kind]);
    const fixed = use.filter((m) => m.fixed);
    const rest = use.filter((m) => !m.fixed && m.kind !== "combine");
    const total = sum(use, () => 1);
    const open = sum(rest, () => 1);
    if (!open) return sum(fixed, () => 1) ? sum(fixed, points) / sum(fixed, () => 1) : null;
    return sum(fixed, points) / total + ((1 - sum(fixed, () => 1) / total) * sum(rest, points)) / open;
  }
  let num = 0;
  let den = 0;
  for (const m of metrics) {
    const p = pcts[m.id];
    const w = (weights[m.id] ?? 0) * (m.kind === "combine" ? 1 : (availability[m.kind] ?? 0));
    if (p == null || !w) continue;
    num += w * p;
    den += w;
  }
  return den ? num / den : null;
}

/** 80 means better than 80% of drafted players at the position, graded with the same weights. */
export function gradeWith(raw: number, bar: number[]) {
  return clip(percentile(raw, bar) + (raw - 50) / 100, 1, 99.9);
}

/** Not for kickers and punters, whose place on the board comes from their draft chance. An unsure position ranks on the lower of its two grades. */
export function boardValue(meta: Meta, p: Pick<BoardPlayer, "pos" | "coverage" | "alt">, grade: number): number {
  if (p.alt) return Math.min(boardValue(meta, { pos: p.pos, coverage: p.coverage }, grade), boardValue(meta, { pos: p.alt.pos, coverage: p.alt.coverage }, p.alt.grade));
  const trust = Math.min(meta.trust[p.pos]!, p.coverage / meta.full_coverage);
  return meta.board_value.grade * (50 + trust * (grade - 50)) + meta.board_value.position * meta.position_value[p.pos]!;
}

function normalCdf(z: number) {
  // Abramowitz and Stegun 7.1.26, error under 0.0000002
  const t = 1 / (1 + 0.3275911 * Math.abs(z / Math.SQRT2));
  const y = ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t;
  const erf = 1 - y * Math.exp((-z * z) / 2);
  return z >= 0 ? (1 + erf) / 2 : (1 - erf) / 2;
}

export function expectedPick(meta: Meta, p: BoardPlayer) {
  const { sigma, thin_sigma, min_mocks, unlisted, specialist_sigma } = meta.targeting;
  if (p.slot != null && !p.mocks) return { edp: p.slot, sigma: specialist_sigma };
  return { edp: p.edp ?? Math.max(unlisted, p.rank ?? unlisted), sigma: p.mocks >= min_mocks ? sigma : thin_sigma };
}

/** Chance that a player is still on the board at a pick. */
export function available(meta: Meta, p: BoardPlayer, pick: number) {
  const { edp, sigma } = expectedPick(meta, p);
  return 1 - normalCdf((Math.log(Math.max(pick - 0.5, 0.5)) - Math.log(edp)) / sigma);
}

export type Needs = Record<Pos, number>;

export function teamNeeds(team: Team): Needs {
  return Object.fromEntries(Object.entries(team.needs).map(([k, v]) => [k, v.need])) as Needs;
}

export function targetScore(meta: Meta, team: Team, needs: Needs, p: BoardPlayer) {
  const shares = Object.entries(team.demand[p.pos].shares).filter(([a]) => a in p.fits);
  const total = shares.reduce((s, [, v]) => s + v, 0);
  const match = total ? shares.reduce((s, [a, v]) => s + v * p.fits[a], 0) / total : 50;
  const value = clip(50 + 50 * Math.log2(expectedPick(meta, p).edp / p.rank!), 0, 100);
  const need = needs[p.pos];
  const w = meta.targeting.weights;
  return { score: w.need * need + w.match * match + w.grade * p.grade! + w.value * value, need, match, value };
}

/** The pick used to call someone a reach. Most kickers and punters go undrafted, so theirs is capped at the usual pick for a drafted one. */
const reachPick = (meta: Meta, p: BoardPlayer) =>
  Math.min(expectedPick(meta, p).edp, p.slot != null ? meta.targeting.no_reach_after : Infinity);

function label(score: number, avail: number, next: number | null, edp: number, pick: number): Target["label"] {
  if (next !== null && next >= 0.75) return "Can wait";
  if (edp >= Math.max(pick * 1.2, pick + 3) && avail >= 0.75) return "Reach";
  if (score >= 80 && avail < 0.25) return "Trade up";
  if (score >= 70 && avail >= 0.25) return "Target";
  return "";
}

/** Targets for each of a team's picks, in the same order as team.picks. */
export function pickTargets(meta: Meta, team: Team, needs: Needs, players: BoardPlayer[]): Target[][] {
  const scored = players.filter((p) => p.grade !== null).map((p) => ({ p, s: targetScore(meta, team, needs, p) }));
  return team.picks.map((pick, i) => {
    const next = team.picks[i + 1];
    const options: Target[] = [];
    for (const { p, s } of scored) {
      const avail = available(meta, p, pick.overall);
      const tag = label(s.score, avail, next ? available(meta, p, next.overall) : null, reachPick(meta, p), pick.overall);
      if (avail >= 0.1 || tag === "Trade up") options.push({ id: p.id, avail, label: tag, ...s });
    }
    options.sort((a, b) => b.score - a.score);
    const later = (o: Target) => o.label === "Can wait" || o.label === "Reach";
    const here = options.filter((o) => !later(o) && o.label !== "Trade up").slice(0, 7);
    const rest = options.filter(later).slice(0, Math.max(2, 5 - here.length));
    const up = i === 0 ? options.filter((o) => o.label === "Trade up").slice(0, 2) : [];
    return [...here, ...rest, ...up];
  });
}

/** One simulated pick. Clubs take the best fit among players who are due to go around now, with some luck. */
export function simulatePick(meta: Meta, team: Team, needs: Needs, pool: BoardPlayer[], pick: number, random: () => number) {
  const due = pool.filter((p) => expectedPick(meta, p).edp <= pick * 1.35 + 3);
  const from = due.length >= 3 ? due : [...pool].sort((a, b) => expectedPick(meta, a).edp - expectedPick(meta, b).edp).slice(0, 3);
  const rate = (p: BoardPlayer) =>
    targetScore(meta, team, needs, p).score + 25 * (1 - available(meta, p, pick)) + 12 * (random() + random() + random() - 1.5);
  return from.map((p) => ({ p, r: rate(p) })).reduce((a, b) => (b.r > a.r ? b : a)).p;
}
