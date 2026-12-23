export type Pos = "QB" | "RB" | "WR" | "TE" | "OT" | "IOL" | "EDGE" | "IDL" | "LB" | "CB" | "S" | "K" | "P";
export type Kind = "direct" | "proxy" | "combine" | "film";

export interface Metric {
  id: string;
  label: string;
  w: number;
  group: string;
  kind: Kind;
  low?: boolean;
  ideal?: string;
  /** Keeps its share of the grade even while combine numbers are missing. */
  fixed?: boolean;
  /** The season stat behind a career average. */
  career?: string;
  tip: string;
}

/** Shown on the profile, never in the grade. */
export interface Background {
  id: string;
  label: string;
  low?: boolean;
  tip: string;
}

export interface Archetype {
  means: string;
  like: string;
  traits: [metric: string, target: number, weight: number, standIn?: string][];
}

export interface BoardPlayer {
  id: string;
  name: string;
  pos: Pos;
  school: string;
  draft_year: number;
  status: "Declared" | "Returning" | "Eligible" | "Underclassman";
  grade: number | null;
  lo: number | null;
  hi: number | null;
  board: number | null;
  rank: number | null;
  pos_rank: number | null;
  tier: number | null;
  coverage: number;
  confidence: "High" | "Medium" | "Low";
  archetype: string[] | null;
  fit: number | null;
  edp: number | null;
  mocks: number;
  gap: number | null;
  height_in: number | null;
  weight_lb: number | null;
  years_out: number;
  fits: Record<string, number>;
  pcts: Record<string, number>;
  change?: number;
  /** The other position he may play, graded too. The board ranks him on the lower of the two. */
  alt?: { pos: Pos; grade: number; coverage: number; board: number; pcts: Record<string, number> };
  /** Kickers and punters only: likely pick (past 257 means probably undrafted), and the two chances behind it. */
  slot?: number;
  draft_chance?: number;
  nfl_chance?: number;
}

export interface TeamFit extends Target {
  team: string;
  pick: number;
  round: number;
}

export interface Profile extends Omit<BoardPlayer, "fits"> {
  raw_score: number | null;
  current_grade: number | null;
  earliest_draft: number;
  latest_draft: number;
  jersey: string | null;
  pos_source: string | null;
  pos_listed: string | null;
  pos_alt: Pos | null;
  pos_confidence: "high" | "low";
  /** Seasons he made a first-team All-America list. Kept for linemen only. */
  honors: number[];
  /** A lineman who has started too rarely to grade. */
  benched: boolean;
  /** A grade under test, which moves nothing on the board. */
  trial: { grade: number; coverage: number; pcts: Record<string, number> } | null;
  /** Linemen only: starts, and how many of the team's games had a recorded lineup. */
  starts: { season: number; starts: number; lineups: number }[];
  stars: number | null;
  recruit_grade: number | null;
  hs_year: number;
  seasons: { season: number; school: string; jersey: string | null; games: number | null }[];
  fits: { name: string; fit: number; measured: number; estimated: boolean }[];
  trend: { season: number; grade: number }[];
  stats: { season: number; values: Record<string, number> }[];
  drills: Record<string, number>;
  team_fits: TeamFit[];
  similar: {
    name: string;
    season: number;
    round: number | null;
    pick: number | null;
    team: string;
    school: string;
    similarity: number;
    outcome: string;
  }[];
  starter_chance: number | null;
  mock_range: [number, number] | null;
  status_source: string | null;
}

export interface Need {
  need: number;
  raw: number;
  inputs: Record<string, number>;
  starters: { name: string; share: number; age: number | null; through: number | null; quality: number | null }[];
}

export interface Target {
  id: string;
  score: number;
  avail: number;
  label: "" | "Target" | "Trade up" | "Reach" | "Can wait";
  need: number;
  match: number;
  value: number;
}

/** A pick in a later draft. There is no order yet, so it has no number. */
export interface FuturePick {
  round: number;
  original: string;
  owner: string;
  /** Empty for a regular pick. "special" is the extra third-round pick for losing a minority coach or executive. */
  comp: "" | "projected" | "awarded" | "special";
  /** Who the team lost to earn a compensatory pick, where that is clear. */
  player: string;
  note: string;
  source: string;
}
export interface Pick extends FuturePick {
  overall: number;
  targets: Target[];
}

export interface Team {
  abbr: string;
  name: string;
  record: string;
  coach: string;
  needs: Record<Pos, Need>;
  demand: Record<Pos, { shares: Record<string, number>; provisional: boolean; seasons: number; signed: string[] }>;
  picks: Pick[];
  future: { year: number; owned: FuturePick[]; sent: FuturePick[] }[];
}

/** What the league did with kickers or punters, and how the grade did against it. */
export interface SpecialistRecord {
  pos: Pos;
  n: number;
  drafted: number;
  drafted_auc: number;
  nfl: number;
  nfl_auc: number;
  picked: number;
  classes: number;
  first_three_rounds: number;
  earliest: number;
  median_pick: number;
  regulars: number;
  regulars_undrafted: number;
  lasted: number;
  lasted_n: number;
  lasted_auc: number | null;
}

/** One test of a grade: 0.50 is a coin flip. "new" is the grade in use unless `passes` is false. */
export interface RecordTest {
  n: number;
  starters: number;
  slot: number;
  new_before: number;
  new_after: number;
  old_before?: number;
  old_after?: number;
}

export interface GradeRecord {
  pos: Pos;
  full: RecordTest;
  early: RecordTest;
  passes?: boolean;
}

export interface Meta {
  season: number;
  draft_year: number;
  generated: string;
  data_date: string;
  nfl_through: string;
  versions: Record<string, string>;
  positions: Record<Pos, Metric[]>;
  /** Positions where a missing input counts as this percentile. */
  fill: Partial<Record<Pos, number>>;
  background: Partial<Record<Pos, Background[]>>;
  trial: Partial<Record<Pos, Metric[]>>;
  archetypes: Record<Pos, Record<string, Archetype>>;
  extra_labels: Record<string, string>;
  /** Kickers and punters are placed by draft chance, so they have no position value or trust. */
  position_value: Partial<Record<Pos, number>>;
  board_value: { grade: number; position: number };
  trust: Partial<Record<Pos, number>>;
  full_coverage: number;
  availability: Record<string, number>;
  targeting: {
    weights: { need: number; match: number; grade: number; value: number };
    sigma: number;
    thin_sigma: number;
    min_mocks: number;
    unlisted: number;
    specialist_sigma: number;
    no_reach_after: number;
  };
  model_report: (Record<string, number> & { pos: string })[];
  record: GradeRecord[];
  tested_class: boolean;
  specialists: SpecialistRecord[];
  test_classes: number[];
  mocks: [source: string, author: string, date: string, url: string][];
}

export interface Matrix {
  players: string[];
  scores: Record<string, number[]>;
}

export type Reference = Record<Pos, { metrics: string[]; rows: (number | null)[][] }>;
