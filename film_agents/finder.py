"""Agent 1: finds free film of a player on YouTube through its official search API."""

import html
import json
import re
import time
import unicodedata
from dataclasses import asdict, dataclass
from urllib.parse import urlencode

from . import config
from .http import request_json
from .players import Player, identity

BASE = "https://www.googleapis.com/youtube/v3"

# Best evidence first. Highlights hide bad plays, so they come last.
KINDS = ("every_snap", "game", "highlights")

_EVERY = re.compile(
    r"\b(every|all)\s+(\w+\s+)?(snaps?|throws?|targets?|catch(es)?|carr(y|ies)|touch(es)?|"
    r"rush(es)?|pass(es)?|dropbacks?|reps?)\b|\ball[- ]?22\b|\bcut[- ]?ups?\b"
)
_HIGHLIGHTS = re.compile(r"\b(highlights?|hype|mixtape|best (plays|of)|top plays)\b")
_GAME = re.compile(r"\b(full game|condensed|game film|vs|versus)\b")
_TALK = re.compile(
    r"\b(podcast|mock draft|reacts?|reaction|interview|press conference|presser|rankings?|"
    r"big board|rumou?rs?|trade|news|explained|live ?stream|madden|cfb ?2\d|ncaa ?2\d|gameplay|"
    r"simulation|dynasty|high school|hs highlights|recruit(ing)?|commits?|spring game|fantasy)\b"
)


@dataclass
class Video:
    id: str
    title: str
    channel: str
    seconds: int
    published: str
    kind: str = ""
    season: int | None = None


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", html.unescape(text)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 -]", "", text.lower().replace("&", " "))).strip()


def _has(text: str, phrase: str) -> bool:
    return re.search(rf"\b{re.escape(phrase)}\b", text) is not None


def _surname(name: str) -> str:
    words = [w for w in plain(name).split() if w not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return words[-1]


def classify(title: str) -> str | None:
    text = plain(title)
    if _TALK.search(text):
        return None
    if _EVERY.search(text):
        return "every_snap"
    if _HIGHLIGHTS.search(text):
        return "highlights"
    if _GAME.search(text):
        return "game"
    return None


def film_season(title: str, published: str) -> int | None:
    """The college season shown. None means several seasons."""
    text = re.sub(r"\b20\d\d (nfl )?draft( class)?\b|\bdraft 20\d\d\b", "", plain(title))
    if "career" in text:
        return None
    # "2025-26" and "2025-2026" are one season.
    text = re.sub(r"\b(20\d\d)-(20)?\d\d\b", r"\1", text)
    years = {int(y) for y in re.findall(r"\b20[12]\d\b", text)}
    if len(years) == 1:
        return years.pop()
    if years:
        return None
    year, month = int(published[:4]), int(published[5:7])
    return year if month >= 8 else year - 1


def is_about(player: Player, title: str) -> bool:
    text = plain(title)
    if not _has(text, _surname(player.name)):
        return False
    schools = {player.school} | {i.school for i in player.seasons.values()}
    return _has(text, plain(player.name).split()[0]) or any(_has(text, plain(s)) for s in schools)


def is_team_game(player: Player, video_title: str, season: int) -> bool:
    who = player.seasons.get(season)
    return who is not None and _has(plain(video_title), plain(who.school))


def seconds(duration: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration)
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


class Finder:
    def __init__(self, key: str, send=request_json, now=time.time):
        self._key, self._send, self._now = key, send, now

    def _get(self, path: str, **params) -> dict:
        return self._send(f"{BASE}/{path}?{urlencode(params)}", self._key)

    def _search(self, query: str) -> list[Video]:
        found = self._get(
            "search", part="snippet", type="video", q=query, maxResults=25,
            videoEmbeddable="true", relevanceLanguage="en",
        )
        ids = [i["id"]["videoId"] for i in found.get("items", []) if "videoId" in i.get("id", {})]
        return self._details(ids)

    def _details(self, ids: list[str]) -> list[Video]:
        if not ids:
            return []
        rows = self._get("videos", part="snippet,contentDetails,status", id=",".join(ids))
        videos = []
        for row in rows.get("items", []):
            status, snippet = row.get("status", {}), row["snippet"]
            if status.get("privacyStatus") != "public" or not status.get("embeddable"):
                continue
            videos.append(Video(
                row["id"], html.unescape(snippet["title"]), snippet["channelTitle"],
                seconds(row["contentDetails"].get("duration", "")), snippet["publishedAt"],
            ))
        return videos

    def lookup(self, video_id: str) -> Video | None:
        """Details of one video, for links chosen by hand."""
        videos = self._details([video_id])
        if not videos:
            return None
        video = videos[0]
        # An unrecognised title is treated as the least reliable kind.
        video.kind = classify(video.title) or "highlights"
        video.season = film_season(video.title, video.published)
        return video

    def find(self, player: Player, want: int = 3) -> list[Video]:
        """Up to `want` videos, best evidence first."""
        cached = self._cached(player.id)
        if cached is None:
            cached = self._find(player, want)
            self._store(player.id, cached)
        return cached[:want]

    def _find(self, player: Player, want: int) -> list[Video]:
        season = max(player.seasons, default=None)
        if season is None:
            return []
        school = player.seasons[season].school
        found: dict[str, Video] = {}

        def add(query, relevant):
            for video in self._search(query):
                video.kind = classify(video.title) or ""
                video.season = film_season(video.title, video.published)
                if (
                    video.kind
                    and video.seconds >= 60
                    and identity(player, video.season)
                    and relevant(video)
                ):
                    found.setdefault(video.id, video)

        def about(video):
            return is_about(player, video.title)

        add(f"{player.name} {school} every snap film", about)
        add(f"{player.name} {school} highlights {season}", about)
        if len(found) < want:
            # Nothing specific enough: fall back to his team's games.
            add(
                f"{school} football vs full game {season}",
                lambda v: v.season is not None and is_team_game(player, v.title, v.season),
            )
        # Stable sort: YouTube's own order decides between videos of the same kind and season.
        return sorted(found.values(), key=lambda v: (KINDS.index(v.kind), -(v.season or 0)))

    def _path(self, player_id: str):
        return config.CACHE / "search" / f"{player_id}.json"

    def _cached(self, player_id: str) -> list[Video] | None:
        purge_cache(self._now())
        path = self._path(player_id)
        if not path.exists():
            return None
        return [Video(**v) for v in json.loads(path.read_text())["videos"]]

    def _store(self, player_id: str, videos: list[Video]) -> None:
        path = self._path(player_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"at": self._now(), "videos": [asdict(v) for v in videos]}))


def purge_cache(now: float) -> None:
    """Delete search results once YouTube's storage limit is reached."""
    for path in (config.CACHE / "search").glob("*.json"):
        if now - json.loads(path.read_text())["at"] > config.CACHE_DAYS * 86400:
            path.unlink()
