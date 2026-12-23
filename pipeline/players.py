"""Who the players are: ids, positions, high school class, draft window and status.

The player id everywhere is the ESPN college athlete id. It stays the same when a player transfers, and
ESPN keeps it when he reaches the NFL, which is how past prospects are matched to their careers.
"""
import csv
import math
import re
import unicodedata

import polars as pl

from .sources import FIRST_SEASON, ROOT, college, nfl

# Names the press uses, and the roster's version.
ALIASES = {"oj frederique": "romanas frederique", "tae johnson": "brauntae johnson", "gideon lampron": "gideon espn lampron"}

EXACT = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE", "OT": "OT", "G": "IOL", "C": "IOL", "OG": "IOL",
         "NT": "IDL", "DT": "IDL", "EDGE": "EDGE", "CB": "CB", "S": "S", "PK": "K", "K": "K", "P": "P"}
RECRUIT = {"OT": "OT", "IOL": "IOL", "Edge": "EDGE", "DL": "IDL", "CB": "CB", "S": "S", "LB": "LB"}
NFL_POS = {"QB": "QB", "RB": "RB", "FB": "RB", "HB": "RB", "WR": "WR", "TE": "TE", "T": "OT", "OT": "OT", "G": "IOL",
           "C": "IOL", "OL": "IOL", "OG": "IOL", "DE": "EDGE", "OLB": "EDGE", "EDGE": "EDGE", "DT": "IDL", "NT": "IDL",
           "DL": "IDL", "ILB": "LB", "MLB": "LB", "LB": "LB", "CB": "CB", "S": "S", "SS": "S", "FS": "S", "SAF": "S", "K": "K", "P": "P"}
NGS_POS = {"EDGE": "EDGE", "INTERIOR_LINE": "IDL", "CB": "CB", "SLOT_CB": "CB", "CORNERBACK": "CB", "SAFETY": "S",
           "HIGH_SAFETY": "S", "MLB": "LB", "OFF_BALL_LB": "LB", "T": "OT", "LT": "OT", "RT": "OT", "G": "IOL", "LG": "IOL",
           "RG": "IOL", "C": "IOL", "QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "SLOT_WR": "WR", "TE": "TE"}


def nfl_position(ngs, listed):
    """Next Gen Stats alignment first, because rosters call edge rushers DE, OLB and LB."""
    if listed in ("K", "P"):  # tracking data sometimes files these under another position
        return listed
    return NGS_POS.get(ngs) or NFL_POS.get(listed)


def norm(name):
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " "))
    return " ".join(w for w in s.split() if w not in {"jr", "sr", "ii", "iii", "iv", "v"})


def read_csv(name):
    with open(ROOT / "data" / name, newline="") as f:
        return list(csv.DictReader(f))


def estimate_position(listed, height, weight):
    """Last resort when a roster only says OL, DL or DB. The app labels these as size estimates."""
    if listed == "OL":
        return "OT" if (height or 0) >= 77 else "IOL"
    if listed in ("DL", "DE"):
        return "IDL" if (weight or 0) >= 280 else "EDGE"
    if listed == "DB":
        return "S" if (weight or 0) >= 198 else "CB"
    return listed if listed == "LB" else None


def college_history(season):
    """One dict per athlete: every season he was on a roster, newest last."""
    cols = ["season", "team_id", "athlete_id", "division", "position_abbreviation", "full_name", "height", "weight",
            "jersey", "experience_years", "team_location", "games_rostered"]
    people = {}
    for y in range(FIRST_SEASON, season + 1):
        df = pl.read_parquet(college("rosters", y, season))
        df = df.select([c if c in df.columns else pl.lit(None).alias(c) for c in cols]).sort("games_rostered", nulls_last=False)
        for r in df.iter_rows(named=True):
            p = people.setdefault(r["athlete_id"], {"id": str(r["athlete_id"]), "years": {}})
            p["years"][y] = r
    for p in people.values():
        last = p["years"][max(p["years"])]
        p.update(name=last["full_name"], school=last["team_location"], school_id=last["team_id"], fbs=last["division"] == "fbs",
                 height=last["height"], weight=last["weight"], jersey=last["jersey"], last_season=max(p["years"]))
        # Only the newest roster's class year is current; ESPN back-fills older rosters with later values.
        p["hs_year"] = min(min(p["years"]), p["last_season"] - int(last["experience_years"] or 1) + 1)
    return people


def add_recruiting(people, season):
    """Match recruits on name plus a school he has played for, within a year of his class. No other match is made."""
    index = {}
    for y in range(2010, season + 1):
        for r in pl.read_parquet(college("recruits", y, season)).iter_rows(named=True):
            index.setdefault(norm(r["player_name"]), []).append(r)
    for p in people.values():
        teams = {r["team_id"] for r in p["years"].values()}
        hits = [r for r in index.get(norm(p["name"]), []) if r["team_id"] in teams and abs(r["season"] - p["hs_year"]) <= 1]
        if len(hits) == 1:
            r = hits[0]
            p.update(recruit_grade=r["grade"], recruit_pos=RECRUIT.get(r["position"]), hs_year=r["season"], stars=r["stars"])


def add_honors(people, rows):
    """First-team All-America linemen. Every row has to match a lineman on that school's roster that season."""
    index = {}
    for a, p in people.items():
        for y, r in p["years"].items():
            if r["position_abbreviation"] in ("OL", "OT", "G", "C", "OG", "-"):
                index.setdefault((y, norm(r["full_name"]), school_key(r["team_location"])), []).append(a)
    misses = []
    for r in rows:
        hits = index.get((int(r["season"]), norm(r["player"]), school_key(r["school"])), [])
        for a in hits:  # a few players are on a roster file twice, under two ids
            people[a].setdefault("honors", []).append(int(r["season"]))
        if not hits:
            misses.append(f'{r["season"]} {r["player"]}')
    return misses


