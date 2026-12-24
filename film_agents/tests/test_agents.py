import json

import pytest

from film_agents import config, finder, pipeline, players, report, secondary, verify
from film_agents.__main__ import queue
from film_agents.analyst import (
    Note, Play, analyse, batches, hide_number, parse_clock, scan, scan_window,
)
from film_agents.finder import Finder, Video, classify, film_season
from film_agents.gemini import BadAnswer, Clip, DailyQuota, Gemini
from film_agents.http import ApiError
from film_agents.players import Identity
from film_agents.traits import POSITIONS

RECORD = {
    "id": "123", "name": "Jordan Sample Jr.", "pos": "WR", "school": "Texas A&M", "jersey": 7,
    "seasons": [
        {"season": 2025, "school": "Rice", "jersey": "12"},
        {"season": 2026, "school": "Texas A&M", "jersey": "07"},
    ],
}
PLAYER = players.parse(RECORD)
WHO = Identity("Texas A&M", "7", "WR")


def reply(payload, reason="STOP"):
    content = {"parts": [{"text": json.dumps(payload)}]}
    return {"candidates": [{"finishReason": reason, "content": content}]}


class FakeSend:
    """Stands in for the network. Each step is a reply, an error or a function of the body."""

    def __init__(self, *steps):
        self.steps, self.bodies, self.urls = list(steps), [], []

    def __call__(self, url, key, body=None, timeout=0):
        assert key not in url
        self.urls.append(url)
        self.bodies.append(json.loads(json.dumps(body)))
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step(body) if callable(step) else step


def gemini(*steps):
    send = FakeSend(*steps)
    return Gemini("k3y", send=send, sleep=lambda s: None), send


def prompt_of(body):
    return body["contents"][0]["parts"][-1]["text"]


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    monkeypatch.setattr(config, "CACHE", tmp_path / "cache")


# --- who to look for ---------------------------------------------------------

def test_jersey_follows_the_season():
    assert players.identity(PLAYER, 2025) == Identity("Rice", "12", "WR")
    assert players.identity(PLAYER, 2026) == WHO
    assert players.identity(PLAYER, 2024) is None


def test_career_video_needs_one_number():
    assert players.identity(PLAYER, None) is None
    same = players.parse({**RECORD, "seasons": RECORD["seasons"][1:]})
    assert players.identity(same, None) == WHO


def test_current_jersey_is_not_applied_to_old_seasons():
    rows = [{"season": 2025, "school": "Rice"}, {"season": 2026, "school": "Texas A&M"}]
    assert set(players.parse({**RECORD, "seasons": rows}).seasons) == {2026}


@pytest.mark.parametrize("raw,want", [("07", "7"), (7, "7"), ("#7", "7"), ("0", "0"), ("00", "00"), ("", None), (None, None), ("7?", None)])
def test_number(raw, want):
    assert players.number(raw) == want


def test_player_id_cannot_leave_the_folder():
    with pytest.raises(ValueError):
        players.load("../secret")
    with pytest.raises(ValueError):
        report.path("../secret")


def test_queue_skips_kickers_and_puts_unstudied_first():
    folder = config.DATA / "players"
    folder.mkdir(parents=True)
    for i, pos in (("1", "QB"), ("2", "K"), ("3", "CB"), ("4", "WR")):
        (folder / f"{i}.json").write_text(json.dumps({**RECORD, "id": i, "pos": pos}))
    (config.DATA / "board.json").write_text(json.dumps({"players": [{"id": i} for i in "1243"]}))
    report.save(report.finish(report.load("1"), "QB"))
    assert queue(5) == ["4", "3", "1"]


# --- finding film ------------------------------------------------------------

@pytest.mark.parametrize("title,kind", [
    ("Jordan Sample EVERY SNAP vs LSU", "every_snap"),
    ("Jordan Sample All Targets 2026", "every_snap"),
    ("Jordan Sample 2026 Highlights", "highlights"),
    ("Texas A&M vs LSU Highlights", "highlights"),
    ("Texas A&M vs LSU Full Game", "game"),
    ("Jordan Sample reacts to Texas A&M highlights", None),
    ("CFB 27 Gameplay Jordan Sample highlights", None),
    ("2027 Mock Draft: Jordan Sample", None),
    ("Jordan Sample high school highlights", None),
])
def test_classify(title, kind):
    assert classify(title) == kind


