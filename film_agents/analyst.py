"""Agents 2 and 3: find the player's plays in a video, then analyse them by position."""

import re
from dataclasses import dataclass, replace

from . import config, secondary
from .gemini import Clip, Gemini
from .players import Identity, number
from .traits import POSITIONS, analyst_traits, fits, is_back

# Notes stay about football. Health and character are out of scope for the app.
_OFF_LIMITS = re.compile(
    r"\b(injur\w*|concussion|limp\w*|hurt|character|attitude|lazy|selfish|arrest\w*|race|"
    r"ethnic\w*|overweight|fat)\b",
    re.I,
)


@dataclass(frozen=True)
class Play:
    start: float
    end: float
    # Defensive backs only: where he lined up and who was across from him.
    spot: str = secondary.UNCLEAR
    across: str = secondary.UNCLEAR


@dataclass
class Note:
    play: Play
    trait: str
    rating: str  # strength, weakness or neutral
    where: str
    text: str


def _object(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties)}


def _list(item: dict) -> dict:
    return {"type": "array", "items": item}


TEXT = {"type": "string"}
FOOTAGE = ["real_game", "video_game", "talking_or_graphics"]

ALIGNMENT = {
    "spot": {"type": "string", "enum": [*secondary.SPOTS, secondary.UNCLEAR]},
    "across": {"type": "string", "enum": list(secondary.ACROSS)},
}


def scan_schema(pos: str) -> dict:
    return _object({
        "footage": {"type": "string", "enum": FOOTAGE},
        "plays": _list(_object({
            "start": {**TEXT, "description": "MM:SS, two seconds before the snap"},
            "end": {**TEXT, "description": "MM:SS, when the play is over"},
            "number_read": {**TEXT, "description": "digits you can read on his jersey, or empty"},
            "sure": {"type": "boolean"},
            **(ALIGNMENT if is_back(pos) else {}),
        })),
    })


SCAN_PROMPT = """You are logging American football film.

Find every play where the {role} wearing number {jersey} for {school} is on the field and can be \
followed. This player may not appear at all. An empty list is a good answer, and a wrong play is \
much worse than a missed one.

Where he usually lines up: {lines_up}

- List a play only if you can read his number on the jersey during that play. In number_read, write \
the digits you actually read, even if they differ from {jersey}. Leave it empty if unreadable.
- Both teams can have a number {jersey}. Use the uniform and his position to pick the {school} player.
- Set sure to false if you had to guess.
- List a replay of the same play only once.
- Start each play two seconds before the snap, so the way both teams line up is visible.
- Give times as MM:SS measured from the start of the full video. This clip runs from {start} to {end}.
- Set footage to video_game for computer-generated games, and to talking_or_graphics if there is \
little real play."""


def clock(value: float) -> str:
    return f"{int(value) // 60:02d}:{int(value) % 60:02d}"


def parse_clock(value) -> float | None:
    match = re.fullmatch(r"(?:(\d+):)?(\d{1,3}):(\d{2})(?:\.\d+)?", str(value).strip())
    if not match:
        return None
    hours, minutes, secs = (int(x or 0) for x in match.groups())
    return hours * 3600 + minutes * 60 + secs


def scan(ai: Gemini, video_id: str, who: Identity, start: float, end: float) -> tuple[str, list[Play]]:
    """Return the kind of footage and the plays where his number was actually read."""
    prompt = SCAN_PROMPT.format(
        role=POSITIONS[who.pos].role, jersey=who.jersey, school=who.school,
        start=clock(start), end=clock(end), lines_up=POSITIONS[who.pos].lines_up,
    )
    if is_back(who.pos):
        prompt += f"\n\n{secondary.GUIDE}"
    window = Clip(video_id, start, end, config.SCAN_FPS)
    answer = ai.ask(config.SCAN_MODEL, prompt, [window], scan_schema(who.pos))
    footage = answer.get("footage", "")
    if footage != "real_game":
        return footage, []
    plays: list[Play] = []
    for row in answer.get("plays", []):
        if number(row.get("number_read")) != who.jersey or row.get("sure") is not True:
            continue
        play = _play(row, start, end)
        if play and all(play.start >= p.end or play.end <= p.start for p in plays):
            plays.append(play)
    return footage, _spread(sorted(plays, key=lambda p: p.start), config.MAX_PLAYS)


def _play(row: dict, start: float, end: float) -> Play | None:
    first, last = parse_clock(row.get("start")), parse_clock(row.get("end"))
    if first is None or last is None or last < first:
        return None
    if not start <= first < end:
        # Models sometimes count from the start of the clip instead of the video.
        # scan_window() keeps the two ranges apart, so this cannot be misread.
        if start == 0 or not 0 <= first < end - start:
            return None
        first, last = first + start, last + start
    last = min(max(last, first + config.MIN_CLIP_SECONDS), first + config.MAX_CLIP_SECONDS, end)
    if last - first < 1:
        return None
    return Play(first, last, *_alignment(row))


def _alignment(row: dict) -> tuple[str, str]:
    return row.get("spot", secondary.UNCLEAR), row.get("across", secondary.UNCLEAR)


