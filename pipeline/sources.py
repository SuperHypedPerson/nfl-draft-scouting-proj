"""Download and cache the free source files. Nothing here needs a key or a payment.

College: SportsDataverse releases (CC BY 4.0). NFL: nflverse releases (CC BY 4.0).
"""
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import polars as pl
import yaml

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("SCOUT_CACHE", ROOT / ".cache"))
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
NFLV = "https://github.com/nflverse/nflverse-data/releases/download"
FIRST_SEASON = 2014

COLLEGE = {
    "pbp": "espn_cfb_pbp/play_by_play",
    "participants": "espn_cfb_play_participants/play_participants",
    "rosters": "espn_cfb_rosters/cfb_rosters",
    "game_rosters": "espn_cfb_game_rosters/game_rosters",
    "box": "espn_cfb_player_box/player_box",
    "ratings": "cfb_ratings/cfb_ratings",
    "recruits": "cfb_recruits/cfb_recruits",
}
NFL = {
    "players": "players/players.parquet",
    "draft_picks": "draft_picks/draft_picks.parquet",
    "combine": "combine/combine.parquet",
    "contracts": "contracts/historical_contracts.parquet",
    "trades": "trades/trades.parquet",
    "games": "schedules/games.parquet",
}


def config(name):
    return yaml.safe_load((ROOT / "config" / f"{name}.yaml").read_text())


def fetch(url, max_age_days, save_as=None):
    """Return a local copy of url. A stale copy is refreshed; if that fails the stale copy is used."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (save_as or url.rsplit("/", 1)[1])
    if path.exists() and time.time() - path.stat().st_mtime < max_age_days * 86400:
        return path
    tmp = path.with_suffix(f".{os.getpid()}.part")
    try:
        urllib.request.urlretrieve(url, tmp)
        tmp.rename(path)
    except OSError as error:
        tmp.unlink(missing_ok=True)
        if not path.exists():
            raise RuntimeError(f"Could not download {url}: {error}") from error
        print(f"warning: using the cached copy of {path.name}: {error}")
    return path


def college(name, season, current):
    return fetch(f"{SDV}/{COLLEGE[name]}_{season}.parquet", 1 if season == current else 90)


def nfl(name, season=None):
    rel = NFL[name] if season is None else {
        "snaps": f"snap_counts/snap_counts_{season}.parquet",
        "stats": f"stats_player/stats_player_reg_{season}.parquet",
        "rosters": f"rosters/roster_{season}.parquet",
        "teams": f"stats_team/stats_team_reg_{season}.parquet",
    }[name]
    return pl.read_parquet(fetch(f"{NFLV}/{rel}", 1 if season is None else 3))


def nfl_kicks(season):
    """NFL field goals, extra points and punts. The college plays use the same file name, so this one is saved as nfl_*."""
    path = fetch(f"{NFLV}/pbp/play_by_play_{season}.parquet", 3, save_as=f"nfl_play_by_play_{season}.parquet")
    return pl.scan_parquet(path).filter(pl.col("season_type") == "REG").select(
        "play_type", "field_goal_attempt", "field_goal_result", "extra_point_attempt", "extra_point_result", "punt_attempt", "punt_blocked",
        "kicker_player_id", "punter_player_id", "kick_distance", "return_yards", "touchback", "yardline_100").collect()


def warm(current):
    """Download everything up front, in parallel."""
    jobs = [(n, y) for n in COLLEGE if n != "recruits" for y in range(FIRST_SEASON, current + 1)]
    jobs += [("recruits", y) for y in range(2010, current + 1)]
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda job: college(*job, current), jobs))
