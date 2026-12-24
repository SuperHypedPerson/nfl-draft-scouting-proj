"""Turns confirmed notes into the film file the app reads. Counting only: no model writes this."""

import json
import re
from datetime import datetime, timezone

from . import config, secondary
from .traits import POSITIONS, analyst_traits, is_back

VERSION = 1
MIN_PLAYS = 3
SOLID_PLAYS = 6


def path(player_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", player_id):
        raise ValueError(f"bad player id: {player_id!r}")
    return config.DATA / "film" / f"{player_id}.json"


def load(player_id: str) -> dict:
    file = path(player_id)
    if file.exists():
        return json.loads(file.read_text())
    return {"version": VERSION, "player_id": player_id, "videos": [], "notes": []}


def add_video(report: dict, video: dict, notes: list[dict]) -> None:
    """Add one video's results, replacing any earlier run on the same video."""
    report["videos"] = [v for v in report["videos"] if v["id"] != video["id"]] + [video]
    report["notes"] = [n for n in report["notes"] if n["video"] != video["id"]] + notes


def finish(report: dict, pos: str, pos_alt: str | None = None) -> dict:
    # A back who played another job on film also shows the traits noted there.
    noted = {n["trait"] for n in report["notes"]}
    main = POSITIONS[pos].traits
    extra = [t for t in analyst_traits(pos) if t not in main and t.id in noted]
    report["traits"] = [_trait(t, report) for t in (*main, *extra)]
    if is_back(pos):
        plays = [tuple(p) for v in report["videos"] for p in v.get("alignments", [])]
        report["position_check"] = secondary.check(plays, pos, pos_alt)
    report["pos"] = pos
    report["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["models"] = {
        "scan": config.SCAN_MODEL, "analyst": config.ANALYST_MODEL, "checker": config.VERIFY_MODEL,
    }
    if report["notes"]:
        report["status"] = "ok"
    elif report["videos"]:
        report["status"] = "nothing_confirmed"
    else:
        report["status"] = "no_film"
    return report


def _trait(trait, report: dict) -> dict:
    kinds = {v["id"]: v["kind"] for v in report["videos"]}
    notes = [n for n in report["notes"] if n["trait"] == trait.id]
    good = sum(n["rating"] == "strength" for n in notes)
    bad = sum(n["rating"] == "weakness" for n in notes)
    # Rates only mean something on film that was not picked to flatter him.
    fair = [n for n in notes if kinds.get(n["video"]) != "highlights" and n["rating"] != "neutral"]
    fair_good = sum(n["rating"] == "strength" for n in fair)

    if len(fair) >= MIN_PLAYS:
        share = fair_good / len(fair)
        reading = "strength" if share >= 0.7 else "weakness" if share <= 0.3 else "mixed"
        videos = {n["video"] for n in fair}
        evidence = "moderate" if len(fair) >= SOLID_PLAYS and len(videos) >= 2 else "limited"
    elif good >= MIN_PLAYS:
        reading, evidence = "flashes", "highlights"
    else:
        reading, evidence = "too_little_film", "none" if not notes else "limited"
    return {
        "id": trait.id, "label": trait.label, "reading": reading, "evidence": evidence,
        "strengths": good, "weaknesses": bad, "plays": len({(n["video"], n["start"]) for n in notes}),
    }


def save(report: dict) -> None:
    file = path(report["player_id"])
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
