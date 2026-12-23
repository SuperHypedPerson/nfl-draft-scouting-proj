"""Kickers and punters: their own numbers, who reached the NFL, and how likely a draft pick really is.

Few of them are drafted, so the bar is every college kicker or punter who reached an NFL game, drafted or not.
Every rate is measured against what an average college specialist did from the same distance or field position.
"""
import math
from statistics import NormalDist

import numpy as np
import polars as pl
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from .sources import college, nfl, nfl_kicks

POSITIONS = ("K", "P")
PLAYS = ["game_id", "fg_attempt", "fg_made", "yds_fg", "fg_kicker_player_id", "fake_fg", "punt", "punt_blocked", "fake_punt",
         "yds_punted", "yds_punt_return", "punt_tb", "punter_player_id", "start.yardsToEndzone", "kickoff_play", "kickoff_onside",
         "kickoff_tb", "kickoff_player_id"]


def _above_curve(x, y, degree=4):
    """How far each result is above the average result from the same spot."""
    x = (np.asarray(x, float) - 50) / 50
    y = np.asarray(y, float)
    return y - np.polyval(np.polyfit(x, y, degree), x)


def _rows(df, key, metrics, season):
    """metrics: {name: (value column, optional filter)}. Returns the long format the scorer reads."""
    out = []
    for name, (col, only) in metrics.items():
        d = df if only is None else df.filter(only)
        out.append(d.group_by(pl.col(key).cast(pl.Int64).alias("athlete")).agg(
            value=pl.col(col).cast(pl.Float64).mean(), n=pl.len().cast(pl.Float64)).with_columns(metric=pl.lit(name)))
    return pl.concat(out).drop_nulls().select("athlete", "metric", "value", "n", season=pl.lit(season, pl.Int64))


def _volume(df, key, name, season):
    return df.group_by(pl.col(key).cast(pl.Int64).alias("athlete")).agg(value=pl.len().cast(pl.Float64)).select(
        "athlete", metric=pl.lit(name), value="value", n="value", season=pl.lit(season, pl.Int64))