@pytest.mark.parametrize("title,published,season", [
    ("Sample 2025 highlights", "2026-07-01", 2025),
    ("Sample highlights", "2026-02-01", 2025),
    ("Sample highlights", "2026-10-01", 2026),
    ("Sample 2025-26 highlights", "2026-07-01", 2025),
    ("Sample 2027 NFL Draft highlights", "2026-12-01", 2026),
    ("Sample career highlights", "2026-12-01", None),
    ("Sample 2024 and 2025 highlights", "2026-12-01", None),
])
def test_film_season(title, published, season):
    assert film_season(title, published) == season


def youtube(*videos):
    def send(url, key, body=None, timeout=0):
        if "/search?" in url:
            return {"items": [{"id": {"videoId": v["id"]}} for v in videos]}
        return {"items": [{
            "id": v["id"],
            "snippet": {"title": v["title"], "channelTitle": "c", "publishedAt": "2026-11-01T00:00:00Z"},
            "contentDetails": {"duration": v.get("duration", "PT8M")},
            "status": {"privacyStatus": v.get("privacy", "public"), "embeddable": True},
        } for v in videos]}
    return send


def test_finder_prefers_full_evidence_and_drops_strangers():
    found = Finder("k", send=youtube(
        {"id": "hl", "title": "Jordan Sample Highlights"},
        {"id": "ev", "title": "Jordan Sample Every Snap vs LSU"},
        {"id": "other", "title": "Marcus Sample Every Snap"},
        {"id": "gone", "title": "Jordan Sample Every Snap", "privacy": "unlisted"},
        {"id": "short", "title": "Jordan Sample Every Snap", "duration": "PT20S"},
        {"id": "hs", "title": "Jordan Sample highlights 2022"},
        {"id": "team", "title": "Texas A&amp;M vs LSU Full Game 2026"},
    )).find(PLAYER, want=5)
    assert [v.id for v in found] == ["ev", "team", "hl"]


def test_search_results_expire_after_30_days():
    clock = [1_000_000.0]
    f = Finder("k", send=youtube({"id": "a", "title": "Jordan Sample Highlights"}), now=lambda: clock[0])
    f.find(PLAYER)
    path = config.CACHE / "search" / "123.json"
    assert path.exists()
    clock[0] += 31 * 86400
    finder.purge_cache(clock[0])
    assert not path.exists()


# --- talking to Gemini -------------------------------------------------------

CLIP = Clip("abcdefghijk", 10, 20, 5)


def test_request_uses_link_and_drops_audio():
    ai, send = gemini(reply({}))
    ai.ask("m", "hello", [CLIP], {})
    part = send.bodies[0]["contents"][0]["parts"][1]
    assert part["fileData"]["fileUri"].endswith("abcdefghijk")
    assert part["videoMetadata"] == {"startOffset": "10s", "endOffset": "20s", "fps": 5, "contentLayers": ["FRAMES"]}


def test_unsupported_field_is_dropped_once():
    ai, send = gemini(ApiError(400, "Unknown name \"contentLayers\""), reply({}), reply({}))
    ai.ask("m", "x", [CLIP], {})
    ai.ask("m", "x", [CLIP], {})
    assert len(send.bodies) == 3
    assert "contentLayers" not in send.bodies[2]["contents"][0]["parts"][1]["videoMetadata"]


