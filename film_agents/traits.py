"""What each position's analyst looks for.

Each trait describes something visible on film that box scores miss. Ids match
config/positions.yaml where the scoring model has a film-only metric for it.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Trait:
    id: str
    label: str
    look_for: str


@dataclass(frozen=True)
class Position:
    role: str
    focus: str
    traits: tuple[Trait, ...]
    # A claim that cannot be true of this position. If the checker "sees" it,
    # the checker is agreeing blindly and none of its answers are trusted.
    control: str


T = Trait

POSITIONS: dict[str, Position] = {
    "QB": Position(
        "quarterback",
        "Watch his feet, eyes and the pocket before the ball. Judge the decision and the throw, "
        "not whether the receiver caught it.",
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
        "Separate what he created from what the blocking gave him. Note where first contact happens.",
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
        "Watch the release and route even when the ball goes elsewhere. Note how close the defender "
        "is when the ball arrives.",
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
        "Note whether he starts next to the tackle or split out. Give blocking as much attention as receiving.",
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
        "Ignore the ball. Watch him from the snap until the play ends, and only judge plays where "
        "his whole block is in the picture.",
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
        "Ignore the ball. Watch him from the snap until the play ends, including double teams and "
        "rushers who switch gaps.",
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
        "Watch his get-off against the ball's movement, his plan as a rusher and how he plays the "
        "run. A pressure can be excellent without a sack.",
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
        "Note single or double teams on every play. Holding two blockers is a win even with no tackle.",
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
        "Watch his first steps after the snap and compare them with where the ball goes.",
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
        "cornerback",
        "Judge coverage even when the ball goes elsewhere: a covered receiver who is not thrown to "
        "is a win. Skip plays where the broadcast view cuts him off.",
        (
            T("press", "Press technique", "disrupts the release with patient feet and hands, or lunges and is beaten off the line"),
            T("man_coverage", "Man coverage", "stays in the receiver's pocket through the break, or trails with visible space"),
            T("transitions", "Hips and transitions", "turns and runs smoothly, or loses steps when he opens up"),
            T("zone_awareness", "Zone awareness", "reads the quarterback and closes on throws in front, or lets receivers settle behind him"),
            T("ball_skills", "Playing the ball", "finds the ball and contests at the catch point, or never turns his head"),
            T("missed_tackle", "Tackling", "comes up and finishes, or misses a runner he reached"),
        ),
        "kicks a field goal through the uprights",
    ),
    "S": Position(
        "safety",
        "Note where he lines up: deep, near the line or over the slot. Broadcast views often hide "
        "deep safeties, so skip plays where he is out of the picture.",
        (
            T("range", "Range", "covers ground from depth to reach the throw, or arrives late"),
            T("diagnosis", "Reading the play", "breaks before or as the ball is thrown, or bites on a fake"),
            T("man_coverage", "Man coverage", "matches tight ends and slot receivers, or trails with visible space"),
            T("run_support", "Run support", "comes downhill under control to fill his lane, or is late or blocked"),
            T("missed_tackle", "Tackling", "squares up and finishes in space, or misses a runner he reached"),
            T("ball_skills", "Playing the ball", "finds the ball and contests at the catch point, or misplays it"),
        ),
        "kicks a field goal through the uprights",
    ),
}
