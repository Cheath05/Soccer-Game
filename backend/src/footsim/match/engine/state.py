"""Small state records shared by the engine modules."""

from dataclasses import dataclass, field
from enum import IntEnum

from footsim.match.engine.pitch import LENGTH

MAX_SUBS = 5
TARGET_EVERY = 3  # ticks between looks at where everyone should be...
UPDATE = 0.3  # ...which is this many seconds
TAKER_REACH = 1.2  # m: a restart's taker is on the ball within this distance of the spot


class Intent(IntEnum):
    """What a player off the ball is doing while his side has it (attack.py)."""

    HOLD = 0  # keeping his place, and finding a yard round it
    IN_BEHIND = 1  # running in behind their last line
    OVERLAP = 2  # going round the outside of the man on the ball
    UNDERLAP = 3  # going inside him
    ARRIVE_LATE = 4  # running into the box from midfield
    BOX = 5  # in the box for a cross
    DROP_DEEP = 6  # coming towards the ball, between the lines
    DRIFT_WIDE = 7  # going out to the wing
    INVERT = 8  # coming inside from it

    @property
    def forward(self) -> bool:
        """A run towards their goal: one to feed, to track, and to leave cover for."""
        return Intent.IN_BEHIND <= self <= Intent.ARRIVE_LATE


@dataclass
class TeamShape:
    """How a side is set up from one look at the game to the next."""

    attacking: bool = False
    looks: int = 0  # updates so far (it thinks again about who does what every few)
    thought_at: float = 0.0
    turned_at: float = -99.0  # when the ball last changed sides
    last_line: float = LENGTH  # the offside line it attacks, m from its own goal
    carrier: int = -1  # its man on the ball at its last look
    presser: int = -1  # its man going to the ball
    cuts_out: int = -1  # its man on his way to cut out a pass
    busy: tuple[int, ...] = ()  # its men on the ball or covering behind him at its last look
    goes_in: float = -1.0  # until when he's going in for it, not only holding the carrier up...
    goes_in_on: int = -1  # ...and on whom: once the ball has gone he starts again
    step: float = 0.0  # m its back line has stepped up (or dropped off) from where it would be


@dataclass
class PassInfo:
    passer: int
    receiver: int  # -1 for a clearance
    target: tuple[float, float]  # pitch coordinates
    lofted: bool
    kind: str  # pass | through | cross | clearance | throw
    tried: set[int] = field(default_factory=set)  # players who already tried to control it
    estimate: float = 1.0  # the passer's estimated success chance (for debugging/calibration)
    restart: str | None = None  # the restart this pass took (no offside from some, Law 11)
    intended: tuple[float, float] | None = None  # pitch point the passer aimed for, before error
    read_at: float = 0.0  # when the receiver has read where the ball is really going
    run_on: bool = False  # played ahead of him, for him to run on to
    at: float = 0.0  # when it was played
    into_box: bool = False  # meant for somebody in their penalty area


@dataclass
class ShotInfo:
    shooter: int
    outcome: str  # goal | saved | off | blocked
    xg: float
    keeper: int | None
    resolve_distance: float  # ball travel after which a save or block happens
    travelled: float = 0.0
    header: bool = False
    penalty: bool = False


@dataclass
class Restart:
    kind: str  # kickoff | throw_in | goal_kick | corner | free_kick | penalty
    team: int
    spot: tuple[float, float]
    ready_at: float  # the earliest it can be taken
    taker: int | None = None
    # Timing and layout (restarts.yaml): throw_in, long_throw, dangerous_free_kick, ...
    variant: str = ""
    awarded_at: float = 0.0
    deadline: float = 0.0  # taken by then even if not everyone is in place
    placed: bool = True  # False while the ball is still where it went out
    # Who goes where (pitch coordinates) as it's put into the box (set_pieces.py).
    runs: dict[int, tuple[float, float]] = field(default_factory=dict)
