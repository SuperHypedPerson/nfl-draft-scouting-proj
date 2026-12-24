"""NFL side: standings, 2027 pick ledger, team needs, archetype demand and target scores."""
import math
from collections import defaultdict
from datetime import date
from statistics import NormalDist

import numpy as np
import polars as pl

from . import specialists
from .players import nfl_position, read_csv
from .sources import nfl

FIX = {"OAK": "LV", "SD": "LAC", "STL": "LA", "LAR": "LA"}
OTC = {"Cardinals": "ARI", "Falcons": "ATL", "Ravens": "BAL", "Bills": "BUF", "Panthers": "CAR", "Bears": "CHI", "Bengals": "CIN",
       "Browns": "CLE", "Cowboys": "DAL", "Broncos": "DEN", "Lions": "DET", "Packers": "GB", "Texans": "HOU", "Colts": "IND",
       "Jaguars": "JAX", "Chiefs": "KC", "Raiders": "LV", "Chargers": "LAC", "Rams": "LA", "Dolphins": "MIA", "Vikings": "MIN",
       "Patriots": "NE", "Saints": "NO", "Giants": "NYG", "Jets": "NYJ", "Eagles": "PHI", "Steelers": "PIT", "49ers": "SF",
       "Seahawks": "SEA", "Buccaneers": "TB", "Titans": "TEN", "Commanders": "WAS"}
DIVISIONS = {"AFC East": "BUF MIA NE NYJ", "AFC North": "BAL CIN CLE PIT", "AFC South": "HOU IND JAX TEN", "AFC West": "DEN KC LV LAC",
             "NFC East": "DAL NYG PHI WAS", "NFC North": "CHI DET GB MIN", "NFC South": "ATL CAR NO TB", "NFC West": "ARI LA SF SEA"}
CITY = {"ARI": "Arizona", "ATL": "Atlanta", "BAL": "Baltimore", "BUF": "Buffalo", "CAR": "Carolina", "CHI": "Chicago", "CIN": "Cincinnati",
        "CLE": "Cleveland", "DAL": "Dallas", "DEN": "Denver", "DET": "Detroit", "GB": "Green Bay", "HOU": "Houston", "IND": "Indianapolis",
        "JAX": "Jacksonville", "KC": "Kansas City", "LV": "Las Vegas", "LAC": "Los Angeles", "LA": "Los Angeles", "MIA": "Miami",
        "MIN": "Minnesota", "NE": "New England", "NO": "New Orleans", "NYG": "New York", "NYJ": "New York", "PHI": "Philadelphia",
        "PIT": "Pittsburgh", "SF": "San Francisco", "SEA": "Seattle", "TB": "Tampa Bay", "TEN": "Tennessee", "WAS": "Washington"}
TEAMS = sorted(CITY)
NAMES = {abbr: f"{CITY[abbr]} {nick}" for nick, abbr in OTC.items()}


def standings(season):
    """Records and a projected order: non-playoff teams first, worst record first, easier schedule first on ties."""
    g = nfl("games").filter((pl.col("season") == season) & (pl.col("game_type") == "REG"))
    rec, opp, coach = defaultdict(lambda: [0, 0, 0]), defaultdict(list), {}
    for r in g.sort("gameday").iter_rows(named=True):
        h, a = FIX.get(r["home_team"], r["home_team"]), FIX.get(r["away_team"], r["away_team"])
        opp[h].append(a), opp[a].append(h)
        if r["result"] is None:
            continue
        coach[h], coach[a] = r["home_coach"], r["away_coach"]
        i = 0 if r["result"] > 0 else 1 if r["result"] < 0 else 2
        rec[h][i] += 1
        rec[a][{0: 1, 1: 0, 2: 2}[i]] += 1
    pct = {t: (w + 0.5 * d) / max(w + l + d, 1) for t, (w, l, d) in rec.items()}
    sos = {t: float(np.mean([pct[o] for o in opp[t]])) for t in rec}
    best = lambda ts: sorted(ts, key=lambda t: (-pct[t], -sos[t]))
    playoff = set()
    for conf in ("AFC", "NFC"):
        divs = [v.split() for k, v in DIVISIONS.items() if k.startswith(conf)]
        winners = [best(d)[0] for d in divs]
        rest = [t for d in divs for t in d if t not in winners]
        playoff |= set(winners) | set(best(rest)[:3])
    order = sorted(rec, key=lambda t: (t in playoff, pct[t], sos[t]))
    return {"order": order, "record": {t: tuple(v) for t, v in rec.items()}, "coach": coach,
            "through": str(g.filter(pl.col("result").is_not_null())["gameday"].max())}


