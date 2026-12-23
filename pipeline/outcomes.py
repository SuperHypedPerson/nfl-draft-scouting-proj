"""What happened to past prospects, and an honest test of whether our score predicts it."""
from collections import defaultdict

import numpy as np
import polars as pl
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .sources import nfl

LEVELS = ["Out of league", "Contributor", "Starter", "Star"]


def careers(drafted, last_complete):
    """Snap share by season (out of a full season), and the level reached in the first four seasons."""
    snaps = pl.concat([nfl("snaps", y).select("season", "game_type", "pfr_player_id", "offense_pct", "defense_pct")
                       for y in range(2016, last_complete + 1)], how="vertical_relaxed").filter(pl.col("game_type") == "REG")
    share = snaps.with_columns(p=pl.max_horizontal("offense_pct", "defense_pct")).group_by("pfr_player_id", "season").agg(
        s=pl.col("p").sum())
    by = defaultdict(dict)
    for pid, y, s in share.iter_rows():
        by[pid][y] = s / (17 if y >= 2021 else 16)
    out = {}
    for a, r in drafted.items():
        ys = [by[r["pfr_player_id"]].get(y, 0) for y in range(r["season"], r["season"] + 4)]
        done = r["season"] + 3 <= last_complete
        if (r["allpro"] or 0) + (r["probowls"] or 0) > 0:
            level = 3
        elif sum(s >= 0.5 for s in ys) >= 2:
            level = 2
        elif sum(s >= 0.15 for s in ys) >= 2:
            level = 1
        else:
            level = 0
        # The two newest classes with at least two full seasons get an early check on what has been played so far.
        seen = last_complete - r["season"] + 1
        hit = level >= 2 if done else level == 3 or sum(s >= 0.5 for s in ys) >= (2 if seen == 3 else 1)
        out[a] = {"test": "full" if done else "early" if seen >= 2 else None, "hit": hit, "level": level if done or level == 3 else None, "final": done, "shares": [round(s, 2) for s in ys]}
    return out


def features(scorer, a, g, positions):
    p = scorer.people[a]
    return [g["raw"], g["coverage"], p.get("own", 0.0), g["pcts"].get("size", 50), g["pcts"].get("youth", 50),
            *[float(p["pos"] == q) for q in positions]]


def compare(scorer, drafted, results, positions, rivals):
    """How well each grade picks out future starters, before and after the combine.

    rivals: {pos: (new scorer, old scorer)} where two models compete. The new one passes if it beats the old one on the
    classes with four full seasons and at least ties on the two after them, both before and after the combine.
    """
    out = []
    for pos in positions:
        new, old = rivals.get(pos, (scorer, None))
        row = {"pos": pos}
        for test in ("full", "early"):
            rows = [(a, r) for a, r in drafted.items() if r["pos"] == pos and results[a]["test"] == test and a in new.ref_profiles]
            graded = {(k, before): {a: g["raw"] for a, r in rows if (g := s.grade(a, r["season"] - 1, before=before))}
                      for k, s in (("new", new), ("old", old)) if s for before in (True, False)}
            rows = [(a, r) for a, r in rows if all(a in g for g in graded.values())]
            hit = [results[a]["hit"] for a, _ in rows]
            auc = lambda v: round(float(roc_auc_score(hit, v)), 2) if 0 < sum(hit) < len(hit) else None
            row[test] = {"n": len(rows), "starters": sum(hit), "slot": auc([-r["pick"] for _, r in rows]),
                         **{f"{k}_{'before' if before else 'after'}": auc([g[a] for a, _ in rows]) for (k, before), g in graded.items()}}
        if old:
            f, e = row["full"], row["early"]
            row["passes"] = all(f[f"new_{t}"] > f[f"old_{t}"] and e[f"new_{t}"] >= e[f"old_{t}"] for t in ("before", "after"))
        out.append(row)
    return out


def evaluate(scorer, drafted, results, positions, min_auc_gain=0.0):
    """Train on earlier classes, test on the next one. Drafted players only, target: Starter or better."""
    rows = []
    for a, r in drafted.items():
        if a in results and results[a]["final"] and a in scorer.ref_profiles:
            g = scorer.grade(a, r["season"] - 1)
            if g:
                rows.append((r["season"], r["pos"], features(scorer, a, g, positions), int(results[a]["level"] >= 2), -np.log(r["pick"]), g["raw"], a))
    years = sorted({r[0] for r in rows})
    preds = defaultdict(list)
    for y in years[1:]:
        tr, te = [r for r in rows if r[0] < y], [r for r in rows if r[0] == y]
        X, Y = np.array([r[2] for r in tr]), np.array([r[3] for r in tr])
        T = np.array([r[2] for r in te])
        lin = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(X, Y)
        mono = [1, 0, 1, 0, 1] + [0] * len(positions)
        gbm = HistGradientBoostingClassifier(max_depth=3, max_iter=80, learning_rate=0.05, min_samples_leaf=25,
                                             monotonic_cst=mono, random_state=0).fit(X, Y)
        slot = LogisticRegression().fit(np.array([[r[4]] for r in tr]), Y)
        preds["y"] += [r[3] for r in te]
        preds["pos"] += [r[1] for r in te]
        preds["Weighted score"] += [r[5] for r in te]
        preds["Simple model"] += list(lin.predict_proba(T)[:, 1])
        preds["Tree model"] += list(gbm.predict_proba(T)[:, 1])
        preds["Draft slot"] += list(slot.predict_proba(np.array([[r[4]] for r in te]))[:, 1])
    y, pos = np.array(preds["y"]), np.array(preds["pos"])
    names = ["Draft slot", "Weighted score", "Simple model", "Tree model"]
    report = []
    for q in ["All", *positions]:
        m = np.ones(len(y), bool) if q == "All" else pos == q
        if m.sum() < 20 or len(set(y[m])) < 2:
            continue
        report.append({"pos": q, "n": int(m.sum()), "starters": int(y[m].sum()),
                       **{n: round(float(roc_auc_score(y[m], np.array(preds[n])[m])), 2) for n in names}})
    final = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(
        np.array([r[2] for r in rows]), np.array([r[3] for r in rows]))
    return report, years, final
