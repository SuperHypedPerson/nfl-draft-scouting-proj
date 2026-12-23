"""Build every file the web app reads.   python -m pipeline.run"""
import json
import math
import shutil
from collections import defaultdict
from datetime import date

import numpy as np
import polars as pl

from . import outcomes, specialists, teams
from .combine import add_combine
from .features import season_features
from .line import line_features, starts
from .players import (add_positions, add_recruiting, college_history, draft_window, drafted, match_names, read_csv)
from .score import CAREER, Scorer
from .sources import FIRST_SEASON, ROOT, college, config, warm

OUT = ROOT / "web" / "public" / "data"
UNLISTED = 140  # expected pick for players no mock names; two mocks run past pick 95


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if math.isnan(x) else round(float(x), 4)
    if isinstance(x, np.integer):
        return int(x)
    return x


def write(name, data):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clean(data), separators=(",", ":"), ensure_ascii=False))


def confidence(cov, c):
    return "High" if cov >= c["high"] else "Medium" if cov >= c["medium"] else "Low"


def tiers(values):
    """Start a new tier where the gap to the next player is unusually large, with at least four players in each."""
    gaps = [a - b for a, b in zip(values, values[1:])]
    top = gaps[:150]
    cut = np.mean(top) + np.std(top) if top else 0
    out, tier, size = [], 1, 0
    for i in range(len(values)):
        out.append(tier)
        size += 1
        if i < len(gaps) and gaps[i] > cut and size >= 4:
            tier, size = tier + 1, 0
    return out


def trust_by_position(report, cfg):
    """How far to believe a grade, from how well past grades separated NFL starters from the rest."""
    t = cfg["trust"]
    auc = {r["pos"]: (r["Weighted score"], r["n"]) for r in report}
    out = {}
    for pos in cfg["position_value"]:
        a, n = auc.get(pos, (t["prior_auc"], 0))
        steady = (a * n + t["prior_auc"] * t["prior_n"]) / (n + t["prior_n"])
        out[pos] = round(float(np.clip((steady - 0.5) / t["full_gain"], t["floor"], 1)), 2)
    return out


def recruiting_prior(scorer, people, season):
    """Average final grade of past recruits by rating. Players who never earned a grade count as 5."""
    edges = [0, 84, 86, 88, 90, 93, 96, 98]
    seen = defaultdict(list)
    for a, p in people.items():
        if p.get("recruit_grade") and p.get("pos") and season - 6 <= p["hs_year"] <= season - 3 and p["fbs"] and p["pos"] not in specialists.POSITIONS:
            g = scorer.grade(a, p["last_season"])
            seen[sum(p["recruit_grade"] >= e for e in edges)].append(g["grade"] if g else 5)
    return lambda rating: float(np.mean(seen.get(sum((rating or 0) >= e for e in edges)) or [10]))


def yearly_growth(scorer, people, season, special=False):
    """Average change in grade from one season to the next, by years out of high school."""
    d = defaultdict(list)
    for a, p in people.items():
        years_out = season - p["hs_year"] + 1
        if (p.get("pos") in specialists.POSITIONS) != special:
            continue
        if p["last_season"] == season and p["fbs"] and p.get("pos") and 2 <= years_out <= 4 and season - 1 in p["years"]:
            now, then = scorer.grade(a, season), scorer.grade(a, season - 1)
            if now and then:
                d[years_out].append(now["grade"] - then["grade"])
    return {k: max(0.0, float(np.mean(v))) for k, v in d.items()}