def features(season, current):
    p = pl.scan_parquet(college("pbp", season, current)).select(PLAYS).collect()
    on = lambda c: pl.col(c).cast(pl.Float64, strict=False).fill_null(0) > 0

    fg = p.filter(on("fg_attempt") & ~on("fake_fg") & pl.col("fg_kicker_player_id").is_not_null() & pl.col("yds_fg").is_between(17, 75))
    d = fg["yds_fg"].to_numpy().astype(float)
    made = fg["fg_made"].fill_null(False).to_numpy().astype(int)
    X = np.column_stack([d / 10, (d / 10) ** 2])
    expected = LogisticRegression(max_iter=2000).fit(X, made).predict_proba(X)[:, 1]
    fg = fg.with_columns(over=pl.Series(made - expected), made=pl.Series(made))
    out = [_rows(fg, "fg_kicker_player_id", {
        "fg_over": ("over", None), "fg_long": ("over", pl.col("yds_fg") >= 45), "fg_short": ("over", pl.col("yds_fg") < 40),
        "fg_pct": ("made", None)}, season)]
    out.append(_volume(fg, "fg_kicker_player_id", "career_fg", season))

    ko = p.filter(on("kickoff_play") & ~on("kickoff_onside") & pl.col("kickoff_player_id").is_not_null())
    out.append(_rows(ko, "kickoff_player_id", {"touchback": ("kickoff_tb", None)}, season))

    # Extra points come from box scores, because older play files rarely name the kicker.
    box = pl.read_parquet(college("box", season, current)).filter(pl.col("category") == "kicking")
    parts = pl.col("extraPointsMade/extraPointAttempts").str.split("/")
    xp = box.select(athlete="athlete_id", m=parts.list.get(0, null_on_oob=True).cast(pl.Float64, strict=False),
                    n=parts.list.get(1, null_on_oob=True).cast(pl.Float64, strict=False)).group_by("athlete").agg(pl.col("m", "n").sum())
    out.append(xp.filter(pl.col("n") > 0).select(pl.col("athlete").cast(pl.Int64), metric=pl.lit("xp_pct"), value=pl.col("m") / pl.col("n"),
                                                 n="n", season=pl.lit(season, pl.Int64)))

    pu = p.filter(on("punt") & ~on("punt_blocked") & ~on("fake_punt") & pl.col("punter_player_id").is_not_null()
                  & pl.col("yds_punted").is_between(1, 99) & pl.col("start.yardsToEndzone").is_between(25, 99))
    spot = pl.col("start.yardsToEndzone")
    back = pl.col("yds_punt_return").fill_null(0)
    pu = pu.with_columns(gross=pl.col("yds_punted"), ret=back, tb=on("punt_tb").cast(pl.Float64), spot=spot).with_columns(
        net=pl.when(on("punt_tb")).then(spot - 20).otherwise(pl.col("yds_punted") - back)).with_columns(
        in20=((spot - pl.col("net") < 20) & ~on("punt_tb")).cast(pl.Float64), returned=(back != 0).cast(pl.Float64))
    pu = pu.with_columns(*[pl.Series(f"{c}_over", _above_curve(pu["spot"], pu[c])) for c in ("net", "gross", "in20", "tb", "ret", "returned")])
    out.append(_rows(pu, "punter_player_id", {
        "net_over": ("net_over", None), "gross_over": ("gross_over", None), "pin": ("in20_over", pl.col("spot") <= 65),
        "punt_tb": ("tb_over", pl.col("spot") <= 65), "returns": ("ret_over", None), "return_rate": ("returned_over", None),
        "net_avg": ("net", None), "gross_avg": ("gross", None)}, season))
    out.append(_volume(pu, "punter_player_id", "career_punts", season))
    return pl.concat(out)


def add_positions(people, feats):
    """Some rosters list a punter as a kicker, or the reverse. What he did last settles it."""
    count = {(a, m, y): v for a, m, v, _, y in feats.filter(pl.col("metric").is_in(["career_fg", "career_punts"])).iter_rows()}
    for a, p in people.items():
        if p.get("pos") in POSITIONS and p["pos_source"] != "nfl":
            for y in sorted(p["years"], reverse=True):
                kicks, punts = count.get((a, "career_fg", y), 0), count.get((a, "career_punts", y), 0)
                if kicks or punts:
                    pos = "P" if punts > 2 * kicks else "K"
                    if pos != p["pos"]:
                        p["pos"], p["pos_source"] = pos, "what he did in games"
                    break


def alumni(people, drafted, season):
    """College kickers and punters who were drafted or played in an NFL game since 2019: {athlete: row}.

    The row looks like a draft row. Undrafted players have no round or pick, and their year is the spring after college.
    """
    snaps = pl.concat([nfl("snaps", y).select("season", "game_type", "pfr_player_id", "position", "team", "st_snaps", "week")
                       for y in range(2019, season + 1)], how="vertical_relaxed")
    snaps = snaps.filter((pl.col("game_type") == "REG") & pl.col("position").is_in(POSITIONS) & (pl.col("st_snaps") > 0)).sort("season", "week")
    played = {r["pfr_player_id"]: r for r in snaps.group_by("pfr_player_id").agg(
        games=pl.len(), first=pl.col("season").min(), team=pl.col("team").first(), pos=pl.col("position").mode().sort().first()).iter_rows(named=True)}
    out = {a: r | {"games": played.get(r["pfr_player_id"], {}).get("games", 0)} for a, r in drafted.items() if r["pos"] in POSITIONS}
    for r in nfl("players").select("pfr_id", "espn_id", "display_name", "draft_pick").iter_rows(named=True):
        a = int(r["espn_id"]) if r["espn_id"] and str(r["espn_id"]).isdigit() else None
        g = played.get(r["pfr_id"])
        if g and a in people and a not in out and r["draft_pick"] is None and 2018 <= people[a]["last_season"] < season:
            out[a] = {"season": people[a]["last_season"] + 1, "round": None, "pick": None, "team": g["team"], "pos": g["pos"],
                      "pfr_player_name": r["display_name"], "pfr_player_id": r["pfr_id"], "games": g["games"]}
    return out


