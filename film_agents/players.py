"""Player records from the app, and which jersey to look for in a given season."""

import json
import re
from dataclasses import dataclass

from . import config


@dataclass(frozen=True)
class Identity:
    """How to recognise a player on film. Deliberately has no name."""

    school: str
    jersey: str
    pos: str


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    pos: str
    school: str
    seasons: dict[int, Identity]
    pos_alt: str | None = None  # second position, when the app knows of one


def number(value) -> str | None:
    """Normalise a jersey number. '07' and 7 match; '0' and '00' stay different."""
    match = re.fullmatch(r"#?\s*(\d{1,2})", str(value if value is not None else "").strip())
    if not match:
        return None
    digits = match[1]
    return digits if digits in ("0", "00") else digits.lstrip("0")


def parse(record: dict) -> Player:
    seasons = {}
    rows = record.get("seasons") or []
    latest = max((int(r["season"]) for r in rows), default=None)
    for row in rows:
        season = int(row["season"])
        jersey = number(row.get("jersey"))
        if jersey is None and season == latest:
            jersey = number(record.get("jersey"))
        school = row.get("school") or record["school"]
        if jersey is not None:
            seasons[season] = Identity(school, jersey, record["pos"])
    return Player(str(record["id"]), record["name"], record["pos"], record["school"], seasons, record.get("pos_alt"))


def load(player_id: str) -> Player:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", player_id):
        raise ValueError(f"bad player id: {player_id!r}")
    return parse(json.loads((config.DATA / "players" / f"{player_id}.json").read_text()))


def identity(player: Player, season: int | None) -> Identity | None:
    """The jersey to look for, or None when it is not certain.

    A video covering several seasons only works if he never changed school or number.
    """
    if season is not None:
        return player.seasons.get(season)
    options = set(player.seasons.values())
    return options.pop() if len(options) == 1 else None
