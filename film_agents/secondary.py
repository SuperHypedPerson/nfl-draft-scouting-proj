"""Telling cornerbacks from safeties, one play at a time.

A defensive back's listed position does not say what he did on a given play, so two
models each record where he lined up and who he lined up across from, without being told
the listed position. Plays they disagree on are not counted.

Why these cues: in the one game of tracking data the NFL publishes (Chiefs at Patriots,
2017, 751 snaps by defensive backs), depth alone matched the listed position on about 62% of
snaps, because corners often start deep and safeties often come down. Spot plus the man across
matched on 89%. The slot alone says nothing: safeties took 144 slot snaps and corners 120. What
separates them there is the man across: corners took 77% of slot snaps over a wide receiver,
safeties 89% of slot snaps over a tight end or back.
"""

from collections import Counter

OUTSIDE, SLOT, DEEP, BOX = "outside_corner", "slot", "deep_safety", "box_safety"
UNCLEAR = "unclear"
SPOTS = (OUTSIDE, SLOT, DEEP, BOX)
RECEIVER, TIGHT_END = "wide_receiver", "tight_end_or_back"
ACROSS = (RECEIVER, TIGHT_END, "nobody", UNCLEAR)

MIN_PLAYS = 8

GUIDE = f"""Cornerbacks and safeties are easy to mix up, so work out his job on each play from what \
you see. Do not assume it from his number, his build or other plays.

Look at the moment of the snap, not before: safeties often creep up or drop back to disguise the \
coverage, and defenders follow receivers in motion.
- {OUTSIDE}: the widest defender on his side, across from the widest receiver. He may stand right \
at the line or seven to eight yards off, so depth does not decide it.
- {SLOT}: outside the offensive tackle but with a teammate wider than him on that side.
- {DEEP}: about eight yards or more behind the line and not the widest defender on his side. One \
deep safety stands near the middle; two split the field.
- {BOX}: within about eight yards of the line and between the offensive tackles or just outside \
them, among the linebackers.
- {UNCLEAR}: he is out of the picture at the snap, the clip starts too late, or it is a goal-line \
play where everyone is close.

Also record who he is across from at the snap: {RECEIVER}, {TIGHT_END} (a tight end or running \
back, even one split out wide), nobody, or {UNCLEAR}. This matters most in the slot, where both \
cornerbacks and safeties play.

After the snap, an outside corner usually turns and runs with one receiver, or guards the short \
outside area. A deep safety usually reads the quarterback first and moves toward the throw. Use \
this to check your answer, not to replace what you saw at the snap."""

FOCUS = """Judge him by the job he had on that play, because a deep safety and an outside corner \
are doing different things when they give up space.
- Outside corner: feet and hands at the line, staying close through the break, finding the ball.
- Slot: a receiver there can break either way, so watch how he handles both, and how he plays runs.
- Deep safety: how early he moves toward the throw, how much ground he covers, whether plays get \
behind him.
- Box safety: how fast he reads run or pass, how he handles blocks, tackling and covering tight ends.
Coverage counts even when the ball goes elsewhere. Do not blame him for a catch unless you can see \
that it was his receiver or his area: a receiver passed on to a teammate is not a mistake. Skip \
coverage notes when the camera cuts him off."""


def lean(spot: str, across: str) -> str | None:
    """Which position a play looks like, or None when it does not say."""
    if spot in (DEEP, BOX):
        return "S"
    if spot == OUTSIDE and across == RECEIVER:
        return "CB"
    if spot == SLOT:
        return {RECEIVER: "CB", TIGHT_END: "S"}.get(across)
    return None


def agreed(first: tuple[str, str], second: tuple[str, str]) -> tuple[str, str]:
    """Keep only what both models saw."""
    spot = first[0] if first[0] == second[0] and first[0] in SPOTS else UNCLEAR
    across = first[1] if first[1] == second[1] and first[1] in ACROSS else UNCLEAR
    return spot, across


def judge(plays: list[tuple[str, str]]) -> str | None:
    """CB, S, SLOT or HYBRID over many plays, or None when there is too little to go on."""
    leans = Counter(x for x in (lean(*p) for p in plays) if x)
    total = sum(leans.values())
    if total < MIN_PLAYS:
        return None
    corner = leans["CB"] / total
    if corner >= 0.75:
        slot = sum(p == (SLOT, RECEIVER) for p in plays)
        return "SLOT" if slot >= 0.6 * leans["CB"] else "CB"
    return "S" if corner <= 0.25 else "HYBRID"


def check(plays: list[tuple[str, str]], listed: str, other: str | None = None) -> dict:
    """Compare film with the listed position. This only raises a flag; it never changes it."""
    seen = judge(plays)
    if seen is None:
        agrees = None
    elif seen == "HYBRID":
        # Not proof of a wrong listing: 3 of 14 correctly listed backs in the NFL game came out
        # as HYBRID, and none came out as the opposite position.
        agrees = True if other else None
    else:
        agrees = ("CB" if seen == "SLOT" else seen) in (listed, other)
    known = Counter(spot for spot, _ in plays if spot in SPOTS)
    return {
        "listed": listed, "seen": seen, "agrees": agrees,
        "plays": sum(known.values()), "roles": {s: known[s] for s in SPOTS},
    }