def enough(scorer, aid, through, minimum):
    """Has he kicked or punted often enough in his career for any grade at all?"""
    metric = {"K": "career_fg", "P": "career_punts"}[scorer.people[aid]["pos"]]
    return sum(v for y, (v, _) in scorer.values.get((aid, metric), {}).items() if y <= through) >= minimum[scorer.people[aid]["pos"]]


class Chances:
    """Chance of being drafted, and of playing in the NFL at all, from the grade alone.

    Fitted on every graded FBS kicker or punter who could have entered each draft since 2019, including the ones who
    stayed in school, so the chances for a class add up to about as many specialists as teams really take.
    """

    def __init__(self, scorer, group, season, minimum):
        self.rows = []
        for a, p in scorer.people.items():
            if p.get("pos") not in POSITIONS or not p["fbs"]:
                continue
            for y in range(2018, season):
                if y not in p["years"] or y + 1 < p["hs_year"] + 4 or (p["years"][y]["division"] or "fbs") != "fbs" or not enough(scorer, a, y, minimum):
                    continue
                g = scorer.grade(a, y)
                if g:
                    r = group.get(a)
                    left = r is not None and p["last_season"] == y
                    self.rows.append({"year": y + 1, "pos": p["pos"], "raw": g["raw"], "drafted": int(left and r["pick"] is not None),
                                      "nfl": int(left and r["games"] > 0), "a": a})
        self.models = {(pos, k): self._fit([r for r in self.rows if r["pos"] == pos], k) for pos in POSITIONS for k in ("drafted", "nfl")}

    @staticmethod
    def _fit(rows, k):
        return LogisticRegression().fit([[r["raw"] / 10] for r in rows], [r[k] for r in rows])

    def chance(self, pos, raw, k):
        return float(self.models[pos, k].predict_proba([[raw / 10]])[0, 1])

    def report(self):
        """Each year is predicted from the other years, so no player helps predict himself."""
        out = []
        for pos in POSITIONS:
            rows = [r for r in self.rows if r["pos"] == pos]
            line = {"pos": pos, "n": len(rows), "years": len({r["year"] for r in rows})}
            for k in ("drafted", "nfl"):
                got = []
                for y in sorted({r["year"] for r in rows}):
                    m, te = self._fit([r for r in rows if r["year"] != y], k), [r for r in rows if r["year"] == y]
                    got += list(zip([r[k] for r in te], m.predict_proba([[r["raw"] / 10] for r in te])[:, 1]))
                hit, p = np.array(got).T
                line |= {k: int(hit.sum()), f"{k}_auc": round(float(roc_auc_score(hit, p)), 2), f"{k}_expected": round(float(p.sum()), 1),
                         f"{k}_brier": round(float(np.mean((p - hit) ** 2)), 4)}
            out.append(line)
        return out


def likely_pick(chance, sigma, last_pick=257):
    """The expected pick that makes the app's availability curve give this chance of going before the draft ends."""
    chance = min(max(chance, 0.001), 0.999)
    return last_pick * math.exp(-sigma * NormalDist().inv_cdf(chance))