def similar(scorer, pos, pcts, drafted_rows, results, k=5):
    ids = [m["id"] for m in scorer.positions[pos] if m["group"] in ("skill", "size", "experience") and m["id"] in pcts
           and m.get("ref") is None]
    found = []
    for a, r in drafted_rows.items():
        if r["pos"] != pos or a not in scorer.ref_profiles:
            continue
        pc = scorer.ref_pcts[a]
        both = [i for i in ids if i in pc]
        if len(both) >= max(3, 0.7 * len(ids)):
            w = {m["id"]: m["w"] for m in scorer.positions[pos]}
            dist = math.sqrt(sum(w[i] * (pcts[i] - pc[i]) ** 2 for i in both) / sum(w[i] for i in both))
            found.append((dist, a, r))
    out = []
    for dist, a, r in sorted(found, key=lambda x: x[0])[:k]:
        special = pos in specialists.POSITIONS
        level = None if special else results[a]["level"]
        out.append({"name": r["pfr_player_name"], "season": r["season"], "round": r["round"], "pick": r["pick"], "team": r["team"],
                    "school": scorer.people[a]["school"], "similarity": round(100 - dist),
                    "outcome": games_text(r["games"]) if special else outcomes.LEVELS[level] if level is not None else "Too early to say"})
    return out


def specialist_report(history):
    name = {"K": "Kickers", "P": "Punters"}
    return [
        "## Kickers and punters", "",
        "Few are drafted, so they get a different test: every FBS kicker or punter who could have entered each draft since 2019, "
        "including the ones who stayed in school. Each year is predicted from the other years. The percentiles and the choice of "
        "weights did use all years, so read these numbers as slightly generous.", "",
        "| | " + " | ".join(name[r["pos"]] for r in history) + " |", "|---" * (len(history) + 1) + "|",
        *[f"| {label} | " + " | ".join(str(f(r)) for r in history) + " |" for label, f in (
            ("Drafted in the last 12 drafts", lambda r: r["picked"]),
            ("Of those, in rounds 1 to 3", lambda r: r["first_three_rounds"]),
            ("Median pick", lambda r: r["median_pick"]),
            ("Current NFL regulars who went undrafted", lambda r: f"{r['regulars_undrafted']} of {r['regulars']}"),
            ("Players tested", lambda r: r["n"]),
            ("Drafted: actual, predicted", lambda r: f"{r['drafted']}, {r['drafted_expected']}"),
            ("Picks out who is drafted (0.50 is a coin flip)", lambda r: f"{r['drafted_auc']:.2f}"),
            ("Reached an NFL game: actual, predicted", lambda r: f"{r['nfl']}, {r['nfl_expected']}"),
            ("Picks out who reaches the NFL", lambda r: f"{r['nfl_auc']:.2f}"),
            ("Of those who got in, picks out who lasted 32 games", lambda r: f"{r['lasted_auc']:.2f} ({r['lasted']} of {r['lasted_n']} lasted)"))],
        "",
        "- The grade is good at saying who gets a chance. It has shown nothing reliable about who keeps the job, and that sample is tiny.",
        "- A college kicker's accuracy hardly repeats from one year to the next once distance is accounted for (correlation about 0.1, "
        "measured in December 2026 on 2014 to 2026). Touchback rate does (about 0.7), and so does punt distance (about 0.4). Accuracy is therefore steadied hard for small samples.",
        "- How often a punter's kicks are returned said nothing about who reaches the NFL, so it only shapes his archetype.",
        "- Wind, altitude, domes, snaps and holds are not adjusted for.", ""]


def games_text(n):
    return f"{n} NFL game{'' if n == 1 else 's'}" if n else "Never played in the NFL"


def place_specialists(ranked, special):
    """Slot each kicker or punter in at his likely pick. The board value shown is that of the player he sits beside."""
    out, values = list(ranked), [r["board"] for r in ranked]
    for r in sorted(special, key=lambda r: r["slot"]):
        at = min(round(r["slot"]) - 1, len(out))
        r["board"] = out[at]["board"] if at < len(out) else (min(values) if values else 0)
        r["tier"] = out[at]["tier"] if at < len(out) else (out[-1]["tier"] if out else 1)
        out.insert(at, r)
    return out