def ledger(order, year):
    """Every pick in one draft, in order, with who owns it now.

    order is the 32 teams from first pick to last. Later drafts have no order yet, so any order will do and their pick
    numbers mean nothing. Compensatory picks follow the regular ones in their round.
    """
    rows = lambda name: [r for r in read_csv(name) if int(r["year"]) == year]
    trades = {(int(r["round"]), r["original"]): r for r in rows("pick_trades.csv")}
    comp = defaultdict(list)
    for r in sorted(rows("comp_picks.csv"), key=lambda r: int(r["order"])):
        comp[int(r["round"])].append(r)
    picks = []
    for rnd in range(1, 8):
        for t in order:
            tr = trades.get((rnd, t))
            picks.append({"round": rnd, "original": t, "owner": tr["owner"] if tr else t, "comp": "", "player": "",
                          "note": tr["condition"] if tr else "", "source": tr["source"] if tr else ""})
        for r in comp[rnd]:
            picks.append({"round": rnd, "original": r["original"], "owner": r["owner"], "comp": r["kind"], "player": r["player"],
                          "note": r["condition"], "source": r["source"]})
    for i, p in enumerate(picks, 1):
        p["overall"] = i
    # Some trades hand over the earlier or the later of two teams' picks, so the owner depends on today's order.
    for r in rows("pick_swaps.csv"):
        pair = [p for p in picks if p["round"] == int(r["round"]) and not p["comp"] and p["original"] in r["teams"].split()]
        for p, owner in zip(pair, (r["earlier"], r["later"]), strict=True):
            p.update(owner=owner, note=r["condition"], source=r["source"])
    return picks


def future(years):
    """For each team, the picks it holds in later drafts and the ones it has sent away. No pick numbers: there is no order yet."""
    out = {t: [] for t in TEAMS}
    for year in years:
        picks = [{k: v for k, v in p.items() if k != "overall"} for p in ledger(TEAMS, year)]
        for t in TEAMS:
            out[t].append({"year": year, "owned": [p for p in picks if p["owner"] == t],
                           "sent": [p for p in picks if p["original"] == t and p["owner"] != t]})
    return out


def _pct(values):
    order = sorted(values.values())
    return {k: 100 * (np.searchsorted(order, v, "left") + np.searchsorted(order, v, "right")) / 2 / len(order) for k, v in values.items()}


def _usage(s):
    """Snap share and count per game. A kicker or punter who took a special teams snap counts as playing the whole game."""
    kicking = pl.col("position").is_in(specialists.POSITIONS)
    return s.with_columns(
        p=pl.when(kicking).then((pl.col("st_snaps") > 0).cast(pl.Float64)).otherwise(pl.max_horizontal("offense_pct", "defense_pct")),
        n=pl.when(kicking).then(pl.col("st_snaps")).otherwise(pl.max_horizontal("offense_snaps", "defense_snaps")))


