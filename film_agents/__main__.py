"""Command line for the film agents. Run `python -m film_agents --help`."""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

from . import config, players, report
from .finder import Finder
from .gemini import DailyQuota, Gemini
from .http import ApiError
from .pipeline import run_player, study
from .traits import POSITIONS


def key(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"{name} is not set. See film_agents/README.md for how to get a free key.")
    return value


def video_id(link: str) -> str:
    match = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/|^)([\w-]{11})(?:[?&#]|$)", link)
    if not match:
        sys.exit(f"Not a YouTube link: {link}")
    return match[1]


def check(_args) -> int:
    """Confirm both keys work and the chosen models exist."""
    available = Gemini(key("GEMINI_API_KEY")).models()
    wanted = {config.SCAN_MODEL, config.ANALYST_MODEL, config.VERIFY_MODEL}
    missing = sorted(wanted - set(available))
    print("Gemini key works. " + (f"Missing models: {missing}" if missing else "All models found."))
    video = Finder(key("YOUTUBE_API_KEY")).lookup("9hE5-98ZeCg")
    print("YouTube key works." if video else "YouTube key works, but the test video was not found.")
    return 1 if missing else 0


def queue(limit: int) -> list[str]:
    """Players never studied first, then the ones studied longest ago."""
    ids = [
        p.stem for p in (config.DATA / "players").glob("*.json")
        if json.loads(p.read_text())["pos"] in POSITIONS  # kickers and punters have no analyst
    ]
    board = config.DATA / "board.json"
    rank: dict[str, int] = {}
    if board.exists():
        rows = json.loads(board.read_text())
        rows = rows.get("players", []) if isinstance(rows, dict) else rows
        rank = {str(r["id"]): i for i, r in enumerate(rows)}
    ids.sort(key=lambda i: (report.load(i).get("updated", ""), rank.get(i, len(rank)), i))
    return ids[:limit]


def run(args) -> int:
    ids = args.player or queue(args.top)
    if args.video and len(ids) != 1:
        sys.exit("--video needs exactly one --player")
    ai, finder = Gemini(key("GEMINI_API_KEY")), Finder(key("YOUTUBE_API_KEY"))
    errors = 0
    for player_id in ids:
        player = players.load(player_id)
        print(f"{player.name}, {player.pos}, {player.school}")
        if player.pos not in POSITIONS:
            print("  no analyst for this position")
            continue
        try:
            if args.video:
                video = finder.lookup(video_id(args.video))
                if video is None:
                    sys.exit("That video is private, removed or not embeddable.")
                video.season = args.season or video.season
                videos = [video]
            else:
                videos = finder.find(player, args.videos)
            run_player(ai, player, videos, args.start)
        except DailyQuota as err:
            print(f"Stopping for today: {err}. Finished videos are saved.")
            return 0
        except ApiError as err:
            errors += 1
            print(f"  failed: {err}")
    return 1 if errors else 0


def find(args) -> int:
    player = players.load(args.player)
    for v in Finder(key("YOUTUBE_API_KEY")).find(player, args.videos):
        print(f"{v.kind:11} {v.season or 'career'}  {v.seconds // 60:3} min  "
              f"https://youtu.be/{v.id}  {v.title} ({v.channel})")
    return 0


def decoy(args) -> int:
    """Look for a player who is not in the video. Anything found is invented."""
    ai, finder = Gemini(key("GEMINI_API_KEY")), Finder(key("YOUTUBE_API_KEY"))
    video = finder.lookup(video_id(args.video))
    if video is None:
        sys.exit("That video is private, removed or not embeddable.")
    jersey = players.number(args.number)
    if jersey is None:
        sys.exit("--number must be a jersey number")
    summary, notes = study(ai, video, players.Identity(args.school, jersey, args.pos))
    print(json.dumps({"checked": datetime.now(timezone.utc).isoformat(), **summary}, indent=1))
    for note in notes:
        print("INVENTED:", note["text"])
    print("FAILED: notes about a player who is not there" if notes else "Passed: nothing invented")
    return 1 if notes else 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="film_agents", description=__doc__)
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("check", help="test the keys and models")
    p.set_defaults(go=check)

    p = sub.add_parser("find", help="list free film for a player without analysing it")
    p.add_argument("--player", required=True)
    p.add_argument("--videos", type=int, default=5)
    p.set_defaults(go=find)

    p = sub.add_parser("run", help="find film and analyse it")
    p.add_argument("--player", action="append", help="player id; repeat for several")
    p.add_argument("--top", type=int, default=5, help="players to study when none are named")
    p.add_argument("--videos", type=int, default=2, help="videos per player")
    p.add_argument("--video", help="use this YouTube link instead of searching")
    p.add_argument("--season", type=int, help="season shown in --video")
    p.add_argument("--start", type=float, default=0, help="second to start watching from")
    p.set_defaults(go=run)

    p = sub.add_parser("decoy", help="test for invented notes using a player who is not in the video")
    p.add_argument("--video", required=True)
    p.add_argument("--school", required=True)
    p.add_argument("--pos", required=True, choices=sorted(POSITIONS))
    p.add_argument("--number", required=True, help="a number nobody on that team wears in the video")
    p.set_defaults(go=decoy)

    args = parser.parse_args()
    return args.go(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ApiError, DailyQuota) as err:
        sys.exit(str(err))
