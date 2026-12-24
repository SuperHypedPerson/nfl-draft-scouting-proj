import csv
from collections import Counter

import pytest

from pipeline.line import regular
from pipeline.players import add_positions, draft_window, norm, tackle_shares
from pipeline.score import archetype_fits, percentile, raw_score
from pipeline.sources import ROOT, config
from pipeline.teams import TEAMS, available, future, label, ledger, target_score

POS = config("positions")["positions"]
ARCH = config("archetypes")["archetypes"]
RULES = config("scoring")["archetype"]
AVAIL = config("scoring")["availability"]


@pytest.mark.parametrize("pos", POS)
def test_weights_total_100(pos):
    assert sum(m["w"] for m in POS[pos]) == 100


@pytest.mark.parametrize("group", ["trial", "replaced"])
def test_side_model_weights_total_100(group):
    assert all(sum(m["w"] for m in ms) == 100 for ms in config("compare")[group].values())


OT = POS["OT"]
FULL = AVAIL | {"combine": 1.0}


def test_honors_keep_a_fifth_before_and_after_the_combine():
    pcts = {"honors": 95, "youth": 50, "weight": 50}
    for after in (False, True):
        assert raw_score(OT, pcts, FULL, 50, after)[0] == pytest.approx(59)


def test_a_gap_counts_as_average_and_lowers_coverage():
    full = {"honors": 45, "youth": 80, "weight": 80, "bend": 50, "speed": 80, "burst": 80}
    skipped = {k: v for k, v in full.items() if k != "bend"}
    assert raw_score(OT, skipped, FULL, 50, True)[0] == pytest.approx(raw_score(OT, full, FULL, 50, True)[0])
    assert raw_score(OT, skipped, FULL, 50, True)[1] == pytest.approx(0.77)
    # Before the combine youth and weight share the other four fifths, whatever he later runs.
    assert raw_score(OT, full, FULL, 50, False)[0] == pytest.approx(0.2 * 45 + 0.8 * 80)


def person(listed, weight, **more):
    return {"years": {2026: {"position_abbreviation": listed}}, "last_season": 2026, "height": 76, "weight": weight} | more


def test_position_labels():
    people = {1: person("DB", 210), 2: person("DB", 185), 3: person("DB", 197), 4: person("DB", 210), 5: person("CB", 215),
              6: person("OL", 310, recruit_pos="OT"), 7: person("OL", 310, recruit_pos="OT"), 8: person("DB", 185)}
    tackles = {1: (0.6, 60), 2: (0.35, 60), 3: (0.5, 60), 4: (0.6, 10), 5: (0.7, 60), 8: (0.35, 60)}
    hand = {7: {"position": "IOL", "also": ""}, 8: {"position": "S", "also": "CB"}}
    add_positions(people, {}, {}, hand, tackles, config("scoring")["secondary"])
    got = {a: (p["pos"], p["pos_alt"], p["pos_source"], p["pos_confidence"]) for a, p in people.items()}
    assert got[1] == ("S", None, "play", "high") and got[2] == ("CB", None, "play", "high")
    assert got[3][1:] == ("CB" if got[3][0] == "S" else "S", "play", "low")
    assert got[4] == ("S", "CB", "size estimate", "low")  # too few tackles for the rule
    assert got[5] == ("CB", None, "roster", "high")  # a clear roster label wins over the rule
    assert got[6] == ("OT", "IOL", "recruiting", "low")
    assert got[7] == ("IOL", None, "hand", "high") and got[8] == ("S", "CB", "hand", "low")


def test_tackle_share_is_weighted_by_tackles():
    assert tackle_shares([(1, 0.5, 10), (1, 0.8, 30)]) == {1: (pytest.approx(0.725), 40)}


def test_only_regular_linemen_are_graded():
    rule = config("scoring")["linemen"]
    assert regular({2025: (0, 5), 2026: (11, 11)}, rule) and regular({2026: (0, 2)}, rule) and regular({}, rule)
    assert not regular({2025: (2, 5), 2026: (0, 11)}, rule)


def test_hand_kept_grade_files_have_sources():
    for r in csv.DictReader(open(ROOT / "data" / "honors.csv", newline="")):
        assert 2015 <= int(r["season"]) <= 2026 and r["player"] and r["school"] and r["source"].startswith("https://"), r
    for r in csv.DictReader(open(ROOT / "data" / "positions.csv", newline="")):
        assert r["position"] in POS and (not r["also"] or r["also"] in POS) and r["source"].startswith("https://"), r


# The made-up receiver from the spec
SAMPLE = {"rypta": 88, "team_share": 81, "top40": 84, "fd_td": 79, "breakout": 76, "speed": 70, "yac": 58,
          "contested_catch": 90, "burst": 86, "size": 92, "drop_rate": 62, "behind_line": 85}


def test_worked_example_raw_score():
    full, coverage = raw_score([m | {"kind": "direct"} for m in POS["WR"]], SAMPLE, AVAIL)
    assert round(full, 1) == 80.6 and coverage == 1