def roster(season):
    """Current players with snap share, age, contract end and a performance percentile."""
    info = {r["gsis_id"]: r for r in nfl("players").select("gsis_id", "ngs_position", "position", "birth_date", "espn_id", "display_name", "pfr_id").iter_rows(named=True)}
    by_pfr = {r["pfr_id"]: g for g, r in info.items() if r["pfr_id"]}
    s = nfl("snaps", season).filter(pl.col("game_type") == "REG")
    games = s.group_by("team").agg(g=pl.col("week").n_unique())
    s = _usage(s)
    share = s.group_by("pfr_player_id", "team").agg(s=pl.col("p").sum(), snaps=pl.col("n").sum(), last=pl.col("week").max()).join(games, on="team").sort("pfr_player_id", "team")
    now = {r["gsis_id"]: FIX.get(r["team"], r["team"]) for r in nfl("rosters", season).iter_rows(named=True) if r["status"] not in ("CUT", "RET")}
    ends = {}
    for c in nfl("contracts").filter("is_active").iter_rows(named=True):
        # Void years carry cap charges but no salary, so only paid years count as under contract.
        years = [int(h["year"]) for h in c["season_history"] or [] if str(h["year"]).isdigit() and (h["base_salary"] or 0) > 0]
        end = max(years, default=(c["year_signed"] or season) + max((c["years"] or 1), 1) - 1)
        ends[c["gsis_id"]] = (max(end, season), c["apy_cap_pct"] or 0)
    out = {}
    for pid, team, sm, n, _, g in share.iter_rows():
        gid = by_pfr.get(pid)
        if gid is None:
            continue
        i = info[gid]
        pos = nfl_position(i["ngs_position"], i["position"])
        if not pos:
            continue
        p = out.setdefault(gid, {"id": gid, "name": i["display_name"], "pos": pos, "espn": i["espn_id"], "share": 0.0, "snaps": 0})
        p["share"] += sm / g
        p["snaps"] += n or 0
        p["team"] = now.get(gid)
        if i["birth_date"]:
            b = date.fromisoformat(str(i["birth_date"])[:10])
            p["age"] = (date(season + 1, 9, 1) - b).days / 365.25
        end = ends.get(gid)
        p["signed_through"], p["apy"] = (end or (None, 0))
    _quality(out, season)
    return out


def _quality(players, season):
    """0 to 100 against regulars at the position. Linemen get their line's results plus what the market pays them."""
    st = {r["player_id"]: r for r in nfl("stats", season).iter_rows(named=True)}
    tm = {FIX.get(r["team"], r["team"]): r for r in nfl("teams", season).iter_rows(named=True)}
    db = {t: r["attempts"] + r["sacks_suffered"] for t, r in tm.items()}
    prot = _pct({t: -r["sacks_suffered"] / db[t] for t, r in tm.items()})
    run = _pct({t: r["rushing_epa"] / r["carries"] for t, r in tm.items()})
    raw, n = defaultdict(dict), lambda r, k: r.get(k) or 0
    kicks = specialists.nfl_quality(season)
    for gid, p in players.items():
        if p["pos"] in specialists.POSITIONS:
            if p["share"] >= 0.25 and (p["pos"], gid) in kicks:
                raw[p["pos"]][gid] = kicks[p["pos"], gid]
            continue
        r, pos = st.get(gid), p["pos"]
        if p["share"] < 0.25 or p["snaps"] < 100:
            continue
        if pos in ("OT", "IOL"):
            raw[pos][gid] = p["apy"]
        elif r:
            sn = p["snaps"] / 100
            raw[pos][gid] = {
                "QB": lambda: (n(r, "passing_epa") + n(r, "rushing_epa")) / max(n(r, "attempts"), 1),
                "RB": lambda: (n(r, "rushing_epa") + n(r, "receiving_epa") + 0.04 * (n(r, "rushing_yards") + n(r, "receiving_yards"))) / sn,
                "WR": lambda: (n(r, "receiving_epa") + 0.06 * n(r, "receiving_yards")) / sn,
                "TE": lambda: (n(r, "receiving_epa") + 0.06 * n(r, "receiving_yards")) / sn,
                "EDGE": lambda: (2 * n(r, "def_sacks") + n(r, "def_qb_hits") + n(r, "def_tackles_for_loss")) / sn,
                "IDL": lambda: (2 * n(r, "def_sacks") + n(r, "def_qb_hits") + n(r, "def_tackles_for_loss") + 0.3 * n(r, "def_tackles_solo")) / sn,
                "LB": lambda: (n(r, "def_tackles_solo") + 2 * n(r, "def_tackles_for_loss") + 2 * n(r, "def_pass_defended") + 3 * n(r, "def_interceptions")) / sn,
            }.get(pos, lambda: (2 * n(r, "def_pass_defended") + 4 * n(r, "def_interceptions") + 0.3 * n(r, "def_tackles_solo")) / sn)()
    for pos, vals in raw.items():
        for gid, v in _pct(vals).items():
            t = players[gid]["team"]
            if pos in ("OT", "IOL") and t:
                a = prot[t] if pos == "OT" else run[t]
                b = run[t] if pos == "OT" else prot[t]
                v = 0.4 * v + 0.4 * a + 0.2 * b
            players[gid]["quality"] = float(v)


