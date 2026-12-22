import json

import numpy as np
import pytest

from pipeline.run import place_specialists
from pipeline.players import draft_window, nfl_position
from pipeline.sources import ROOT, config
from pipeline.specialists import POSITIONS, _above_curve, likely_pick
from pipeline.teams import available

SIGMA = config("scoring")["specialists"]["sigma"]
BOARD = json.loads((ROOT / "web/public/data/board.json").read_text())["players"]


@pytest.mark.parametrize("chance", [0.02, 0.3, 0.7])
def test_likely_pick_reproduces_the_draft_chance(chance):
    """The chance he is gone after the last pick has to be the chance he is drafted at all."""
    assert 1 - available(257.5, likely_pick(chance, SIGMA), SIGMA) == pytest.approx(chance, abs=0.005)


def test_drafted_specialists_go_late_like_they_have_in_the_past():
    pick = likely_pick(0.3, SIGMA)
    gone = lambda k: (1 - available(k + 0.5, pick, SIGMA)) / 0.3
    assert gone(100) < 0.08 and 0.4 < gone(190) < 0.65  # 2 of 46 since 2015 went in the first 100; the median is about 190


def test_punts_are_compared_with_the_same_spot():
    spot = np.repeat(np.arange(35, 95, 5), 4)
    net = 20 + spot * 0.3
    assert np.allclose(_above_curve(spot, net), 0, atol=1e-6)
    better = _above_curve(spot, net + np.tile([5, -5, 5, -5], 12))
    assert better[0] > 4 and better[1] < -4


def test_placing_specialists_keeps_everyone_else_in_order():
    ranked = [{"id": i, "board": 90 - i, "tier": 1 + i // 4} for i in range(10)]
    out = place_specialists(ranked, [{"id": "k", "slot": 4.2}, {"id": "p", "slot": 400}])
    assert [r["id"] for r in out] == [0, 1, 2, "k", 3, 4, 5, 6, 7, 8, 9, "p"]
    assert out[3]["board"] == ranked[3]["board"] and [r["board"] for r in out] == sorted((r["board"] for r in out), reverse=True)


def test_specialists_stay_four_years():
    assert draft_window({"hs_year": 2024, "pos": "K"}, 2026)[0] == 2028 and draft_window({"hs_year": 2024, "pos": "WR"}, 2026)[0] == 2027
    assert nfl_position("RB", "K") == "K"


def test_the_board_is_realistic_about_specialists():
    now = [p for p in BOARD if p["draft_year"] == config("scoring")["draft_year"] and p["pos"] in POSITIONS]
    assert {p["pos"] for p in now} == set(POSITIONS)
    assert 1 < sum(p["draft_chance"] for p in now) < 8  # about four go in a normal year
    assert all(p["rank"] > 100 and p["nfl_chance"] >= p["draft_chance"] and p["confidence"] != "High" for p in now)
