"""The one man somebody plays himself (data/config/match/own_man.yaml; match/engine/own_man.py)."""

from pydantic import Field

from footsim.defs.common import DefModel

Range = tuple[float, float]


class TempoDef(DefModel):
    """x life the play goes by at."""

    slow: float = Field(gt=0)
    normal: float = Field(gt=0)
    fast: float = Field(gt=0)
    usual: str = Field(pattern="^(slow|normal|fast)$")

    def of(self, name: str) -> float:
        return {"slow": self.slow, "normal": self.normal, "fast": self.fast}[name]


class AgileDef(DefModel):
    """x movement.yaml for everybody, while a match is being played by somebody."""

    accelerates: float = Field(ge=1)
    turns: float = Field(ge=1)
    brakes: float = Field(ge=1)


class LegsDef(DefModel):
    """His own legs, as the picture moves them (m/s^2, ratings 0 to 100)."""

    grip: Range
    brakes: Range
    launch: Range
    fast: float = Field(gt=0, le=1)
    fades: float = Field(gt=0, le=1)
    ball: float = Field(gt=0, le=1)
    carries: Range
    most: float = Field(gt=0)
    trusts: float = Field(gt=0)


class OwnMovesDef(DefModel):
    dead: float = Field(ge=0, lt=1)  # the stick this near the middle is let go of
    jogs: float = Field(gt=0, le=1)  # share of his top speed at full stick
    jockeys: float = Field(gt=0, le=1)  # ...and with L2
    ahead: float = Field(gt=0)  # m ahead of himself he makes for
    receives: float = Field(ge=0, le=180)  # ...and one played to him
    helps: float = Field(ge=0, le=180)  # degrees off the ball coming to him that he still meets it


class OwnTurnsDef(DefModel):
    quick: float = Field(ge=1)
    settles: float = Field(ge=0)
    sees: float = Field(gt=0, le=180)  # degrees either side he can play it without turning
    waits: float = Field(ge=0)  # s he turns for at most


class OwnSwingsDef(DefModel):
    """Seconds from the button to the ball."""

    through: float = Field(ge=0, le=1)
    lob: float = Field(ge=0, le=1)
    shoot: float = Field(ge=0, le=1)
    tackle: float = Field(ge=0, le=1)
    slide: float = Field(ge=0, le=1)
    pass_: float = Field(ge=0, le=1, alias="pass")

    def of(self, what: str) -> float:
        return {"pass": self.pass_, "through": self.through, "lob": self.lob,
                "shoot": self.shoot}[what]


class OwnPassesDef(DefModel):
    wide: float = Field(gt=0)  # degrees off the stick that count as much as...
    far: float = Field(gt=0)  # ...this many metres off the distance asked for
    tap: float = Field(ge=0, le=1)
    short: float = Field(gt=0)
    long: float = Field(gt=0)
    usual: float = Field(gt=0)
    arrives: Range  # m/s, and so much more a metre
    driven: float = Field(ge=0)
    served: float = Field(ge=0, lt=1)
    ahead: float = Field(ge=0, le=1)
    lob: Range
    furthest: float = Field(gt=0)
    crosses: Range  # m across the pitch, by how long it's held
    offside: float = Field(ge=0)
    through: Range  # m ahead of his man, by how long it's held
    leads: float = Field(ge=0, le=1)


class StruckDef(DefModel):
    """A shot with a modifier held."""

    strays: float = Field(gt=0)
    pace: float = Field(gt=0)
    winds_up: float = Field(ge=0)  # s before he strikes it
    bends: float = Field(default=0.0, ge=0)  # m further from the keeper
    height: float | None = None  # m it's meant to go, however long it's held


class OverDef(DefModel):
    from_: float = Field(alias="from", gt=0, le=1)
    by: float = Field(ge=0)


class ShotBlocksDef(DefModel):
    within: float = Field(ge=0)  # m from its way a man gets something on it...
    near: float = Field(ge=0)  # ...from this far off it...
    far: float = Field(gt=0)  # ...to this
    chance: float = Field(ge=0, le=1)
    high: float = Field(gt=0)  # m up it's over him


class OwnKeeperDef(DefModel):
    stands: float = Field(ge=0)
    reacts: Range
    dives: Range
    most: float = Field(gt=0)
    height: float = Field(ge=0)
    blurs: float = Field(gt=0)
    sure: float = Field(gt=0, le=1)


class OwnShotsDef(DefModel):
    full: float = Field(gt=0)  # s of holding it that fill the bar
    assisted: float = Field(ge=0, le=1)
    corner: float = Field(gt=0, le=1)
    furthest: float = Field(gt=0, le=1)
    widest: float = Field(gt=0)
    heights: Range
    along: float = Field(ge=0)
    curve: float = Field(gt=0)
    over: OverDef
    pace: Range
    harder: Range
    strays: float = Field(ge=0)
    skilled: float = Field(ge=1)
    farther: float = Field(ge=0)
    pressed: float = Field(ge=0)
    turned: float = Field(ge=0)
    first: float = Field(ge=0)
    blocks: ShotBlocksDef
    keeper: OwnKeeperDef
    finesse: StruckDef
    chip: StruckDef
    power: StruckDef


class DawdlesDef(DefModel):
    more: float = Field(ge=0)
    under: float = Field(gt=0)


class OwnTacklesDef(DefModel):
    dawdles: DawdlesDef
    reach: float = Field(gt=0)
    slides: float = Field(gt=0)
    misses: float = Field(ge=0)
    carries: float = Field(ge=0)
    grounded: float = Field(ge=0)
    contains: float = Field(gt=0)
    expects: float = Field(ge=0)