def test_worked_example_archetypes():
    fits, name = archetype_fits(ARCH["WR"], SAMPLE, RULES)
    got = {f["name"]: round(f["fit"]) for f in fits}
    assert got == {"Boundary X": 100, "Separator": 95, "Deep threat": 85, "After-catch weapon": 79}
    assert name == ["Boundary X", "Separator"]


def test_missing_metric_lowers_coverage_and_is_not_zero():
    ms = [{"id": "a", "w": 50, "kind": "direct"}, {"id": "b", "w": 50, "kind": "film"}]
    assert raw_score(ms, {"a": 80}, AVAIL) == (80, 0.5)
    assert raw_score(ms, {}, AVAIL) == (None, 0)


def test_stand_in_is_flagged():
    fits, _ = archetype_fits(ARCH["WR"], {"big_catch": 90, "ypr": 80}, RULES)
    assert next(f for f in fits if f["name"] == "Deep threat")["estimated"]


def test_percentile_bounds():
    assert percentile(-9, [1, 2, 3]) == 1 and percentile(9, [1, 2, 3]) == 99 and percentile(2, [1, 2, 3]) == 50


def test_availability_matches_spec():
    got = [round(available(k, 12, 0.30), 2) for k in (5, 11, 14, 20)]
    assert got[0] > 0.99 and got[1:] == [0.67, 0.35, 0.05]


def test_target_score_example():
    assert round(target_score(config("teams")["target_weights"], 79.5, 100, 80.6, 70), 1) == 83.5


def test_label_order():
    assert label(90, 1.0, 0.9, 60, 10) == "Can wait"
    assert label(90, 0.99, 0.1, 20, 10) == "Reach"
    assert label(75, 0.5, 0.0, 10, 10) == "Target"
    assert label(85, 0.1, 0.0, 5, 10) == "Trade up"


def test_ledger_and_the_dallas_green_bay_swap():
    for a, b in (("DAL", "GB"), ("GB", "DAL")):
        order = [a, b, *[t for t in TEAMS if t not in (a, b)]]
        picks = ledger(order, 2027)
        assert {p["owner"] for p in picks} <= set(TEAMS) and [p["overall"] for p in picks] == list(range(1, len(picks) + 1))
        assert sum(not p["comp"] for p in picks) == 224
        assert picks[0]["owner"] == "NYJ" and picks[1]["owner"] == "DAL"


def rows(name):
    with open(ROOT / "data" / name) as f:
        return list(csv.DictReader(f))


def test_trades_name_real_teams():
    trades, swaps = rows("pick_trades.csv"), rows("pick_swaps.csv")
    for r in trades + rows("comp_picks.csv"):
        assert r["original"] in TEAMS and r["owner"] in TEAMS and r["source"].startswith("http")
    moved = [(r["year"], r["round"], r["original"]) for r in trades]
    for r in swaps:
        assert {*r["teams"].split(), r["earlier"], r["later"]} <= set(TEAMS) and r["source"].startswith("http")
        moved += [(r["year"], r["round"], t) for t in r["teams"].split()]
    assert len(moved) == len(set(moved)), "a pick is listed twice"


def test_compensatory_picks_follow_the_league_rules():
    comp = rows("comp_picks.csv")
    assert all(3 <= int(r["round"]) <= 7 for r in comp)
    for year in {r["year"] for r in comp}:
        normal = Counter(r["original"] for r in comp if r["year"] == year and r["kind"] != "special")
        assert sum(normal.values()) <= 32 and max(normal.values(), default=0) <= 4
    third = [p for p in ledger(TEAMS, 2027) if p["round"] == 3]
    assert [bool(p["comp"]) for p in third] == [False] * 32 + [True] * (len(third) - 32) and third[-1]["comp"] == "special"


def test_later_drafts_account_for_every_pick():
    later = future([2028, 2029])
    for i in (0, 1):
        assert sum(len(t[i]["owned"]) for t in later.values()) == len(ledger(TEAMS, 2028 + i))
    assert any(p["original"] == "NE" and p["round"] == 1 for p in later["PHI"][0]["owned"])
    assert any(p["owner"] == "PHI" and p["round"] == 1 for p in later["NE"][0]["sent"])


def test_draft_stock_never_enters_the_grade():
    """Only score.py makes grades, and it must not know about mocks, picks or recruiting."""
    ids = {m["id"] for ms in POS.values() for m in ms}
    assert not ids & {"edp", "pick", "mocks", "recruit_grade", "stars", "rank"}
    source = (ROOT / "pipeline" / "score.py").read_text()
    for word in ("mock", "edp", "recruit", '"pick"', '"round"'):
        assert word not in source


def test_names_and_windows():
    assert norm("A'Mauri Washington Jr.") == norm("AMauri Washington")
    assert norm("Ryan Coleman-Williams") == "ryan coleman williams"
    assert draft_window({"hs_year": 2023}, 2026) == (2027, 2028)
    assert draft_window({"hs_year": 2025}, 2026) == (2028, 2030)
