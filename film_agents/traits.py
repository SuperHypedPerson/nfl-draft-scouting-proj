"""What each position's analyst looks for.

Each trait describes something visible on film that box scores miss. Ids match
config/positions.yaml where the scoring model has a film-only metric for it.
"""

from dataclasses import dataclass

from . import secondary
from .secondary import BOX, DEEP, OUTSIDE, SLOT, SPOTS


@dataclass(frozen=True)
class Trait:
    id: str
    label: str
    look_for: str
    # For defensive backs: the jobs in which this trait can be judged.
    spots: tuple[str, ...] = SPOTS


@dataclass(frozen=True)
class Position:
    role: str
    lines_up: str
    focus: str
    traits: tuple[Trait, ...]
    # A claim that cannot be true of this position. If the checker "sees" it,
    # the checker is agreeing blindly and none of its answers are trusted.
    control: str


T = Trait

# Cornerbacks and safeties share one list, because the job on each play decides what applies.
_BACKS = {
    t.id: t
    for t in (
        T("press", "Press technique", "disrupts the release with patient feet and hands, or lunges and is beaten off the line", (OUTSIDE, SLOT)),
        T("man_coverage", "Man coverage", "stays close to one receiver through the break, or trails with visible space"),
        T("transitions", "Hips and transitions", "turns and runs smoothly, or loses steps when he opens up", (OUTSIDE, SLOT)),
        T("zone_awareness", "Zone awareness", "reads the quarterback and closes on throws in front, or lets receivers settle behind him", (OUTSIDE, SLOT)),
        T("slot_coverage", "Covering the slot", "mirrors a receiver who can break inside or outside, or guesses and gives up one side", (SLOT,)),
        T("range", "Range", "covers ground from depth to reach the throw, or arrives late", (DEEP,)),
        T("last_line", "Last line of defense", "keeps the ball in front and takes an angle that meets the runner, or lets the play get behind him", (DEEP,)),
        T("diagnosis", "Reading the play", "first steps go toward where the ball ends up, or he bites on a fake or freezes", (SLOT, DEEP, BOX)),
        T("run_support", "Run support", "comes up under control to fill his lane or turn the run inside, or is late or stays blocked"),
        T("ball_skills", "Playing the ball", "finds the ball and contests at the catch point, or never turns his head or misplays it"),
        T("missed_tackle", "Tackling", "squares up and finishes, or misses a runner he reached"),
    )
}


def _backs(*ids: str) -> tuple[Trait, ...]:
    return tuple(_BACKS[i] for i in ids)