def needs(players, cfg, season):
    w = cfg["need_weights"]
    # Any pick spent on a kicker or punter is a real investment. Elsewhere only the first 100 count.
    picks = nfl("draft_picks").filter(pl.col("season").is_in([season - 1, season]) & ((pl.col("pick") <= 100) | pl.col("position").is_in(specialists.POSITIONS)))
    info = dict(nfl("players").select("gsis_id", "ngs_position").iter_rows())
    fresh = defaultdict(int)
    fix = {"GNB": "GB", "KAN": "KC", "LAR": "LA", "LVR": "LV", "NOR": "NO", "NWE": "NE", "SFO": "SF", "TAM": "TB"}
    for r in picks.iter_rows(named=True):
        fresh[fix.get(r["team"], r["team"]), nfl_position(info.get(r["gsis_id"]), r["position"])] += 1
    out = {}
    for t in TEAMS:
        for pos, slots in cfg["starters"].items():
            group = sorted((p for p in players.values() if p["team"] == t and p["pos"] == pos), key=lambda p: -p["share"])
            top, rest = group[:slots], group[slots:]
            tot = sum(p["share"] for p in top) or 1
            avg = lambda f: sum(p["share"] * f(p) for p in top) / tot
            quality = 100 - avg(lambda p: p.get("quality", 35)) if top else 100
            contract = 100 * avg(lambda p: 0 if (p["signed_through"] or 0) > season else 1) if top else 100
            depth = 0 if pos in specialists.POSITIONS else max(0, 100 - 50 * sum(1 for p in rest if (p["signed_through"] or 0) > season and p["share"] >= 0.15))
            limit = cfg["decline_age"][pos]
            age = avg(lambda p: float(np.clip(50 + 16.7 * (p.get("age", 27) - limit), 0, 100))) if top else 50
            invest = max(0, 100 - 60 * fresh[t, pos])
            parts = {"quality": quality, "contract": contract, "depth": depth, "age": age, "investment": invest}
            out[t, pos] = {"need": round(sum(w[k] * v for k, v in parts.items()) / 100, 1),
                           "inputs": {k: round(v) for k, v in parts.items()},
                           "starters": [{"name": p["name"], "share": round(min(p["share"], 1), 2), "age": round(p["age"], 1) if "age" in p else None,
                                         "through": p["signed_through"], "quality": round(p["quality"]) if "quality" in p else None} for p in top]}
    # Express need as a rank among every team and position, so 90 means a bigger hole than 90% of them.
    # Kickers and punters are measured on that same scale without moving anyone else's place on it.
    scale = sorted(v["need"] for (_, pos), v in out.items() if pos not in specialists.POSITIONS)
    for v in out.values():
        x = v["need"]
        v["raw"], v["need"] = x, round(float(100 * (np.searchsorted(scale, x, "left") + np.searchsorted(scale, x, "right")) / 2 / len(scale)), 1)
    return out


