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