def nfl_quality(season):
    """Points (kickers) or net yards (punters) above an average NFL kick from the same spot, over this season and last."""
    raw = {}
    k = pl.concat([nfl_kicks(y).with_columns(w=pl.lit(1.0 if y == season else 0.5)) for y in (season - 1, season)], how="vertical_relaxed")
    fg = k.filter((pl.col("field_goal_attempt") == 1) & pl.col("kick_distance").is_not_null() & pl.col("kicker_player_id").is_not_null())
    d = fg["kick_distance"].to_numpy() / 10
    made = (fg["field_goal_result"] == "made").to_numpy().astype(int)
    X = np.column_stack([d, d ** 2])
    fg = fg.with_columns(over=pl.Series(3 * (made - LogisticRegression(max_iter=2000).fit(X, made).predict_proba(X)[:, 1])))
    xp = k.filter((pl.col("extra_point_attempt") == 1) & pl.col("extra_point_result").is_not_null() & pl.col("kicker_player_id").is_not_null())
    good = pl.col("extra_point_result") == "good"
    xp = xp.with_columns(over=good.cast(pl.Float64) - (xp["extra_point_result"] == "good").mean())
    kicks = pl.concat([fg.select("kicker_player_id", "over", "w"), xp.select("kicker_player_id", "over", "w")])
    # Shrunk toward average: one season of kicks says little on its own.
    for i, s, n in kicks.group_by("kicker_player_id").agg((pl.col("over") * pl.col("w")).sum(), pl.col("w").sum()).iter_rows():
        raw["K", i] = s / (n + 60)
    pu = k.filter((pl.col("punt_attempt") == 1) & (pl.col("punt_blocked") != 1) & pl.col("kick_distance").is_not_null() & pl.col("punter_player_id").is_not_null())
    net = (pu["kick_distance"] - pu["return_yards"].fill_null(0) - 20 * pu["touchback"].fill_null(0)).to_numpy()
    pu = pu.with_columns(over=pl.Series(_above_curve(pu["yardline_100"], net)))
    for i, s, n in pu.group_by("punter_player_id").agg((pl.col("over") * pl.col("w")).sum(), pl.col("w").sum()).iter_rows():
        raw["P", i] = s / (n + 60)
    return raw


def history(group, season, report):
    """What the league really does with kickers and punters, for the app and the model report."""
    picks = nfl("draft_picks").filter(pl.col("season").is_between(season - 11, season))
    last = nfl("players").select(pfr_player_id="pfr_id", taken="draft_pick").drop_nulls("pfr_player_id").unique("pfr_player_id", keep="first", maintain_order=True)
    now = nfl("snaps", season).filter((pl.col("game_type") == "REG") & (pl.col("st_snaps") > 0))
    out = []
    for line in report:
        pos = line["pos"]
        d = picks.filter(pl.col("position") == pos).sort("pick")
        main = now.filter(pl.col("position") == pos).group_by("team", "pfr_player_id").agg(g=pl.len()).sort("g", "pfr_player_id", descending=[True, False]).unique(
            "team", keep="first", maintain_order=True).join(last, on="pfr_player_id", how="left")
        out.append(line | {"picked": d.height, "classes": 12, "first_three_rounds": d.filter(pl.col("round") <= 3).height, "earliest": d["pick"].min(),
                           "median_pick": int(d["pick"].median()), "regulars": main.height, "regulars_undrafted": main["taken"].is_null().sum(),
                           "reached": sum(r["pos"] == pos and r["games"] > 0 for r in group.values()),
                           "reached_undrafted": sum(r["pos"] == pos and r["games"] > 0 and r["pick"] is None for r in group.values())})
    return out


def lasted(scorer, group, season, games=32):
    """Among those who reached the NFL at least four seasons ago: chance the grade ranks one who lasted above one who did not."""
    out = {}
    for pos in POSITIONS:
        rows = [(r["games"] >= games, g["raw"]) for a, r in group.items() if r["pos"] == pos and r["games"] > 0 and r["season"] <= season - 4
                and a in scorer.ref_profiles and (g := scorer.grade(a, r["season"] - 1))]
        hit = [h for h, _ in rows]
        out[pos] = {"lasted_n": len(rows), "lasted": sum(hit), "lasted_auc": round(float(roc_auc_score(hit, [v for _, v in rows])), 2) if 0 < sum(hit) < len(hit) else None}
    return out
