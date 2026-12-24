"""Runs the agents in order for one player."""

from . import report
from .analyst import analyse, scan, scan_window
from .finder import Video
from .gemini import BadAnswer, Gemini
from .http import ApiError
from .players import Identity, Player, identity
from .traits import is_back
from .verify import CONFIRMED, REJECTED, verify


def study(ai: Gemini, video: Video, who: Identity, start: float = 0) -> tuple[dict, list[dict]]:
    """Watch one video. Returns a summary of the run and the notes that survived checking."""
    first, last = scan_window(video.seconds, start)
    footage, plays = scan(ai, video.id, who, first, last)
    notes, plays = analyse(ai, video.id, who, plays) if plays else ([], [])
    statuses = verify(ai, video.id, who, notes) if notes else []
    # Titles and channel names are left out: YouTube limits how long they may be stored,
    # and this file goes into git. The embedded player shows them.
    summary = {
        "id": video.id, "kind": video.kind, "season": video.season,
        "footage": footage, "watched": [first, last], "plays": len(plays),
        "proposed": len(notes), "confirmed": statuses.count(CONFIRMED),
        "rejected": statuses.count(REJECTED),
    }
    if is_back(who.pos):
        summary["alignments"] = [[p.spot, p.across] for p in plays]
    kept = [
        {
            "video": video.id, "start": int(n.play.start), "end": int(n.play.end),
            "trait": n.trait, "rating": n.rating, "text": n.text,
        }
        for n, status in zip(notes, statuses) if status == CONFIRMED
    ]
    return summary, kept


def run_player(ai: Gemini, player: Player, videos: list[Video], start: float = 0, log=print) -> dict:
    """Study new videos and save after each, so a used-up allowance loses nothing.

    DailyQuota is passed on to the caller, who should stop for the day.
    """
    result = report.load(player.id)
    done = {v["id"] for v in result["videos"]}
    failed = 0
    for video in videos:
        if video.id in done and start == 0:
            continue
        who = identity(player, video.season)
        if who is None:
            log(f"  {video.id}: skipped, his number is not known for season {video.season}")
            continue
        try:
            summary, notes = study(ai, video, who, start)
        except (BadAnswer, ApiError) as err:
            failed += 1
            log(f"  {video.id}: failed, {err}")
            continue
        report.add_video(result, summary, notes)
        report.save(report.finish(result, player.pos, player.pos_alt))
        log(
            f"  {video.id}: {summary['plays']} plays, {summary['proposed']} notes proposed, "
            f"{summary['confirmed']} confirmed, {summary['rejected']} rejected"
        )
    # A failure is not the same as finding nothing, so it must not be saved as "no film".
    if not failed:
        report.save(report.finish(result, player.pos, player.pos_alt))
    return result