POSITIONS: dict[str, Position] = {
    "QB": Position(
        "quarterback",
        "directly behind the center or a few yards back.",
        "Watch his feet, eyes and the pocket before the ball. Judge the decision and the throw, "
        "not whether the receiver caught it."
        " Do not charge him with a dropped or tipped pass, or credit him for a receiver's run after a short throw.",
        (
            T("pocket_movement", "Pocket movement", "climbs, slides or resets to a throwing base when the pocket shrinks, or drifts into pressure"),
            T("under_pressure", "Under pressure", "eyes stay downfield and mechanics hold with a rusher closing, or he drops his eyes, bails early or rushes the throw"),
            T("progression", "Working through reads", "helmet moves from one receiver to another before the throw, or he stares at one target"),
            T("ball_placement", "Ball placement", "throw leads the receiver away from the defender and into his catching frame, or makes him reach, stop or turn"),
            T("release", "Release and platform", "compact, quick release and ability to throw with feet not set, or a long windup"),
            T("off_script", "Creating off script", "extends the play and still finds a throw or a safe exit, or holds the ball into a sack"),
        ),
        "lines up at cornerback and breaks up a pass",
    ),
    "RB": Position(
        "running back",
        "beside or behind the quarterback, and sometimes split out like a receiver.",
        "Separate what he created from what the blocking gave him. Note where first contact happens."
        " A long run through an untouched lane says little about him.",
        (
            T("vision", "Vision and patience", "presses the hole, waits for blocks and finds the cutback, or runs into bodies with a lane open"),
            T("contact_balance", "Contact balance", "stays up through arm tackles and off-angle hits, or goes down at first contact"),
            T("elusiveness", "Making tacklers miss", "forces a defender in position to miss with a cut, or is squared up easily"),
            T("burst", "Burst through the hole", "accelerates past second-level defenders, or is caught from behind while getting started"),
            T("pass_protection", "Pass protection", "finds the free rusher and squares him up, or misses or is run over"),
            T("receiving", "Receiving", "runs a real route and catches cleanly with his hands, or fights the ball"),
        ),
        "kicks a field goal through the uprights",
    ),
    "WR": Position(
        "wide receiver",
        "split away from the line, out wide or in the slot, on either side, and he may move before the snap.",
        "Watch the release and route even when the ball goes elsewhere. Note how close the defender "
        "is when the ball arrives."
        " A pass he could not reach is not a drop, and a receiver nobody covers has not won his route.",
        (
            T("release_vs_press", "Release against press", "beats a defender lined up on him with feet and hands, or is held up at the line"),
            T("route_running", "Route running", "sinks his hips and separates at the break, or rounds the cut and tips the route"),
            T("man_coverage", "Separation from man coverage", "creates visible space against a defender following him, or is covered throughout"),
            T("contested_catch", "Contested catches", "wins the ball with a defender in contact, or loses it"),
            T("drop_rate", "Hands", "catches away from his body, or drops a catchable ball"),
            T("yards_after_catch", "After the catch", "turns upfield and gains yards the play did not give him, or goes down at once"),
            T("blocking", "Blocking", "engages and holds a block, or misses or shows no attempt"),
        ),
        "sacks the opposing quarterback",
    ),
    "TE": Position(
        "tight end",
        "next to a tackle, just behind and outside him, or split out like a receiver.",
        "Note whether he starts next to the tackle or split out. Give blocking as much attention as receiving."
        " A pass he could not reach is not a drop.",
        (
            T("run_block", "Run blocking", "fits his hands, moves his feet and displaces the defender, or falls off the block"),
            T("pass_protection", "Pass protection", "stays square to an edge rusher, or is beaten around or through"),
            T("route_running", "Route running", "finds open space in zones and separates at the break, or drifts and rounds routes"),
            T("contested_catch", "Contested catches", "shields the defender and catches through contact, or loses the ball"),
            T("yards_after_catch", "After the catch", "breaks tackles or outruns linebackers, or goes down at once"),
        ),
        "kicks a field goal through the uprights",
    ),
    "OT": Position(
        "offensive tackle",
        "the last of the five linemen on either side. Count out from the center: guard, then tackle. A tight end may stand outside him.",
        "Ignore the ball. Watch him from the snap until the play ends, and only judge plays where "
        "his whole block is in the picture."
        " A sack is only his fault if his man, or one he should have picked up, got there. If he plays guard on a clip, skip it.",
        (
            T("pass_block_win", "Pass-block wins", "stays between rusher and quarterback until the throw, or is beaten"),
            T("pass_set", "Pass set and feet", "gets depth with balanced feet and his hips square, or opens early, lunges or crosses his feet"),
            T("hand_use", "Hand use", "lands inside hands first and resets them, or strikes wide or late"),
            T("anchor", "Anchor against power", "sinks and stops a bull rush, or is walked back"),
            T("recovery", "Recovery", "gets back in front after losing the first move, or stays beaten"),
            T("run_block", "Run blocking", "moves the defender off the spot and finishes, or slides off"),
        ),
        "catches a deep pass and runs into the end zone",
    ),
    "IOL": Position(
        "guard or center",
        "one of the middle three of the five linemen. The center snaps the ball and a guard is on each side of him.",
        "Ignore the ball. Watch him from the snap until the play ends, including double teams and "
        "rushers who switch gaps."
        " A sack is only his fault if his man, or one he should have picked up, got there. If he plays tackle on a clip, skip it.",
        (
            T("pass_block_win", "Pass-block wins", "stays between rusher and quarterback until the throw, or is beaten"),
            T("anchor", "Anchor against power", "sinks and stops a bull rush, or is walked back"),
            T("stunt_pickup", "Handling stunts and blitzes", "passes off a looping rusher and finds the next one, or lets one through"),
            T("run_block", "Run blocking", "moves the defender off the spot and finishes, or slides off"),
            T("second_level", "Reaching linebackers", "climbs under control and hits a moving linebacker, or arrives late or misses"),
            T("pulling", "Pulling in space", "gets around cleanly and hits his target, or is slow or misses"),
        ),
        "catches a deep pass and runs into the end zone",
    ),
    "EDGE": Position(
        "edge rusher",
        "at the end of the defensive line, over or outside the offensive tackle, standing or with a hand down.",
        "Watch his get-off against the ball's movement, his plan as a rusher and how he plays the "
        "run. A pressure can be excellent without a sack."
        " Reaching the quarterback unblocked is not a pass-rush win. Dropping into coverage on purpose is not a failed rush.",
        (
            T("get_off", "Get-off", "is among the first moving at the snap, or is late off the ball"),
            T("pass_rush_win", "Pass-rush wins", "beats his blocker or forces the quarterback to move, or is stopped"),
            T("rush_plan", "Rush moves and counters", "uses his hands and has a second move, or stops when the first one fails"),
            T("bend", "Bend around the corner", "turns tight to the quarterback while leaning, or is pushed past the pocket"),
            T("power", "Power", "walks the blocker back, or is stood up"),
            T("set_edge", "Setting the edge", "holds the outside against the run and sheds, or is kicked out or reached"),
        ),
        "throws a forward pass to a receiver",
    ),
    "IDL": Position(
        "interior defensive lineman",
        "on the defensive line across from the guards or center.",
        "Note single or double teams on every play. Holding two blockers is a win even with no tackle."
        " Reaching the ball unblocked is not a win.",
        (
            T("pass_rush_win", "Pass-rush wins", "beats his blocker or collapses the pocket, or is stopped"),
            T("double_teams", "Holding up to double teams", "keeps his ground against two blockers, or is driven back"),
            T("get_off", "Get-off", "is among the first moving at the snap, or is late off the ball"),
            T("hand_use", "Hand use and shedding", "controls the blocker and gets free to the ball, or stays blocked"),
            T("pad_level", "Leverage", "plays lower than the blocker, or stands up and loses ground"),
            T("pursuit", "Pursuit", "chases plays outside his gap, or stops when the ball goes away"),
        ),
        "throws a forward pass to a receiver",
    ),
    "LB": Position(
        "linebacker",
        "a few yards behind the defensive line, usually between the tackles, though he may walk up to the line or out over the slot.",
        "Watch his first steps after the snap and compare them with where the ball goes."
        " Do not blame him for a catch unless you can see that it was his receiver or his area.",
        (
            T("diagnosis", "Reading the play", "first steps go toward where the ball ends up, or he bites on a fake or freezes"),
            T("block_shedding", "Taking on blocks", "strikes and gets off a blocker, or is washed out"),
            T("pursuit_angle", "Pursuit angles", "takes a path that meets the runner, or overruns or trails him"),
            T("missed_tackle", "Tackling", "squares up and finishes, or misses a runner he reached"),
            T("coverage", "Coverage", "gets depth and closes on receivers, or leaves space behind or beside him"),
            T("blitz", "Blitzing", "times the rush and gets through, or is picked up easily"),
        ),
        "kicks a field goal through the uprights",
    ),
    "CB": Position(
        "defensive back",
        "anywhere in the secondary: wide, over the slot, deep, or close to the line.",
        secondary.FOCUS,
        _backs("press", "man_coverage", "transitions", "zone_awareness", "slot_coverage", "ball_skills", "run_support", "missed_tackle"),
        "kicks a field goal through the uprights",
    ),
    "S": Position(
        "defensive back",
        "anywhere in the secondary: wide, over the slot, deep, or close to the line.",
        secondary.FOCUS,
        _backs("range", "last_line", "diagnosis", "man_coverage", "slot_coverage", "run_support", "missed_tackle", "ball_skills"),
        "kicks a field goal through the uprights",
    ),
}


def is_back(pos: str) -> bool:
    return pos in ("CB", "S")


def analyst_traits(pos: str) -> tuple[Trait, ...]:
    """Traits the analyst may use. Both kinds of defensive back get the full shared list."""
    return tuple(_BACKS.values()) if is_back(pos) else POSITIONS[pos].traits


def fits(trait_id: str, pos: str, spot: str) -> bool:
    """Whether a trait can be judged from this job. An unclear job allows only universal traits."""
    if not is_back(pos):
        return True
    spots = _BACKS[trait_id].spots
    return spots == SPOTS if spot == secondary.UNCLEAR else spot in spots
