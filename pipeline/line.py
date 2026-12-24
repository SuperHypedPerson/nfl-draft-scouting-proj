"""Inputs that come from rosters and team totals instead of plays credited to one player."""
from collections import defaultdict

import polars as pl

from .sources import college


def starts(seasons, current):
    """Starts by athlete over the given seasons. ESPN has complete lineups only from 2025."""
    out = defaultdict(int)
    for y in seasons:
        g = pl.scan_parquet(college("game_rosters", y, current)).select("athlete_id", "game_id", "starter").collect()
        for a, n in g.filter(pl.col("starter") == True).group_by("athlete_id").agg(pl.col("game_id").n_unique()).iter_rows():  # noqa: E712
            out[a] += n
    return dict(out)


def lineups(seasons, current, full=20):
    """{athlete: {season: (starts, his team's games with a recorded lineup)}}. Many games have no lineup, so a raw count misleads."""
    out = defaultdict(dict)
    for y in seasons:
        g = pl.scan_parquet(college("game_rosters", y, current)).select("athlete_id", "team_id", "game_id", "starter").collect().with_columns(
            pl.col("starter").fill_null(False))
        known = g.group_by("team_id", "game_id").agg(n=pl.col("starter").sum()).filter(pl.col("n") >= full).select("team_id", "game_id")
        games = dict(known.group_by("team_id").agg(pl.len()).iter_rows())
        for a, t, n in g.group_by("athlete_id", "team_id").agg(pl.len()).select("athlete_id", "team_id", pl.lit(0)).iter_rows():
            out[a][y] = (0, max(games.get(t, 0), out[a].get(y, (0, 0))[1]))
        for a, n in g.join(known, on=["team_id", "game_id"]).filter("starter").group_by("athlete_id").agg(pl.col("game_id").n_unique()).iter_rows():
            out[a][y] = (n, out[a][y][1])
    return dict(out)


def regular(seasons, rule):
    """Did he start often enough to grade? Players whose teams never reported lineups get the benefit of the doubt."""
    started, known = (sum(x) for x in zip(*seasons.values())) if seasons else (0, 0)
    return known < rule["min_lineups"] or started >= rule["regular"] * known


def line_features(people, team_line, penalties, seasons):
    """Give linemen their team's results, and count penalties per game for everyone."""
    team = {(r["team"], r["season"]): r for r in team_line.iter_rows(named=True)}
    pen = {(a, y): n for a, n, y in penalties.select("athlete", "pen", "season").iter_rows()}
    rows = []
    for a, p in people.items():
        for y, r in p["years"].items():
            games = r["games_rostered"] or 0
            if y not in seasons or games < 5:
                continue
            rows.append((a, "penalties", pen.get((a, y), 0) / games, float(games), y))
            t = team.get((r["team_id"], y))
            if t and p.get("pos") in ("OT", "IOL"):
                rows.append((a, "team_sack_rate", t["team_sack_rate"], float(games), y))
                rows.append((a, "team_line_yards", t["team_line_yards"], float(games), y))
    return pl.DataFrame(rows, schema=["athlete", "metric", "value", "n", "season"], orient="row")
