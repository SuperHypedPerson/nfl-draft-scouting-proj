"""Combine testing: one athletic composite and the speed, burst and bend inputs.

Before March nobody in the coming class has tested, so these stay missing. They are never estimated.
"""
from bisect import bisect_right
from collections import defaultdict

import polars as pl

from .players import nfl_position, norm
from .sources import nfl

DRILLS = {"forty": False, "vertical": True, "broad_jump": True, "cone": False, "shuttle": False, "bench": True}  # True: higher is better
GROUPS = {"burst": ("vertical", "broad_jump"), "bend": ("cone", "shuttle")}


def add_combine(people, drafted, double, season):
    """Attach drills and position percentiles (out of all combine players since 2000) to each matched player.

    Says whether the coming class has tested yet."""
    rows = nfl("combine").to_dicts()
    pool = defaultdict(list)
    for r in rows:
        r["p"] = nfl_position(None, r["pos"])
        for d in DRILLS:
            if r["p"] and r[d] is not None:
                pool[r["p"], d].append(float(r[d]))
        if r["p"] and r["forty"] and r["wt"]:
            pool[r["p"], "speed"].append(speed_score(r))
    pool = {k: sorted(v) for k, v in pool.items()}
    by_pfr = {d["pfr_player_id"]: a for a, d in drafted.items() if d["pfr_player_id"]}
    current = defaultdict(list)
    for a, p in people.items():
        if p["last_season"] == season:
            for pos in {p.get("pos"), p.get("pos_alt")} - {None}:
                current[norm(p["name"]), pos].append(a)
    for r in rows:
        a = by_pfr.get(r["pfr_id"])
        if a is None and r["season"] == season + 1:
            hits = current.get((norm(r["player_name"]), r["p"]), [])
            a = hits[0] if len(hits) == 1 else None
        if a is None or not r["p"]:
            continue
        people[a]["athletic"] = athletic(r, people[a]["pos"], pool, double)
        if people[a].get("pos_alt"):
            people[a]["athletic_alt"] = athletic(r, people[a]["pos_alt"], pool, double)
        people[a]["drills"] = {d: r[d] for d in DRILLS if r[d] is not None}
    return any(r["season"] == season + 1 for r in rows)


def athletic(r, pos, pool, double):
    """One player's testing as percentiles of everyone who tested at a position."""
    pct, ath = {}, {}
    for d, high in DRILLS.items():
        ref = pool.get((pos, d))
        if r[d] is not None and ref:
            x = 100 * bisect_right(ref, float(r[d])) / len(ref)
            pct[d] = x if high else 100 - x
    if r["forty"] and r["wt"] and (pos, "speed") in pool:
        ref = pool[pos, "speed"]
        ath["speed"] = 100 * bisect_right(ref, speed_score(r)) / len(ref)
    for name, ds in GROUPS.items():
        have = [pct[d] for d in ds if d in pct]
        if have:
            ath[name] = sum(have) / len(have)
    if len(pct) >= 4:
        w = {d: 2 if d in double.get(pos, ()) else 1 for d in pct}
        ath["athletic"] = sum(w[d] * pct[d] for d in pct) / sum(w.values())
    return ath


def speed_score(r):
    return float(r["wt"]) * 200 / float(r["forty"]) ** 4
