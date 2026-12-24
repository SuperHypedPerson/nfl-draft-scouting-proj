"""Grades and archetypes.

1. Pull each season's number toward the position average by sample size.
2. Express it in standard deviations against that season's regulars at the position.
3. Blend seasons 55/30/15, then credit schedule strength for metrics that are not already adjusted.
4. Turn it into a percentile against players drafted at that position.
5. Weight the percentiles; missing metrics are left out and lower the coverage figure. At the positions under "fill" in
   config/positions.yaml they count as average instead.
6. Rescale so 80 means "better than 80% of players drafted at that position".
"""
from bisect import bisect_left, bisect_right
from collections import defaultdict

import numpy as np

ADJUSTED = {"epa_db", "epa_rush", "std_epa", "cpoe", "top40", "size", "youth", "starts", "breakout", "career_db", "penalties"}
SAMPLE = {  # metric -> (steadying constant key, minimum sample to count as a regular)
    **{m: ("dropbacks", 150) for m in ("epa_db", "sack_rate", "std_epa")},
    **{m: ("attempts", 120) for m in ("cpoe", "deep_rate", "int_rate")},
    **{m: ("carries", 60) for m in ("epa_rush", "success", "explosive", "after_line", "open_yards", "workload")},
    **{m: ("team_throws", 120) for m in ("rypta", "team_share")},
    **{m: ("catches", 15) for m in ("fd_td", "ypr", "big_catch", "yac", "behind_line")},
    **{m: ("field_goals", 8) for m in ("fg_over", "fg_pct")},
    "fg_long": ("long_field_goals", 4), "fg_short": ("field_goals", 6), "touchback": ("kickoffs", 25), "xp_pct": ("extra_points", 15),
    **{m: ("punts", 25) for m in ("net_over", "gross_over", "returns", "return_rate", "net_avg", "gross_avg")},
    **{m: ("short_punts", 10) for m in ("pin", "punt_tb")},
}
# Kicks are already measured against the average from the same spot, and the opponent has little say in them.
ADJUSTED |= {"fg_over", "fg_pct", "fg_long", "fg_short", "touchback", "xp_pct", "net_over", "gross_over", "returns", "return_rate",
             "net_avg", "gross_avg", "pin", "punt_tb"}
CAREER = {"QB": "career_db", "K": "career_fg", "P": "career_punts"}
GAMES = ("games", 5)
ATHLETIC = {"athletic", "speed", "burst", "bend"}


def percentile(value, ref):
    """Mid-rank percentile, 1 to 99, so nobody is ever scored as perfect or worthless."""
    lo, hi = bisect_left(ref, value), bisect_right(ref, value)
    return float(np.clip(100 * (lo + hi) / 2 / len(ref), 1, 99))


def raw_score(metrics, pcts, avail, fill=None, after=False):
    """Weighted percentile and coverage. metrics: [{id, w, kind}], pcts: {id: percentile}.

    With fill, a missing input counts as that percentile. Combine rows count only after the combine, and a "fixed" row
    keeps its share of the whole either way.
    """
    if fill is not None:
        use = [m for m in metrics if avail.get(m["kind"], 0)]
        total = sum(m["w"] for m in use)
        got = lambda ms: sum(m["w"] * pcts.get(m["id"], fill) for m in ms)
        fixed = [m for m in use if m.get("fixed")]
        rest = [m for m in use if not m.get("fixed") and (after or m["kind"] != "combine")]
        share = sum(m["w"] for m in fixed) / total
        raw = got(fixed) / total + (1 - share) * got(rest) / sum(m["w"] for m in rest)
        return raw, sum(m["w"] for m in fixed + rest if m["id"] in pcts) / 100
    num = den = 0.0
    for m in metrics:
        p, a = pcts.get(m["id"]), avail.get(m["kind"], 0)
        if p is not None and a:
            num, den = num + m["w"] * p * a, den + m["w"] * a
    return (num / den if den else None), den / 100


def archetype_fits(defs, pcts, rules):
    """Fit per archetype, whether it leans on a stand-in, and how much of the definition was measured."""
    out = []
    for name, d in defs.items():
        num = seen = total = 0.0
        estimated = False
        for metric, target, w, *stand_in in d["traits"]:
            total += w
            p = pcts.get(metric)
            if p is None and stand_in:
                p, estimated = pcts.get(stand_in[0]), True
            if p is not None:
                num, seen = num + w * min(1.0, p / target), seen + w
        if seen:
            out.append({"name": name, "fit": round(100 * num / seen, 1), "measured": round(seen / total, 2),
                        "estimated": estimated, "targets": sum(t[1] for t in d["traits"]) / len(d["traits"])})
    # An archetype can only be the headline when at least half of its definition was measured.
    out.sort(key=lambda f: (f["measured"] < rules["measured_share"], -f["fit"], -f["targets"]))
    ok = [f for f in out if f["measured"] >= rules["measured_share"]]
    if not ok or ok[0]["fit"] < rules["minimum"]:
        label = None
    else:
        label = [f["name"] for f in ok[:2] if ok[0]["fit"] - f["fit"] <= rules["hybrid_gap"]]
    return out, label