def model_report(report, years, trust, matched, total, history):
    cols = ["Draft slot", "Weighted score", "Simple model", "Tree model"]
    lines = [
        "# Does the score predict NFL careers?", "",
        "Written by `python -m pipeline.run`. Do not edit by hand.", "",
        f"Each model trained on earlier draft classes and was tested on the next one ({years[1]} to {years[-1]}). The question was "
        "whether a drafted player played at least half of his team's snaps in two of his first four seasons, or made a Pro Bowl or "
        "All-Pro team. The number is the chance that the model ranks a random success above a random miss: 0.50 is a coin flip, "
        "1.00 is perfect.", "",
        "| Position | Players | Successes | " + " | ".join(cols) + " | Trust on the board |", "|---" * 8 + "|",
        *[f"| {r['pos']} | {r['n']} | {r['starters']} | " + " | ".join(f"{r[c]:.2f}" for c in cols) + f" | {trust.get(r['pos'], '')} |" for r in report],
        "",
        "What this means:", "",
        "- The NFL's own draft slot beats every version of the score overall. Treat the grade as a second opinion.",
        "- The trained models did not beat the weighted score by a clear margin, so the weighted score stays, as the spec's release rule asks.",
        "- Where the score has little record of being right, the board pulls grades toward 50 (the trust column). The grade itself is not changed.",
        "- Samples are small. A position with 31 players can move a lot from one class to the next.",
        "- Percentiles compare players with every class since 2019, later ones included. Outcomes are never shared across years.",
        f"- {matched} of {total} drafted players since 2019 were matched to their college seasons. Most of the rest played below the FBS level.", "",
        *specialist_report(history)]
    path = ROOT / "docs" / "model-report.md"
    path.write_text("\n".join(lines))


