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

export interface Pick {
  round: number;
  overall: number;
  original: string;
  owner: string;
  note: string;
  source: string;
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

export interface Meta {
  season: number;
  draft_year: number;
  generated: string;
  data_date: string;
  nfl_through: string;
  versions: Record<string, string>;
  positions: Record<Pos, Metric[]>;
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
  specialists: SpecialistRecord[];
  test_classes: number[];
  mocks: [source: string, author: string, date: string, url: string][];
}

export interface Matrix {
  players: string[];
  scores: Record<string, number[]>;
}

export type Reference = Record<Pos, { metrics: string[]; rows: (number | null)[][] }>;