def tackle_shares(rows):
    """Career tackles and the share of them on runs. rows: (athlete, share, tackles) by season."""
    runs, total = {}, {}
    for a, share, n in rows:
        runs[a], total[a] = runs.get(a, 0) + share * n, total.get(a, 0) + n
    return {a: (runs[a] / total[a], total[a]) for a in total}


def safety_chance(weight, share, rule):
    return 1 / (1 + math.exp(-(rule["intercept"] + rule["weight_lb"] * weight + rule["run_share"] * share)))


def add_positions(people, drafted_pos, listed_pos, by_hand, tackles, rule):
    """Sets pos, where it came from, and for linemen and defensive backs a second position when the first is unsure."""
    other = {"OT": "IOL", "IOL": "OT", "CB": "S", "S": "CB"}
    for aid, p in people.items():
        p["pos_listed"] = p["years"][p["last_season"]]["position_abbreviation"]
        p["pos_alt"] = None
        specific = [EXACT[r["position_abbreviation"]] for _, r in sorted(p["years"].items())
                    if r["position_abbreviation"] in EXACT]
        listed = p["years"][p["last_season"]]["position_abbreviation"]
        guess = estimate_position(listed, p["height"], p["weight"])
        family = {"OL": {"OT", "IOL"}, "DL": {"EDGE", "IDL"}, "DE": {"EDGE", "IDL"}, "DB": {"CB", "S"}, "LB": {"LB", "EDGE"}}.get(listed)
        rec = p.get("recruit_pos")
        if aid in drafted_pos:
            p["pos"], p["pos_source"] = drafted_pos[aid], "nfl"
        elif aid in by_hand:
            p["pos"], p["pos_source"] = by_hand[aid]["position"], "hand"
            p["pos_alt"] = by_hand[aid]["also"] or None
        elif aid in listed_pos:
            p["pos"], p["pos_source"] = listed_pos[aid], "mock drafts"
        elif listed in EXACT:
            p["pos"], p["pos_source"] = EXACT[listed], "roster"
        elif listed == "DB" and p["weight"] and tackles.get(aid, (0, 0))[1] >= rule["min_tackles"]:
            chance = safety_chance(p["weight"], tackles[aid][0], rule)
            p["pos"], p["pos_source"] = "S" if chance >= 0.5 else "CB", "play"
            p["pos_alt"] = other[p["pos"]] if rule["corner"] <= chance < rule["safety"] else None
        elif family and specific and specific[-1] in family:
            p["pos"], p["pos_source"] = specific[-1], "roster"
        elif family and listed != "LB" and rec in family:
            p["pos"], p["pos_source"] = rec, "recruiting"
        else:
            p["pos"], p["pos_source"] = guess, "roster" if listed == "LB" else "size estimate"
        unsure = p["pos"] in other and (p["pos_source"] in ("recruiting", "size estimate") or (listed == "DB" and p["pos_source"] == "roster"))
        if unsure:
            p["pos_alt"] = other[p["pos"]]
        p["pos_confidence"] = "low" if p["pos_alt"] or p["pos_source"] == "size estimate" else "high"


def drafted(people, draft_year, first=2016):
    """Match drafted players to college ids. Returns {athlete id: draft row}."""
    ids = nfl("players").select("gsis_id", "espn_id", "ngs_position", roster_pos="position").drop_nulls("gsis_id").unique("gsis_id", keep="first", maintain_order=True)
    d = nfl("draft_picks").filter(pl.col("season").is_between(first, draft_year - 1)).join(ids, on="gsis_id", how="left")
    by_name = {}
    for aid, p in people.items():
        by_name.setdefault((norm(p["name"]), p["last_season"] + 1), []).append(aid)
    out, missed = {}, []
    for r in d.iter_rows(named=True):
        aid = int(r["espn_id"]) if r["espn_id"] and str(r["espn_id"]).isdigit() else None
        if aid not in people:
            hits = by_name.get((norm(r["pfr_player_name"]), r["season"]), [])
            aid = hits[0] if len(hits) == 1 else None
        if aid is None:
            missed.append(f'{r["season"]} {r["pfr_player_name"]}')
            continue
        r["pos"] = nfl_position(r["ngs_position"], r["roster_pos"] or r["position"])
        if r["pos"]:
            out[aid] = r
    return out, missed, d.height


def school_key(s):
    return re.sub(r"[^a-z]", "", s.lower()).replace("miamifl", "miami")


def match_names(rows, people, season):
    """Match hand-entered names to current players by name and school. Returns {row index: id} and the misses."""
    index = {}
    for aid, p in people.items():
        if p["last_season"] == season:
            index.setdefault(norm(p["name"]), []).append(aid)
    hits, misses = {}, []
    for i, r in enumerate(rows):
        name = norm(r["player"])
        c = index.get(ALIASES.get(name, name), [])
        exact = [a for a in c if school_key(people[a]["school"]) == school_key(r["school"])]
        found = exact if len(exact) == 1 else c if len(c) == 1 and not r["school"] else []
        if found:
            hits[i] = found[0]
        else:
            misses.append((r["player"], r["school"], [people[a]["school"] for a in c]))
    return hits, misses


def draft_window(p, season):
    """Three years out of high school to enter; the default last year is five years out.

    Kickers and punters almost always use four years: of those who reached the NFL since 2019, about 1 in 20 left sooner."""
    earliest = p["hs_year"] + (4 if p.get("pos") in ("K", "P") else 3)
    return max(earliest, season + 1), max(p["hs_year"] + 5, season + 1)
