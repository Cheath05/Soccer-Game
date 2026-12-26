"""The one man somebody plays himself (data/config/match/own_man.yaml; match/engine/own_man.py)."""

from pydantic import Field

from footsim.defs.common import DefModel

Range = tuple[float, float]


class OwnMovesDef(DefModel):
    dead: float = Field(ge=0, lt=1)  # the stick this near the middle is let go of
    jogs: float = Field(gt=0, le=1)  # share of his top speed at full stick
    jockeys: float = Field(gt=0, le=1)  # ...and with L2
    ahead: float = Field(gt=0)  # m ahead of himself he makes for
    helps: float = Field(ge=0, le=180)  # degrees off the ball coming to him that he still meets it


class OwnTurnsDef(DefModel):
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
    driven: float = Field(ge=1)
    lob: Range
    furthest: float = Field(gt=0)
    crosses: Range  # m across the pitch, by how long it's held
    offside: float = Field(ge=0)
    through: Range  # m ahead of his man, by how long it's held
    leads: float = Field(ge=0, le=1)


class FinesseDef(DefModel):
    """A shot with a modifier held: from between ``far`` m it scores ``scores`` times as often."""

    far: Range
    scores: float = Field(gt=0)
    misses: float = Field(ge=0, le=1)  # more of them off target
    pace: float = Field(gt=0)
    winds_up: float = Field(ge=0)  # s before he strikes it


class ChipDef(DefModel):
    off_his_line: float = Field(ge=0)  # m a keeper has to be off it...
    scores: float = Field(gt=0)  # ...for a chip to score this much more often
    otherwise: float = Field(gt=0)
    misses: float = Field(ge=0, le=1)
    pace: float = Field(gt=0)
    winds_up: float = Field(ge=0)


class OwnShotsDef(DefModel):
    full: float = Field(gt=0)  # s of holding it that fill the bar
    assisted: float = Field(ge=0, le=1)
    corner: float = Field(gt=0, le=1)
    ideal: Range  # how full the bar should be: from this, and so much more a metre out...
    between: Range
    spare: float = Field(ge=0)  # ...give or take this
    over: float = Field(ge=0)
    under: float = Field(ge=0)
    open: Range  # x how often it scores aimed at the keeper, and away from him
    corners: float = Field(ge=0, le=1)
    pace: Range  # x its pace, by how full the bar is...
    heights: Range  # ...and how high (m) it's meant to go
    strays: float = Field(ge=0)  # m
    finesse: FinesseDef
    chip: ChipDef
    power: FinesseDef


class OwnTacklesDef(DefModel):
    reach: float = Field(gt=0)
    slides: float = Field(gt=0)
    misses: float = Field(ge=0)
    carries: float = Field(ge=0)
    grounded: float = Field(ge=0)
    contains: float = Field(gt=0)


class OwnSkillDef(DefModel):
    lasts: float = Field(gt=0)
    again: float = Field(ge=0)
    edge: float = Field(ge=0)
    slows: float = Field(gt=0, le=1)


class OwnCallsDef(DefModel):
    lasts: float = Field(gt=0)
    hears: float = Field(ge=0)
    pull: float = Field(ge=0)
    shoot: float = Field(ge=0)
    again: float = Field(ge=0)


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
    dead: float = Field(ge=1)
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


class OwnManDef(DefModel):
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
    helped: HelpedDef
    marks: MarksDef
    moments: MomentsDef
    short: ShortDef
