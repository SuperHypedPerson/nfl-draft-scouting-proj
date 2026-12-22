import type { BoardPlayer, Meta, Pos } from "./types";

export const POSITIONS: Pos[] = ["QB", "RB", "WR", "TE", "OT", "IOL", "EDGE", "IDL", "LB", "CB", "S", "K", "P"];
/** Few kickers and punters are drafted, so they are compared with everyone who reached the NFL, drafted or not. */
export const isSpecialist = (pos: Pos) => pos === "K" || pos === "P";

/** Who the percentiles compare a player with, for running text. */
export const peers = (pos: Pos) => (isSpecialist(pos) ? `college ${POS_NAME[pos].toLowerCase()}s who reached the NFL` : `drafted ${POS_NAME[pos].toLowerCase()}s`);

export const POS_NAME: Record<Pos, string> = {
  QB: "Quarterback",
  RB: "Running back",
  WR: "Wide receiver",
  TE: "Tight end",
  OT: "Offensive tackle",
  IOL: "Interior offensive line",
  EDGE: "Edge rusher",
  IDL: "Interior defensive line",
  LB: "Linebacker",
  CB: "Cornerback",
  S: "Safety",
  K: "Kicker",
  P: "Punter",
};

const FAMILY: Record<Pos, string> = {
  QB: "qb", RB: "skill", WR: "skill", TE: "skill", OT: "line-o", IOL: "line-o",
  EDGE: "front", IDL: "front", LB: "lb", CB: "db", S: "db", K: "st", P: "st",
};
export const fill = (pos: Pos) => `var(--${FAMILY[pos]})`;
export const mark = (pos: Pos) => `var(--${FAMILY[pos]}-m)`;

export const TEAM_COLOR: Record<string, string> = {
  ARI: "#97233F", ATL: "#A71930", BAL: "#241773", BUF: "#00338D", CAR: "#0085CA", CHI: "#C83803", CIN: "#FB4F14", CLE: "#FF3C00",
  DAL: "#003594", DEN: "#FB4F14", DET: "#0076B6", GB: "#203731", HOU: "#A71930", IND: "#002C5F", JAX: "#006778", KC: "#E31837",
  LA: "#003594", LAC: "#0080C6", LV: "#A5ACAF", MIA: "#008E97", MIN: "#4F2683", NE: "#C60C30", NO: "#D3BC8D", NYG: "#0B2265",
  NYJ: "#125740", PHI: "#004C54", PIT: "#FFB612", SEA: "#69BE28", SF: "#AA0000", TB: "#D50A0A", TEN: "#4B92DB", WAS: "#5A1414",
};

export const height = (inches: number | null) => (inches == null ? null : `${Math.floor(inches / 12)}'${Math.round(inches % 12)}"`);
export const size = (p: Pick<BoardPlayer, "height_in" | "weight_lb">) =>
  [height(p.height_in), p.weight_lb && `${Math.round(p.weight_lb)} lb`].filter(Boolean).join(", ") || "Size not listed";
export const pct = (x: number) => `${Math.round(100 * x)}%`;
export const signed = (x: number, digits = 0) => {
  const n = Math.abs(x).toFixed(digits);
  return (Number(n) === 0 ? "" : x > 0 ? "+" : "−") + n;
};
/** Ranks deep in the pool rest on tiny differences, so they are shown only as "450+". */
const DEEP = 450;
export const rankText = (rank: number | null) => (rank == null ? "–" : rank > DEEP ? `${DEEP}+` : String(rank));
export const gapText = (p: Pick<BoardPlayer, "gap" | "rank" | "edp">) =>
  p.gap == null ? "–" : p.rank! > DEEP ? `−${Math.floor((DEEP - p.edp!) / 10) * 10}+` : signed(p.gap);
export const shownGrade = (g: number) => Math.min(99, Math.round(g));
export const ordinal = (n: number) => {
  const t = n % 100;
  return `${n}${t > 10 && t < 14 ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th")}`;
};
export const day = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });

const PERCENT = new Set([
  "sack_rate", "deep_rate", "int_rate", "explosive", "success", "workload", "team_share", "fd_td", "behind_line",
  "touchback", "xp_pct", "fg_pct",
  "team_sack_rate", "pressure", "sack_share", "tfl_share", "solo_share",
]);
export function rawValue(id: string, v: number) {
  if (PERCENT.has(id)) return `${(100 * v).toFixed(1)}%`;
  if (id === "cpoe") return `${signed(v, 1)} pts`;
  if (id === "fg_over" || id === "fg_long" || id === "pin" || id === "punt_tb") return `${signed(100 * v, 1)} pts`;
  if (id === "net_over" || id === "gross_over") return `${signed(v, 1)} yds`;
  if (id === "career_fg" || id === "career_punts") return `${Math.round(v)}`;
  if (id === "top40") return `${Math.round(v)} yds a game`;
  if (id === "career_db") return `${Math.round(v)}`;
  return v.toFixed(2);
}

export function metricLabel(meta: Meta, pos: Pos, id: string) {
  return meta.positions[pos].find((m) => m.id === id)?.label ?? meta.extra_labels[id] ?? id;
}

export const TIP = {
  grade: "0 to 100. 80 means better than 80% of players drafted at this position since 2019. For later classes it is a projection. The shaded line is the likely range.",
  board: "The grade pulled toward 50 where the data is thin or past grades at the position have been unreliable, plus the position's value. It sets the rank. Kickers and punters are placed by their chance of being drafted instead.",
  special: "0 to 100. 80 means better than 80% of the college kickers or punters who reached the NFL since 2019, drafted or not.",
  draftChance: "Chance he is drafted, judged from his grade and from who was picked since 2019. About four kickers and punters are drafted in a normal year.",
  nflChance: "Chance he plays in an NFL game, drafted or not. About half of the NFL's regular kickers and punters went undrafted.",
  edp: "Expected draft pick: the average of recent public mock drafts. It never affects the grade.",
  gap: "Expected pick minus board rank. A plus means this board likes him more than the mocks do.",
  confidence: "How much of the position's scoring weight has real data behind it. Most players stay Low until film and combine numbers arrive.",
  coverage: "Share of the position's weight that data filled. A free substitute counts half.",
  archetype: "The style his numbers fit best. Two names mean the fits are within five points.",
  tier: "A new tier starts where the drop to the next player is unusually large.",
  change: "Change in grade from last season to this one.",
  need: "0 to 100, compared with every other position on every team. Built from quality, contracts, depth, age and past investment.",
  match: "How well his archetype fits the kinds of players this team uses at the position.",
  target: "35% need, 25% archetype match, 25% grade, 15% value against the expected pick.",
  avail: "Chance he is still there at this pick, judged from the mock drafts.",
  percentile: "Compared with players drafted at this position since 2019. Higher is always better. Kickers and punters are compared with those who reached the NFL.",
};
