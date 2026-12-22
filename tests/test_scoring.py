import csv

import pytest

from pipeline.players import draft_window, norm
from pipeline.score import archetype_fits, percentile, raw_score
from pipeline.sources import ROOT, config
from pipeline.teams import TEAMS, available, label, ledger, target_score

POS = config("positions")["positions"]
ARCH = config("archetypes")["archetypes"]
RULES = config("scoring")["archetype"]
AVAIL = config("scoring")["availability"]


@pytest.mark.parametrize("pos", POS)
def test_weights_total_100(pos):
    assert sum(m["w"] for m in POS[pos]) == 100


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
        picks = ledger(order)
        assert len(picks) == 224 and {p["owner"] for p in picks} <= set(TEAMS)
        assert picks[0]["owner"] == "NYJ" and picks[1]["owner"] == "DAL"


def test_trades_name_real_teams():
    with open(ROOT / "data" / "pick_trades.csv") as f:
        for r in csv.DictReader(f):
            assert r["original"] in TEAMS and r["owner"] in TEAMS and r["source"].startswith("http")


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