class Scorer:
    def __init__(self, cfg, positions, archetypes, features, people, fill=None, background=None):
        self.fill, self.background = fill or {}, background or {}
        self.after = set()  # players whose own class has had its combine
        self.cfg, self.positions, self.archetypes, self.people = cfg, positions, archetypes, people
        self.avail = cfg["availability"] | {"combine": 1.0}
        self.values = defaultdict(dict)  # (athlete, metric) -> {season: (value, n)}
        for r in features.iter_rows():
            aid, metric, value, n, season = r
            if aid in people:
                # Rounded so that ties stay ties however the rows were summed.
                self.values[aid, metric][season] = (round(value, 9) if value is not None else value, n)
        self.low = {(pos, m["id"]) for pos, ms in positions.items() for m in ms if m.get("low")} | {("P", "returns"), ("P", "return_rate")}
        self.low |= {(pos, m["id"]) for pos, ms in self.background.items() for m in ms if m.get("low")}
        self.regulars = self._regulars()

    def _wanted(self, pos):
        """Metrics used by this position's weights or archetypes, minus the ones handled by hand."""
        ids = {m["id"] for m in self.positions[pos] + self.background.get(pos, [])}
        for a in self.archetypes[pos].values():
            for t in a["traits"]:
                ids |= {t[0], *t[3:]}
        return ids - {"size", "weight", "youth", "starts", "breakout", "honors", *CAREER.values()}

    def _regulars(self):
        """Mean and spread of each metric among each season's regulars at a position."""
        pool = defaultdict(list)
        for (aid, metric), seasons in self.values.items():
            pos = self.people[aid].get("pos")
            need = SAMPLE.get(metric, GAMES)[1]
            for y, (v, n) in seasons.items():
                if pos and n >= need and self.people[aid]["fbs"]:
                    pool[pos, metric, y].append(v)
        return {k: (np.mean(v), np.std(v) or 1.0) for k, v in pool.items() if len(v) >= 20}

    def z(self, aid, pos, metric, through, sos):
        seasons = self.values.get((aid, metric), {})
        parts = []
        steady = self.cfg["steady"][SAMPLE.get(metric, GAMES)[0]]
        years = sorted((y for y in seasons if y <= through), reverse=True)[:3]
        for y in years:
            base = self.regulars.get((pos, metric, y))
            if not base:
                continue
            v, n = seasons[y]
            z = float(np.clip((v - base[0]) / base[1], -4, 4)) * n / (n + steady)
            if metric not in ADJUSTED:
                lift = self.cfg["schedule_weight"] * sos.get(y, 0.0)
                z += -lift if (pos, metric) in self.low else lift
            parts.append((self.cfg["season_blend"][min(through - y, 2)], z))
        return round(sum(w * z for w, z in parts) / sum(w for w, _ in parts), 9) if parts else None

    def career(self, aid, metric, through):
        """A per-game number over every season it was recorded, weighted by games."""
        got = [(v, n) for y, (v, n) in self.values.get((aid, metric), {}).items() if y <= through]
        games = sum(n for _, n in got)
        return round(sum(v * n for v, n in got) / games, 9) if games else None

    def profile(self, aid, through, pos=None, wait=0):
        """All standardised inputs for a player as he looked after a given season. wait: years until he can be drafted."""
        p = self.people[aid]
        pos = pos or p["pos"]
        sos = p.get("sos", {})
        out = {m: self.z(aid, pos, m, through, sos) for m in self._wanted(pos)}
        out["youth"] = through - p["hs_year"] + 1 + wait
        out["height"], out["weight"] = p["height"], p["weight"]
        if pos in CAREER:
            out[CAREER[pos]] = sum(v for y, (v, _) in self.values.get((aid, CAREER[pos]), {}).items() if y <= through) or None
        if pos in ("WR", "TE"):
            bar = 0.20 if pos == "WR" else 0.15
            ys = [y for y, (v, n) in self.values.get((aid, "yards_share"), {}).items() if v >= bar and n >= 120 and y <= through]
            seen = [y for y in p["years"] if y <= through]
            # Never broke out: one year worse than doing it now.
            out["breakout"] = (min(ys) if ys else through + 1) - p["hs_year"] + 1 if seen else None
        if p.get("starts") is not None:
            out["starts"] = p["starts"]
        for m in self.positions[pos]:
            if m.get("career"):
                out[m["id"]] = self.career(aid, m["career"], through)
            elif m["id"] == "honors":
                out["honors"] = self.cfg["honors"]["won" if any(y <= through for y in p.get("honors", ())) else "none"]
            elif m["id"] in p.get("given", {}):
                out[m["id"]] = p["given"][m["id"]]
        out |= p.get("athletic", {}) if pos == p["pos"] else p.get("athletic_alt", {})
        return {k: v for k, v in out.items() if v is not None}

    def build_reference(self, drafted, since=2019):
        """drafted: {athlete: draft row}. The bar every percentile is measured against: those drafted from `since` on."""
        self.after |= set(drafted)
        drafted = {a: r for a, r in drafted.items() if self.people[a]["pos"] in self.positions}
        self.ref_profiles = {a: self.profile(a, r["season"] - 1) for a, r in drafted.items()
                             if self.people[a]["last_season"] >= r["season"] - 2}
        bar = {a: prof for a, prof in self.ref_profiles.items() if drafted[a]["season"] >= since}
        self.bar = set(bar)
        pool = defaultdict(list)
        for a, prof in bar.items():
            for m, v in prof.items():
                pool[self.people[a]["pos"], m].append(v)
        # Metrics with no history are compared with this season's FBS regulars instead.
        season = self.cfg["season"]
        for pos, ms in self.positions.items():
            for m in ms:
                if m.get("ref") == "season":
                    need = SAMPLE.get(m["id"], GAMES)[1]
                    pool[pos, m["id"]] = [
                        z for (a, k), ys in self.values.items()
                        if k == m["id"] and self.people[a].get("pos") == pos and ys.get(season, (0, 0))[1] >= need
                        and (z := self.z(a, pos, k, season, self.people[a].get("sos", {}))) is not None]
        self.ref = {k: sorted(v) for k, v in pool.items() if len(v) >= 15}
        self.ref_pcts = {a: self.percentiles(self.people[a]["pos"], prof) for a, prof in self.ref_profiles.items()}
        # The bar has to use the same metrics as the player, so keep one without combine testing and one with it.
        raws = defaultdict(list)
        for a, prof in bar.items():
            pos = self.people[a]["pos"]
            pc = self.percentiles(pos, prof)
            if self.enough_play(pos, pc):
                for tested in (False, True):
                    if tested <= (pos in self.fill or self.tested(pc)):
                        raws[pos, tested].append(self.raw(pos, pc, tested)[0])
        self.ref_raw = {k: sorted(v) for k, v in raws.items()}

    def raw(self, pos, pc, after):
        """Weighted score and coverage, with or without combine testing."""
        return raw_score(self.positions[pos], self.mask(pos, pc, after), self.avail, self.fill.get(pos), after)

    @staticmethod
    def tested(pc):
        return any(k in pc for k in ATHLETIC)

    @staticmethod
    def mask(pos, pc, tested):
        return pc if tested else {k: v for k, v in pc.items() if k not in ATHLETIC}

    def enough_play(self, pos, pc):
        """At least half of the skill weight that free data can fill has to be there."""
        if pos in ("OT", "IOL") and pos in self.fill:  # no blocking stats exist, so ask only that he was on the roster for most of a season
            return "penalties" in pc
        skill = [m for m in self.positions[pos] if m["group"] == "skill" and m["kind"] in self.avail and not m.get("ref")]
        have = sum(m["w"] for m in skill if m["id"] in pc)
        if pos in self.fill:  # gaps count as average here, so one measured skill is enough
            return have > 0
        return have >= 0.5 * sum(m["w"] for m in skill)

    def percentiles(self, pos, prof):
        out = {}
        for m, v in prof.items():
            if m == "honors":
                out[m] = float(v)
            elif m == "starts":
                out[m] = float(np.clip(100 * v / 26, 1, 99))
            elif (pos, m) in self.ref:
                p = percentile(v, self.ref[pos, m])
                out[m] = 100 - p if (pos, m) in self.low else p
        sizes = [out[k] for k in ("height", "weight") if k in out]
        if sizes:
            # Height matters most outside, weight inside.
            w = {"IDL": (0.3, 0.7), "RB": (0.2, 0.8), "IOL": (0.4, 0.6)}.get(pos, (0.5, 0.5))
            out["size"] = w[0] * out.get("height", sizes[0]) + w[1] * out.get("weight", sizes[0])
        return out

    def grade(self, aid, through, pos=None, before=False, wait=0):
        """before: leave out combine testing even where he has it, to grade him as he looked in the winter."""
        pos = pos or self.people[aid]["pos"]
        prof = self.profile(aid, through, pos, wait)
        pc = self.percentiles(pos, prof)
        if not self.enough_play(pos, pc):
            return None
        after = aid in self.after and through >= self.people[aid]["last_season"] if pos in self.fill else self.tested(pc)
        after = after and not before
        pc = self.mask(pos, pc, after)
        raw, cov = self.raw(pos, pc, after)
        g = percentile(raw, self.ref_raw[pos, after])
        # Beyond the best and worst drafted players the percentile is flat; the raw score keeps them in order.
        g = float(np.clip(g + (raw - 50) / 100, 1, 99.9))
        fits, label = archetype_fits(self.archetypes[pos], pc, self.cfg["archetype"])
        if pos in self.fill:  # weight alone says nothing about style
            fits = [f for f in fits if f["measured"] >= self.cfg["archetype"]["measured_share"]]
        return {"raw": raw, "grade": g, "coverage": cov, "pcts": pc, "fits": fits, "archetype": label}
