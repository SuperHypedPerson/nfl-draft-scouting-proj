"""Agent 4: re-watches each play and tries to reject the analyst's note.

It uses a different model and is not told the jersey number. A note survives only if
the checker sees the action and independently reads the right number on that player.
"""

from . import config
from .analyst import TEXT, Note, _list, _object, batches, clip
from .gemini import Gemini
from .players import Identity, number
from .traits import POSITIONS

SCHEMA = _object({"answers": _list(_object({
    "claim": {"type": "integer"},
    "number_read": {**TEXT, "description": "digits on that player's jersey, or empty"},
    "verdict": {"type": "string", "enum": ["seen", "not_seen", "cannot_tell"]},
}))})

PROMPT = """You are checking another scout's notes against American football film. Some notes are \
wrong on purpose. Your job is to catch them.

For each claim, watch the clip it names and find the {school} player at the described spot.
- number_read: the digits you can read on his jersey. Leave it empty if you cannot read them. Never \
guess.
- verdict: seen if the frames clearly show the claim, not_seen if they show something else, \
cannot_tell if the view does not settle it.

Claims:
{claims}"""

CONFIRMED, UNCONFIRMED, REJECTED = "confirmed", "unconfirmed", "rejected"


def verify(ai: Gemini, video_id: str, who: Identity, notes: list[Note]) -> list[str]:
    """One status for each note, in order."""
    statuses = [UNCONFIRMED] * len(notes)
    plays = sorted({n.play for n in notes}, key=lambda p: p.start)
    for group in batches(plays, video_id):
        claims: list[tuple[int | None, int, str, str]] = []
        for index, note in enumerate(notes):
            if note.play in group:
                claims.append((index, group.index(note.play) + 1, note.where, note.text))
        # A claim that cannot be true, placed mid-list, tests whether the checker is paying attention.
        middle = len(claims) // 2
        control = (None, claims[middle][1], claims[middle][2], f"He {POSITIONS[who.pos].control}.")
        claims.insert(middle, control)

        listing = "\n".join(
            f"{n}. Clip {c}. Player: {where}. Claim: {text}"
            for n, (_, c, where, text) in enumerate(claims, 1)
        )
        answer = ai.ask(
            config.VERIFY_MODEL, PROMPT.format(school=who.school, claims=listing),
            [clip(video_id, p) for p in group], SCHEMA,
        )
        rows = {r.get("claim"): r for r in answer.get("answers", [])}
        if rows.get(middle + 1, {}).get("verdict", "seen") == "seen":
            continue  # The checker accepted (or skipped) the impossible claim: trust none of this.
        for n, (index, *_rest) in enumerate(claims, 1):
            if index is not None and n in rows:
                statuses[index] = _judge(rows[n], who.jersey)
    return statuses


def _judge(row: dict, jersey: str) -> str:
    read = number(row.get("number_read"))
    if row.get("verdict") == "not_seen" or (read is not None and read != jersey):
        return REJECTED
    if row.get("verdict") == "seen" and read == jersey:
        return CONFIRMED
    return UNCONFIRMED