def test_minute_limit_waits_but_daily_limit_stops():
    busy = ApiError(429, "slow", [{"retryDelay": "12s"}])
    ai, send = gemini(busy, reply({"ok": 1}))
    assert ai.ask("m", "x", [CLIP], {}) == {"ok": 1}
    daily = ApiError(429, "done", [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProject"}]}])
    ai, send = gemini(daily)
    with pytest.raises(DailyQuota):
        ai.ask("m", "x", [CLIP], {})


@pytest.mark.parametrize("answer", [{}, reply({}, "SAFETY"), reply([1])])
def test_unusable_answers_raise(answer):
    ai, _ = gemini(answer)
    with pytest.raises(BadAnswer):
        ai.ask("m", "x", [CLIP], {})


def test_run_stops_before_free_video_time_ends(monkeypatch):
    monkeypatch.setattr(config, "MAX_VIDEO_SECONDS_PER_RUN", 5)
    ai, send = gemini()
    with pytest.raises(DailyQuota):
        ai.ask("m", "x", [CLIP], {})
    assert not send.bodies


# --- picking out the player --------------------------------------------------

def row(start, end, read="7", sure=True):
    return {"start": start, "end": end, "number_read": read, "sure": sure}


def do_scan(rows, start=0, end=600, footage="real_game"):
    ai, send = gemini(reply({"footage": footage, "plays": rows}))
    return *scan(ai, "v", WHO, start, end), send


def test_scan_keeps_only_plays_where_the_number_was_read():
    _, plays, _ = do_scan([
        row("00:10", "00:18"), row("00:30", "00:38", read="1"), row("00:50", "00:58", read=""),
        row("01:10", "01:18", sure=False), row("00:12", "00:17"), row("99:00", "99:05"),
    ])
    assert plays == [Play(10, 18)]


def test_scan_rejects_video_games():
    footage, plays, _ = do_scan([row("00:10", "00:18")], footage="video_game")
    assert (footage, plays) == ("video_game", [])


def test_scan_accepts_times_from_clip_or_video():
    start, end = scan_window(3600, 300)
    assert (start, end) == (300, 600)
    assert do_scan([row("05:10", "05:18")], start, end)[1] == [Play(310, 318)]
    assert do_scan([row("00:10", "00:18")], start, end)[1] == [Play(310, 318)]


def test_long_video_is_sampled_across_its_length():
    rows = [row(f"{m:02d}:{s:02d}", f"{m:02d}:{s + 6:02d}") for m in range(10) for s in (0, 10, 20, 30)]
    plays = do_scan(rows)[1]
    assert len(plays) == config.MAX_PLAYS and plays[-1].start > 500


def test_batches_respect_limits():
    plays = [Play(i * 20, i * 20 + 15) for i in range(16)]
    groups = batches(plays, "v")
    assert sum(groups, []) == plays
    assert all(len(g) <= config.MAX_CLIPS_PER_REQUEST for g in groups)
    assert all(sum(Clip("v", p.start, p.end, config.CLIP_FPS).tokens for p in g) <= config.MAX_REQUEST_TOKENS for g in groups)


@pytest.mark.parametrize("raw,want", [("1:02", 62), ("01:00:05", 3605), ("00:07.5", 7), ("7", None), ("x", None)])
def test_parse_clock(raw, want):
    assert parse_clock(raw) == want


# --- analysis ----------------------------------------------------------------

def test_agents_never_send_the_name():
    ai, send = gemini(
        reply({"footage": "real_game", "plays": [row("00:10", "00:18")]}),
        reply({"notes": [note_row()]}),
        reply({"answers": []}),
    )
    pipeline.study(ai, Video("v", "Jordan Sample Every Snap", "c", 600, "", "every_snap", 2026), WHO)
    assert len(send.bodies) == 3
    assert "Sample" not in json.dumps(send.bodies) and "Jordan" not in json.dumps(send.bodies)


def note_row(clip=1, trait="route_running", rating="strength", where="outside receiver, top", text="Sinks his hips and separates."):
    return {"clip": clip, "trait": trait, "rating": rating, "where": where, "text": text}


def test_analyst_output_is_filtered():
    ai, _ = gemini(reply({"notes": [
        note_row(), note_row(clip=9), note_row(trait="kicking"), note_row(text="Looks injured after the play."),
        note_row(rating="elite"), note_row(clip=2, text="#7 wins inside."), note_row(clip=2), note_row(clip=2),
    ]}))
    notes, _ = analyse(ai, "v", WHO, [Play(0, 8), Play(20, 28)])
    assert [n.play.start for n in notes] == [0, 20, 20]
    assert notes[1].text == "the player wins inside."


@pytest.mark.parametrize("text,want", [
    ("Number 7 cuts", "the player cuts"), ("7 cuts inside", "the player cuts inside"),
    ("Beats 77 inside", "Beats 77 inside"), ("Gains 7 yards", "Gains 7 yards"), ("a 7-step drop", "a 7-step drop"),
])
def test_hide_number(text, want):
    assert hide_number(text, "7") == want


def test_every_position_has_an_analyst():
    assert set(POSITIONS) == {"QB", "RB", "WR", "TE", "OT", "IOL", "EDGE", "IDL", "LB", "CB", "S"}
    for position in POSITIONS.values():
        ids = [t.id for t in position.traits]
        assert len(ids) == len(set(ids)) >= 5


# --- cornerback or safety ----------------------------------------------------

BACK = Identity("Texas A&M", "7", "CB")
OUT = ("outside_corner", "wide_receiver")
DEEP = ("deep_safety", "nobody")
NICKEL = ("slot", "wide_receiver")
OVER_TE = ("slot", "tight_end_or_back")


@pytest.mark.parametrize("plays,seen", [
    ([OUT] * 7, None),
    ([OUT] * 8, "CB"),
    ([DEEP] * 5 + [OVER_TE] * 5, "S"),
    ([NICKEL] * 9 + [OUT] * 2, "SLOT"),
    ([OUT] * 5 + [DEEP] * 5, "HYBRID"),
    ([("slot", "unclear")] * 20, None),
    ([("outside_corner", "tight_end_or_back")] * 20, None),
])
def test_position_seen_on_film(plays, seen):
    assert secondary.judge(plays) == seen


@pytest.mark.parametrize("plays,listed,other,agrees", [
    ([OUT] * 8, "CB", None, True),
    ([OUT] * 8, "S", None, False),
    ([OUT] * 8, "S", "CB", True),
    ([NICKEL] * 8, "CB", None, True),
    ([OUT, DEEP] * 4, "CB", None, None),
    ([OUT, DEEP] * 4, "CB", "S", True),
    ([OUT] * 2, "S", None, None),
])
def test_position_check_flags_only_clear_mismatches(plays, listed, other, agrees):
    assert secondary.check(plays, listed, other)["agrees"] is agrees


def test_models_must_agree_on_the_job():
    assert secondary.agreed(OUT, OUT) == OUT
    assert secondary.agreed(OUT, DEEP) == ("unclear", "unclear")
    assert secondary.agreed(NICKEL, OVER_TE) == ("slot", "unclear")
    assert secondary.agreed(("wat", "x"), ("wat", "x")) == ("unclear", "unclear")


def aligned(clip, pair):
    return {"clip": clip, "spot": pair[0], "across": pair[1]}


def test_back_is_judged_by_his_job_on_each_play():
    plays = [Play(0, 8, *OUT), Play(20, 28, *DEEP), Play(40, 48, *OUT)]
    ai, send = gemini(reply({
        "alignments": [aligned(1, OUT), aligned(2, DEEP), aligned(3, DEEP)],
        "notes": [
            note_row(clip=1, trait="press"), note_row(clip=1, trait="range"),
            note_row(clip=2, trait="range"), note_row(clip=2, trait="press"),
            note_row(clip=3, trait="press"), note_row(clip=3, trait="missed_tackle"),
        ],
    }))
    notes, studied = analyse(ai, "v", BACK, plays)
    assert [(n.play.start, n.trait) for n in notes] == [(0, "press"), (20, "range"), (40, "missed_tackle")]
    assert [p.spot for p in studied] == ["outside_corner", "deep_safety", "unclear"]


def test_listed_position_is_not_revealed_and_does_not_change_the_question():
    prompts = []
    for pos in ("CB", "S"):
        ai, send = gemini(
            reply({"footage": "real_game", "plays": []}), reply({"alignments": [], "notes": []})
        )
        who = Identity("Texas A&M", "7", pos)
        scan(ai, "v", who, 0, 600)
        analyse(ai, "v", who, [Play(0, 8)])
        prompts.append([prompt_of(b) for b in send.bodies])
    assert prompts[0] == prompts[1]
    assert "The defensive back wearing" in prompts[0][0].replace("the defensive", "The defensive")


def test_position_check_is_saved_for_backs_only():
    data = report.load("9")
    plays = [list(DEEP)] * 9
    note = {"video": "v", "start": 1, "trait": "range", "rating": "strength"}
    report.add_video(data, {"id": "v", "kind": "game", "alignments": plays}, [note])
    report.finish(data, "CB")
    assert (data["position_check"]["seen"], data["position_check"]["agrees"]) == ("S", False)
    assert data["pos"] == "CB"  # the film never changes the listed position
    assert "range" in [t["id"] for t in data["traits"]]
    assert "position_check" not in report.finish(report.load("8"), "WR")


def test_every_trait_can_be_judged_somewhere():
    for pos in ("CB", "S"):
        assert all(t.spots for t in POSITIONS[pos].traits)
        assert any(t.spots == secondary.SPOTS for t in POSITIONS[pos].traits)


# --- checking ----------------------------------------------------------------

NOTES = [Note(Play(i * 20, i * 20 + 8), "route_running", "strength", f"spot {i}", f"claim {i}") for i in range(4)]


def checker(answers, control="not_seen"):
    """Answers keyed by note index; works out claim numbers from the prompt like a model would."""
    def step(body):
        lines = [l for l in prompt_of(body).splitlines() if ". Clip " in l]
        rows = []
        for line in lines:
            claim = int(line.split(".")[0])
            if "claim " in line:
                read, verdict = answers[int(line.rsplit("claim ", 1)[1])]
            else:
                read, verdict = "7", control
            rows.append({"claim": claim, "number_read": read, "verdict": verdict})
        return reply({"answers": rows})
    return step


def test_verdicts():
    ai, send = gemini(checker([("7", "seen"), ("17", "seen"), ("", "seen"), ("7", "not_seen")]))
    assert verify.verify(ai, "v", WHO, NOTES) == ["confirmed", "rejected", "unconfirmed", "rejected"]


def test_checker_is_not_told_the_number():
    ai, send = gemini(checker([("7", "seen")] * 4))
    verify.verify(ai, "v", WHO, NOTES)
    assert "7" not in prompt_of(send.bodies[0])


def test_checker_that_agrees_with_everything_is_ignored():
    ai, _ = gemini(checker([("7", "seen")] * 4, control="seen"))
    assert verify.verify(ai, "v", WHO, NOTES) == ["unconfirmed"] * 4


# --- report ------------------------------------------------------------------

def built(kind, ratings, videos=1):
    data = report.load("123")
    for v in range(videos):
        notes = [{"video": f"v{v}", "start": i, "trait": "route_running", "rating": r} for i, r in enumerate(ratings)]
        report.add_video(data, {"id": f"v{v}", "kind": kind}, notes)
    report.finish(data, "WR")
    return next(t for t in data["traits"] if t["id"] == "route_running")


def test_highlights_never_prove_a_rating():
    trait = built("highlights", ["strength"] * 10)
    assert (trait["reading"], trait["evidence"]) == ("flashes", "highlights")


def test_readings():
    assert built("every_snap", ["strength"] * 2)["reading"] == "too_little_film"
    assert built("every_snap", ["strength"] * 3)["reading"] == "strength"
    assert built("every_snap", ["weakness"] * 3)["reading"] == "weakness"
    assert built("every_snap", ["weakness", "strength"] * 2)["reading"] == "mixed"
    assert built("every_snap", ["strength"] * 3, videos=2)["evidence"] == "moderate"


def test_rerun_replaces_and_failure_is_not_no_film():
    video = Video("v", "t", "c", 600, "", "every_snap", 2026)
    ai, _ = gemini(reply({}, "SAFETY"))
    pipeline.run_player(ai, PLAYER, [video], log=lambda s: None)
    assert not report.path("123").exists()
    pipeline.run_player(ai, PLAYER, [], log=lambda s: None)
    assert report.load("123")["status"] == "no_film"


def test_full_run_saves_only_confirmed_notes_without_titles():
    ai, _ = gemini(
        reply({"footage": "real_game", "plays": [row("00:10", "00:18"), row("00:30", "00:38")]}),
        reply({"notes": [note_row(text="claim 0"), note_row(clip=2, text="claim 1")]}),
        checker([("7", "seen"), ("9", "seen")]),
    )
    video = Video("v", "Secret Title", "Secret Channel", 600, "", "every_snap", 2026)
    pipeline.run_player(ai, PLAYER, [video], log=lambda s: None)
    saved = report.path("123").read_text()
    assert "Secret" not in saved
    data = json.loads(saved)
    assert [n["text"] for n in data["notes"]] == ["claim 0"]
    assert data["videos"][0]["rejected"] == 1