def main():
    cfg, positions, archetypes, tcfg = config("scoring"), config("positions"), config("archetypes"), config("teams")
    season, year = cfg["season"], cfg["draft_year"]
    pos_cfg, arch_cfg = positions["positions"], archetypes["archetypes"]
    warm(season)

    feats, lines, pens, sched = [], [], [], {}
    for y in range(FIRST_SEASON, season + 1):
        f, line, pen, s = season_features(y, season)
        feats.append(f.select("athlete", "metric", "value", "n", pl.col("season").cast(pl.Int64)))
        lines.append(line), pens.append(pen)
        sched |= {(t, y): (sos, own) for t, sos, own in s.select("team", "sos", "own").iter_rows()}

    people = college_history(season)
    add_recruiting(people, season)
    past, missed, total = drafted(people, year)
    past = {a: r for a, r in past.items() if people[a]["last_season"] < season}
    group = specialists.alumni(people, past, season)
    past = {a: r for a, r in past.items() if a not in group}
    mock_rows, status_rows = read_csv("mock_picks.csv"), read_csv("status.csv")
    mocked, mock_miss = match_names(mock_rows, people, season)
    stat, stat_miss = match_names(status_rows, people, season)
    status = {a: status_rows[i] for i, a in stat.items()}
    add_positions(people, {a: r["pos"] for a, r in (past | group).items()}, {a: mock_rows[i]["pos"] for i, a in mocked.items()})
    kicks = pl.concat([specialists.features(y, season) for y in range(FIRST_SEASON, season + 1)])
    feats.append(kicks)
    specialists.add_positions(people, kicks)
    recent = starts([season - 1, season], season)
    for a, p in people.items():
        p["sos"] = {y: sched.get((r["team_id"], y), (0, 0))[0] for y, r in p["years"].items()}
        p["own"] = sched.get((p["school_id"], p["last_season"]), (0, -1))[1] or -1
        if p["last_season"] == season:
            p["starts"] = recent.get(a, 0)
    feats.append(line_features(people, pl.concat(lines), pl.concat(pens), range(FIRST_SEASON, season + 1)))
    add_combine(people, past, cfg["composite_drills"], season)

    scorer = Scorer(cfg, pos_cfg, arch_cfg, pl.concat(feats), people)
    scorer.build_reference(past | group)
    scorer.ref_pcts = {a: scorer.percentiles(people[a]["pos"], prof) for a, prof in scorer.ref_profiles.items()}
    results = outcomes.careers(past, season - 1)
    report, tested, model = outcomes.evaluate(scorer, past, results, [p for p in pos_cfg if p not in specialists.POSITIONS])
    trust = trust_by_position(report, cfg)
    sp = cfg["specialists"]
    chances = specialists.Chances(scorer, group, season, sp["minimum"])
    kept = specialists.lasted(scorer, group, season)
    history = [r | kept[r["pos"]] for r in specialists.history(group, season, chances.report())]
    special_growth = yearly_growth(scorer, people, season, special=True)
    prior, growth = recruiting_prior(scorer, people, season), yearly_growth(scorer, people, season)

    today = date.today()
    edp = teams.expected_picks(mock_rows, mocked, today, tcfg["availability"])

    # Grade everyone in college now
    rows = []
    for a, p in people.items():
        if p["last_season"] != season or not p.get("pos") or a in past or a in group or not (p["fbs"] or a in edp):
            continue
        earliest, latest = draft_window(p, season)
        st = status.get(a, {}).get("status")
        cls = max(earliest, year + 1) if st == "Returning" else earliest
        if cls > year + 2:
            continue
        g = scorer.grade(a, season)
        future = cls > year
        special = p["pos"] in specialists.POSITIONS
        if special and (g is None or not specialists.enough(scorer, a, season, sp["minimum"])):
            continue
        if g is None and a not in edp and not (future and (p.get("recruit_grade") or 0) >= 95):
            continue
        played = sum(min(r["games_rostered"] or 0, 14) for r in p["years"].values())
        snaps = cfg["snaps_per_start"] * p["starts"] + cfg["snaps_per_appearance"] * max(played - p["starts"], 0) if g else 0
        cov = g["coverage"] if g else 0.0
        grade = g["grade"] if g else None
        projected = None
        if special and future:
            # Recruiting ranks say little about kickers, so only his own kicks and typical growth count.
            projected = min(99.0, grade + special_growth.get(min(season - p["hs_year"] + 2, 4), 0) * (1 - grade / 100))
        elif future:
            w = snaps / (snaps + cfg["prior_snaps"])
            years_out = season - p["hs_year"] + 1
            now = grade if grade is not None else 0
            base = w * now + (1 - w) * prior(p.get("recruit_grade"))
            projected = min(99.0, base + growth.get(min(years_out + 1, 4), 0) * (1 - base / 100))
        shown = projected if future else grade
        half = cfg["range"]["base"] + cfg["range"]["per_missing"] * (1 - cov) + cfg["range"]["per_year_out"] * (cls - year)
        bv = None
        if shown is not None and not special:
            # A future grade already carries its own range and prior, so only the position's record counts there.
            tr = trust[p["pos"]] if future else min(trust[p["pos"]], cov / cfg["trust"]["full_coverage"])
            bv = cfg["board_value"]["grade"] * (50 + tr * (shown - 50)) + cfg["board_value"]["position"] * cfg["position_value"][p["pos"]]
        rows.append({"a": a, "p": p, "g": g, "class": cls, "latest": latest, "earliest": earliest, "status": st or ("Eligible" if not future else "Underclassman"),
                     "grade": shown, "current": grade, "board": bv, "coverage": cov, "lo": max(1, shown - half) if shown is not None else None,
                     "hi": min(99, shown + half) if shown is not None else None, "snaps": snaps, "special": special} | (special_chances(chances, p["pos"], g, sp["sigma"]) if special else {}) | (
                         {"confidence": "Medium" if specialists.enough(scorer, a, season, sp["settled"]) else "Low"} if special else {}))

    keep = []
    for cls, limit in ((year, 450), (year + 1, 200), (year + 2, 120)):
        c = sorted((r for r in rows if r["class"] == cls), key=lambda r: -(r["board"] if r["board"] is not None else -1))
        ranked = [r for r in c if r["board"] is not None]
        for r, t in zip(ranked, tiers([r["board"] for r in ranked])):
            r["tier"] = t
        ranked = place_specialists(ranked, [r for r in c if r["special"]])
        for i, r in enumerate(ranked, 1):
            r["rank"] = i
        c = ranked + [r for r in c if r["board"] is None]
        for pos in pos_cfg:
            for i, r in enumerate(sorted((r for r in ranked if r["p"]["pos"] == pos), key=lambda r: -r["grade"]), 1):
                r["pos_rank"] = i
        listed = {id(r) for r in [r for r in c if not r["special"]][:limit]}
        keep += [r for r in c if id(r) in listed or r["a"] in edp or (r["special"] and r["pos_rank"] <= sp["listed"]["now" if cls == year else "later"])]

    # Teams
    table = teams.standings(season)
    coaches = {y: teams.standings(y)["coach"] for y in range(season - 2, season + 1)}
    picks = teams.ledger(table["order"])
    nfl_players = teams.roster(season)
    need = teams.needs(nfl_players, tcfg, season)
    fits = {}
    for a, r in (past | group).items():
        if a in scorer.ref_profiles:
            f, _ = scorer_fits(scorer, a, r)
            if f:
                fits[str(a)] = (r["pos"], f)
    want = teams.demand(nfl_players, fits, arch_cfg, season, coaches, cfg["archetype"]["minimum"])

    current = [r for r in keep if r["class"] == year]
    for r in current:
        e = edp.get(r["a"])
        r["edp"] = e or ({"edp": r["slot"], "mocks": 0, "sigma": sp["sigma"]} if r["special"] else None) or {"edp": max(UNLISTED, r.get("rank", UNLISTED)), "mocks": 0, "sigma": tcfg["availability"]["thin_sigma"]}
    fit_of = lambda r: {f["name"]: f["fit"] for f in r["g"]["fits"]} if r["g"] else {}
    scores = {}
    for t in teams.TEAMS:
        for r in current:
            if r["grade"] is None:
                continue
            pos, f = r["p"]["pos"], fit_of(r)
            shares = {k: v for k, v in want[t, pos]["shares"].items() if k in f}
            match = sum(v * f[k] for k, v in shares.items()) / sum(shares.values()) if shares else 50
            value = teams.value_score(r["rank"], r["edp"]["edp"])
            scores[t, r["a"]] = {"score": teams.target_score(tcfg["target_weights"], need[t, pos]["need"], match, r["grade"], value),
                                 "match": match, "need": need[t, pos]["need"], "value": value}
    team_out, best_for = [], defaultdict(list)
    for t in teams.TEAMS:
        mine = sorted((p for p in picks if p["owner"] == t), key=lambda p: p["overall"])
        for i, pk in enumerate(mine):
            nxt = mine[i + 1]["overall"] if i + 1 < len(mine) else None
            opts = []
            for r in current:
                s = scores.get((t, r["a"]))
                if not s:
                    continue
                e = r["edp"]
                av = teams.available(pk["overall"], e["edp"], e["sigma"])
                an = teams.available(nxt, e["edp"], e["sigma"]) if nxt else None
                lab = teams.label(s["score"], av, an, min(e["edp"], sp["no_reach_after"]) if r["special"] else e["edp"], pk["overall"])
                if av >= 0.10 or lab == "Trade up":
                    opts.append({"id": str(r["a"]), "score": round(s["score"], 1), "avail": round(av, 2), "label": lab,
                                 "need": round(s["need"]), "match": round(s["match"]), "value": round(s["value"])})
                    if av >= 0.25:
                        best_for[r["a"]].append((s["score"] - (15 if lab in ("Reach", "Can wait") else 0),
                                                 {"team": t, "pick": pk["overall"], "round": pk["round"], **opts[-1]}))
            # Players the team could take later, or would be reaching for, go below the ones who fit this pick.
            opts.sort(key=lambda o: (o["label"] == "Trade up", o["label"] in ("Can wait", "Reach"), -o["score"]))
            here = [o for o in opts if o["label"] not in ("Trade up", "Can wait", "Reach")][:7]
            pk["targets"] = here + [o for o in opts if o["label"] in ("Can wait", "Reach")][:max(2, 5 - len(here))]
            if i == 0:
                pk["targets"] += sorted((o for o in opts if o["label"] == "Trade up"), key=lambda o: -o["score"])[:2]
        w, l, d = table["record"][t]
        team_out.append({"abbr": t, "name": teams.NAMES[t], "record": f"{w}-{l}" + (f"-{d}" if d else ""), "coach": table["coach"][t],
                         "needs": {pos: need[t, pos] for pos in pos_cfg}, "demand": {pos: want[t, pos] for pos in pos_cfg}, "picks": mine})

    # Export
    if OUT.exists():
        shutil.rmtree(OUT / "players", ignore_errors=True)
    asof = str(pl.read_parquet(college("pbp", season, season), columns=["wallclock"])["wallclock"].drop_nulls().max())[:10]
    X = [outcomes.features(scorer, r["a"], r["g"], [p for p in pos_cfg if p not in specialists.POSITIONS]) for r in current if r["g"] and not r["special"]]
    chance = dict(zip([r["a"] for r in current if r["g"] and not r["special"]], model.predict_proba(np.array(X))[:, 1]))
    board = []
    for r in keep:
        a, p, g, e = r["a"], r["p"], r["g"], r.get("edp") or {}
        gap = round(e["edp"] - r["rank"]) if e.get("mocks") and r.get("rank") else None
        row = {"id": str(a), "name": p["name"], "pos": p["pos"], "school": p["school"], "draft_year": r["class"], "status": r["status"],
               "grade": r["grade"], "lo": r["lo"], "hi": r["hi"], "board": r["board"], "rank": r.get("rank"), "pos_rank": r.get("pos_rank"), "tier": r.get("tier"),
               "coverage": r["coverage"], "confidence": r.get("confidence") or confidence(r["coverage"], cfg["confidence"]),
               "archetype": g["archetype"] if g else None, "fit": g["fits"][0]["fit"] if g and g["archetype"] else None,
               "edp": e.get("edp") if e.get("mocks") else None, "mocks": e.get("mocks", 0), "gap": gap,
               "height_in": p["height"], "weight_lb": p["weight"], "years_out": season - p["hs_year"] + 1,
               "fits": {f["name"]: f["fit"] for f in g["fits"]} if g else {},
               "pcts": {k: round(v) for k, v in g["pcts"].items() if k not in ("height", "weight")} if g else {}}
        if r["special"]:
            row |= {"slot": r["slot"], "draft_chance": r["drafted"], "nfl_chance": r["nfl"]}
        trend = []
        for y in sorted(p["years"]):
            gy = scorer.grade(a, y)
            if gy:
                trend.append({"season": y, "grade": round(gy["grade"], 1)})
        if len(trend) > 1:
            row["change"] = round(trend[-1]["grade"] - trend[-2]["grade"], 1)
        board.append(row)
        stats = []
        for y in sorted(p["years"]):
            vals = {m["id"]: scorer.values[a, m["id"]][y][0] for m in pos_cfg[p["pos"]] if y in scorer.values.get((a, m["id"]), {})}
            if CAREER.get(p["pos"]) in vals:  # a running total, not that season's count
                k = CAREER[p["pos"]]
                vals[k] = sum(v for s, (v, _) in scorer.values[a, k].items() if s <= y)
            if vals:
                stats.append({"season": y, "values": vals})
        best = sorted(best_for.get(a, []), key=lambda x: -x[0])
        seen, tf = set(), []
        for _, b in best:
            if b["team"] not in seen:
                seen.add(b["team"]), tf.append(b)
        write(f"players/{a}.json", row | {
            "pcts": g["pcts"] if g else {}, "raw_score": g["raw"] if g else None, "current_grade": r["current"],
            "school_id": p["school_id"], "earliest_draft": r["earliest"], "latest_draft": r["latest"], "jersey": p["jersey"],
            "pos_source": p["pos_source"], "stars": p.get("stars"), "recruit_grade": p.get("recruit_grade"), "hs_year": p["hs_year"],
            "seasons": [{"season": y, "school": v["team_location"], "school_id": v["team_id"], "jersey": v["jersey"], "games": v["games_rostered"]}
                        for y, v in sorted(p["years"].items())],
            "fits": g["fits"] if g else [], "trend": trend, "stats": stats, "drills": p.get("drills", {}), "team_fits": tf[:5],
            "similar": similar(scorer, p["pos"], g["pcts"], group if r["special"] else past, results) if g else [], "starter_chance": chance.get(a),
            "mock_range": [e["low"], e["high"]] if e.get("mocks") else None, "status_source": status.get(a, {}).get("source"),
            "config": positions["version"], "data_date": asof})
    board.sort(key=lambda r: (r["draft_year"], r["rank"] or 9999))
    write("board.json", {"players": board})
    write("teams.json", team_out)
    top = [r for r in board if r["draft_year"] == year][:50]
    write("matrix.json", {"players": [r["id"] for r in top],
                          "scores": {t: [round(scores[t, int(r["id"])]["score"]) for r in top] for t in teams.TEAMS}})
    # Percentiles of the drafted players, so the weight lab can rebuild the bar for any set of weights.
    bar = {}
    for pos, ms in pos_cfg.items():
        ids = [m["id"] for m in ms if m["kind"] in ("direct", "proxy")]
        rows_ = [pc for a, pc in scorer.ref_pcts.items() if people[a]["pos"] == pos and scorer.enough_play(pos, pc)]
        bar[pos] = {"metrics": ids, "rows": [[round(pc[i]) if i in pc else None for i in ids] for pc in rows_]}
    write("reference.json", bar)
    write("meta.json", {
        "season": season, "draft_year": year, "generated": str(today), "data_date": asof, "nfl_through": table["through"],
        "versions": {"positions": positions["version"], "archetypes": archetypes["version"], "scoring": cfg["version"], "teams": tcfg["version"]},
        "positions": pos_cfg, "archetypes": arch_cfg, "extra_labels": cfg["extra_labels"], "position_value": cfg["position_value"],
        "board_value": cfg["board_value"], "trust": trust, "full_coverage": cfg["trust"]["full_coverage"], "availability": cfg["availability"],
        "targeting": {"weights": tcfg["target_weights"], "need_weights": tcfg["need_weights"], **tcfg["availability"], "unlisted": UNLISTED, "specialist_sigma": sp["sigma"], "no_reach_after": sp["no_reach_after"]},
        "model_report": report, "specialists": history, "test_classes": tested[1:], "growth": growth,
        "mocks": sorted({(m["source"], m["author"], m["date"], m["url"]) for m in mock_rows}, key=lambda m: (m[2], m[0]), reverse=True)})
    model_report(report, tested, trust, len(past) + sum(r["pick"] is not None for r in group.values()), total, history)
    print(f"{len(board)} prospects; matched {len(past) + sum(r['pick'] is not None for r in group.values())} of {total} drafted players since 2019")
    print("not matched, drafted:", len(missed), "| mocks:", sorted({m[0] for m in mock_miss}), "| status:", sorted({m[0] for m in stat_miss}))
    print("trust", trust, "| growth", growth)


def special_chances(chances, pos, g, sigma):
    drafted = chances.chance(pos, g["raw"], "drafted")
    return {"drafted": drafted, "nfl": max(drafted, chances.chance(pos, g["raw"], "nfl")), "slot": specialists.likely_pick(drafted, sigma)}


def scorer_fits(scorer, a, r):
    g = scorer.grade(a, r["season"] - 1)
    return ({f["name"]: f["fit"] for f in g["fits"]}, g["archetype"]) if g else (None, None)


if __name__ == "__main__":
    main()