class OwnSkillDef(DefModel):
    lasts: float = Field(gt=0)
    again: float = Field(ge=0)
    edge: float = Field(ge=0)
    slows: float = Field(gt=0, le=1)


class OwnCallsDef(DefModel):
    lasts: float = Field(gt=0)
    hears: float = Field(ge=0)
    pull: float = Field(ge=0)
    blocked: float = Field(ge=0)
    hopeless: float = Field(ge=0, le=1)
    looks: float = Field(gt=0)
    runs: float = Field(gt=0)
    shoot: float = Field(ge=0)
    again: float = Field(ge=0)


class TouchesDef(DefModel):
    """How near a ball going by has to be for somebody to get to it (m), and how often he does."""

    his: float = Field(gt=0)
    gets: float = Field(gt=0, le=1)
    cuts: Range
    sees: float = Field(ge=0)
    theirs: Range
    often: float = Field(gt=0, le=1)


class CutDef(DefModel):
    """Match seconds seen of the ball going out, a foul or a goal; and before it's taken."""

    out: float = Field(ge=0)
    foul: float = Field(ge=0)
    goal: float = Field(ge=0)
    run_in: float = Field(gt=0)
    worth: float = Field(ge=0)


class HelpedDef(DefModel):
    trigger: float = Field(gt=0)
    pressers: int = Field(ge=1)


class NearDef(DefModel):
    """Play this far up the pitch (m, his side's way), and this near him (m)."""

    from_: float = Field(alias="from", ge=0)
    reach: float = Field(gt=0)


class MarksDef(DefModel):
    """What each thing he does is worth in his own rating (match/live/marks.py)."""

    grows: float = Field(ge=0, le=1)
    moments: float = Field(gt=0)
    said: float = Field(ge=0)
    led_to: float = Field(ge=0)
    pass_: float = Field(ge=0, alias="pass")
    lost: float = Field(ge=0)
    take_on: float = Field(ge=0)
    chance: float = Field(ge=0)
    on_target: float = Field(ge=0)
    tackle: float = Field(ge=0)
    interception: float = Field(ge=0)
    block: float = Field(ge=0)
    clearance: float = Field(ge=0)
    missed: float = Field(ge=0)
    near: float = Field(ge=0)
    foul: float = Field(ge=0)
    goal: float = Field(ge=0)
    assist: float = Field(ge=0)
    yellow: float = Field(ge=0)
    red: float = Field(ge=0)


class MomentsDef(DefModel):
    """Which parts of the match he's played in (match/live/play.py)."""

    run_up: float = Field(gt=0)
    lead: float = Field(gt=0)
    foresees: Range
    cut: CutDef
    between: float = Field(ge=0)
    attack: NearDef
    defend: NearDef
    his: float = Field(ge=0)
    shortest: float = Field(ge=0)
    longest: float = Field(gt=0)
    lost: float = Field(ge=0)
    lingers: float = Field(ge=0)


class ShortDef(DefModel):
    """A match in short halves: how the clock goes, and how much livelier the play is."""

    halves: list[int]  # minutes to choose from
    usual: int
    full: float = Field(gt=0, lt=45)
    holds: float = Field(gt=0, le=1)
    forward: float = Field(ge=0)
    shoots: float = Field(ge=0)
    runs: float = Field(ge=1)
    marks: float = Field(ge=0, le=1)  # share of the way to his man a marker goes
    scores: float = Field(ge=1)
    tires: float = Field(gt=0, le=1)


class PassHelpDef(DefModel):
    manual: bool = False  # it goes just where he points
    likely: float = Field(default=0.0, ge=0)
    adapts: bool = False
    away: float = Field(default=0.0, ge=0)
    runs: list[float] = Field(default=[1.0], min_length=1)
    lifts_from: float = Field(default=0.0, ge=0)
    lifted: float = Field(default=0.0, ge=0)
    sticks: float = Field(default=0.0, ge=0)
    firms: float = Field(default=0.0, ge=0)
    near: float = Field(default=1.0, gt=0)
    strays: float = Field(ge=0, lt=1)


class ShotHelpDef(DefModel):
    manual: bool = False
    finds: list[float] = []  # shares of the way to a post he looks for an opening at
    points: float = Field(default=0.0, ge=0)
    goes_over: bool = True
    strays: float = Field(default=1.0, gt=0)


class DefendHelpDef(DefModel):
    steps: float = Field(default=0.0, ge=0)
    waits: float = Field(default=0.0, ge=0)
    jockeys: float = Field(default=0.0, ge=0)


class AssistsDef(DefModel):
    """How much he can be helped, by name."""

    passing: dict[str, PassHelpDef]
    shooting: dict[str, ShotHelpDef]
    defending: dict[str, DefendHelpDef]


class OwnManDef(DefModel):
    assists: AssistsDef
    tempo: TempoDef
    agile: AgileDef
    legs: LegsDef
    moves: OwnMovesDef
    turns: OwnTurnsDef
    swings: OwnSwingsDef
    keeps: float = Field(ge=0)  # s a button pressed early is remembered
    passes: OwnPassesDef
    shots: OwnShotsDef
    tackles: OwnTacklesDef
    skill: OwnSkillDef
    shield: float = Field(ge=0)
    calls: OwnCallsDef
    touches: TouchesDef
    helped: HelpedDef
    marks: MarksDef
    moments: MomentsDef
    short: ShortDef