def scan_window(duration: float, start: float = 0) -> tuple[float, float]:
    length = config.MAX_SCAN_SECONDS if start == 0 else min(config.MAX_SCAN_SECONDS, start)
    return start, min(duration, start + length)


def _spread(items: list, limit: int) -> list:
    """Sample evenly, so a long video is not judged on its opening minutes."""
    if len(items) <= limit:
        return items
    return [items[i * len(items) // limit] for i in range(limit)]


def batches(plays: list[Play], video_id: str) -> list[list[Play]]:
    groups: list[list[Play]] = []
    tokens = 0
    for play in plays:
        cost = clip(video_id, play).tokens
        if (
            not groups
            or len(groups[-1]) >= config.MAX_CLIPS_PER_REQUEST
            or tokens + cost > config.MAX_REQUEST_TOKENS
        ):
            groups.append([])
            tokens = 0
        groups[-1].append(play)
        tokens += cost
    return groups


def clip(video_id: str, play: Play) -> Clip:
    return Clip(video_id, play.start, play.end, config.CLIP_FPS)


ANALYST_PROMPT = """You are a football scout who studies the {role} position. Each clip shows one \
play. Study only number {jersey} for {school}. Where he usually lines up: {lines_up}

{focus}

Traits, with what counts for and against:
{traits}

Rules:
- Describe only what the frames show. Statistics already cover results, so explain how the play \
happened, not how many yards it gained.
- A clip with no notes is a good answer. Skip a clip if he is hidden, off screen or you lose track \
of him. Never fill a gap with what usually happens on such a play.
- At most two notes a clip, each about one trait.
- where: his spot at the snap, so another scout can find him, such as "outside receiver at the \
bottom of the screen". Do not mention his number here.
- text: one plain sentence on the visible action. Do not mention his number.
- Do not estimate speeds or distances in numbers. Do not mention injuries, character, looks, his \
name or his reputation.
- rating: strength when he did it well and weakness when he did it badly, whatever the trait is \
called. A sure tackle is a strength under missed_tackle.
- Judge weaknesses as readily as strengths."""


def analyse(ai: Gemini, video_id: str, who: Identity, plays: list[Play]) -> tuple[list[Note], list[Play]]:
    """Return the notes, and the plays with the alignment that both models agree on."""
    position, back = POSITIONS[who.pos], is_back(who.pos)
    traits = analyst_traits(who.pos)
    prompt = ANALYST_PROMPT.format(
        role=position.role, jersey=who.jersey, school=who.school, focus=position.focus,
        lines_up=position.lines_up, traits="\n".join(f"- {t.id}: {_look_for(t, back)}" for t in traits),
    )
    known = [t.id for t in traits]
    schema = {"notes": _list(_object({
        "clip": {"type": "integer"},
        "trait": {"type": "string", "enum": known},
        "rating": {"type": "string", "enum": ["strength", "weakness", "neutral"]},
        "where": TEXT,
        "text": TEXT,
    }))}
    if back:
        prompt += (
            f"\n\nBefore any notes, fill in alignments: one row for every clip.\n{secondary.GUIDE}"
        )
        # Listed first, so the job is settled before the notes are written.
        schema = {"alignments": _list(_object({"clip": {"type": "integer"}, **ALIGNMENT})), **schema}
    notes, studied = [], []
    for group in batches(plays, video_id):
        clips = [clip(video_id, p) for p in group]
        answer = ai.ask(config.ANALYST_MODEL, prompt, clips, _object(schema))
        if back:
            rows = {r.get("clip"): r for r in answer.get("alignments", [])}
            group = [_settle(play, rows.get(n, {})) for n, play in enumerate(group, 1)]
        studied += group
        per_clip: dict[int, int] = {}
        for row in answer.get("notes", []):
            index, text = row.get("clip"), hide_number(row.get("text", ""), who.jersey)
            where = hide_number(row.get("where", ""), who.jersey)
            if not isinstance(index, int) or not 1 <= index <= len(group):
                continue
            if row.get("trait") not in known or not text or not where or _OFF_LIMITS.search(text):
                continue
            if row.get("rating") not in ("strength", "weakness", "neutral"):
                continue
            if not fits(row["trait"], who.pos, group[index - 1].spot):
                continue
            per_clip[index] = per_clip.get(index, 0) + 1
            if per_clip[index] <= 2:
                notes.append(Note(group[index - 1], row["trait"], row["rating"], where, text))
    return notes, studied


def _look_for(trait, back: bool) -> str:
    if back and trait.spots != secondary.SPOTS:
        return f"(only as {' or '.join(trait.spots)}) {trait.look_for}"
    return trait.look_for


def _settle(play: Play, row: dict) -> Play:
    spot, across = secondary.agreed((play.spot, play.across), _alignment(row))
    return replace(play, spot=spot, across=across)


def hide_number(text: str, jersey: str) -> str:
    """Remove the jersey number, so the checker has to read it for itself."""
    counted = r"(?!-|\s*(?:yards?|steps?|defenders?|blockers?|rushers?|receivers?|men|players?)\b)"
    pattern = rf"(?:\b(?:number|no\.?|jersey)\s*|#\s*)0?{jersey}\b|\b{jersey}\b{counted}"
    return re.sub(r"\s+", " ", re.sub(pattern, "the player", str(text), flags=re.I)).strip()[:300]