def demand(players, fits, archetypes, season, coaches, minimum=70):
    """Share of each archetype a staff has actually played over three seasons, less what is already signed.

    Only players whose college seasons we can grade count (drafted from 2019), so one season of the league
    average is mixed in, and a first-year head coach's profile is marked provisional.
    """
    pfr = {r["pfr_id"]: r["espn_id"] for r in nfl("players").select("pfr_id", "espn_id").iter_rows(named=True) if r["pfr_id"]}
    use = defaultdict(lambda: defaultdict(float))
    for y in range(season - 2, season + 1):
        s = nfl("snaps", y).filter(pl.col("game_type") == "REG")
        s = _usage(s)
        for pid, t, sh in s.group_by("pfr_player_id", "team").agg(pl.col("p").sum() / 17).sort("pfr_player_id", "team").iter_rows():
            t, f = FIX.get(t, t), fits.get(str(pfr.get(pid)))
            if f and coaches[season].get(t) == coaches[y].get(t):
                pos, fs = f
                ws = {a: (max(v - 40, 1) / 60) ** 3 for a, v in fs.items()}
                for a, v in ws.items():
                    use[t, pos][a] += sh * v / sum(ws.values())
    league = {pos: {a: 0.0 for a in defs} for pos, defs in archetypes.items()}
    for (t, pos), d in use.items():
        for a, v in d.items():
            league[pos][a] += v
    signed = defaultdict(set)
    for p in players.values():
        f = fits.get(str(p["espn"]))
        if f and p["team"] and p["share"] >= 0.5 and (p["signed_through"] or 0) > season:
            best, fit = max(f[1].items(), key=lambda x: x[1])
            if fit >= minimum:
                signed[p["team"], p["pos"]].add(best)
    out = {}
    for t in TEAMS:
        new = coaches[season].get(t) != coaches[season - 1].get(t)
        for pos, defs in archetypes.items():
            tot = sum(league[pos].values()) or 1
            d = {a: use[t, pos].get(a, 0) + (league[pos][a] / tot if tot > 1 else 1 / len(defs)) for a in defs}
            d = {a: v * (0.7 if a in signed[t, pos] else 1) for a, v in d.items()}
            s = sum(d.values())
            out[t, pos] = {"shares": {a: round(v / s, 3) for a, v in d.items()}, "provisional": new,
                           "seasons": round(sum(use[t, pos].values()), 1), "signed": sorted(signed[t, pos])}
    return out


def expected_picks(mock_rows, matched, today, cfg):
    """Recency-weighted average on a log scale.

    A mock that leaves a player out only says he goes after its last pick, so it counts as 1.4 times its length
    or as the average of the mocks that do list him, whichever is later.
    """
    mocks = defaultdict(dict)
    meta = {}
    for i, r in enumerate(mock_rows):
        meta[r["source"]] = date.fromisoformat(r["date"])
        if i in matched:
            mocks[r["source"]][matched[i]] = int(r["pick"])
    length = {s: max(int(r["pick"]) for r in mock_rows if r["source"] == s) for s in mocks}
    out = {}
    for a in {a for m in mocks.values() for a in m}:
        weight = {s: 0.5 ** ((today - meta[s]).days / cfg["mock_half_life_days"]) for s in mocks}
        listed = [s for s in mocks if a in mocks[s]]
        mean = sum(weight[s] * math.log(mocks[s][a]) for s in listed) / sum(weight[s] for s in listed)
        num = sum(w * (math.log(mocks[s][a]) if a in mocks[s] else max(mean, math.log(length[s] * 1.4))) for s, w in weight.items())
        den = sum(weight.values())
        named = {s: m[a] for s, m in mocks.items() if a in m}
        out[a] = {"edp": round(math.exp(num / den), 1), "mocks": len(named), "low": min(named.values()), "high": max(named.values()),
                  "sigma": cfg["sigma"] if len(named) >= cfg["min_mocks"] else cfg["thin_sigma"]}
    return out


def available(pick, edp, sigma):
    return 1 - NormalDist().cdf((math.log(max(pick - 0.5, 0.5)) - math.log(edp)) / sigma)


def value_score(board_rank, edp):
    """50 is fair. A board rank at half the expected pick is a steal (100); double is a reach (0)."""
    return float(np.clip(50 + 50 * math.log2(edp / board_rank), 0, 100))


def target_score(weights, need, match, grade, value):
    return weights["need"] * need + weights["match"] * match + weights["grade"] * grade + weights["value"] * value


def label(score, avail, avail_next, edp, pick):
    """Can wait and Reach come first: they change the advice even when the player is a good target.

    For kickers and punters edp is capped at the usual pick for a drafted one, because most will not be drafted at all.
    """
    if avail_next is not None and avail_next >= 0.75:
        return "Can wait"
    if edp >= max(pick * 1.2, pick + 3) and avail >= 0.75:
        return "Reach"
    if score >= 80 and avail < 0.25:
        return "Trade up"
    if score >= 70 and avail >= 0.25:
        return "Target"
    return ""
