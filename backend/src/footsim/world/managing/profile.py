"""What the career keeps about the manager himself, and what his coaching skills do.

Everything is one JSON value in game_meta (``manager``), made the first time it's needed, so a
save from before it needs no migration: he starts at his club's reputation, on the pay it would
offer, with every skill at 1. Nothing about him reaches a match (what his coaches teach does:
coaches.py): his skills speed his players' growth, bring better youngsters and recruits, lower what
players ask and sharpen what he sees of their potential.
"""

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import Connection, text

from footsim.defs.manager_career import along
from footsim.world.college.common import is_college_club
from footsim.world.context import World
from footsim.world.meta import CareerMeta, read_key, write_key

KEY = "manager"  # game_meta
SKILLS = {"training": "Training", "recruiting": "Recruiting", "people": "Man-management",
          "scouting": "Scouting"}
LEDGER_KEPT = 40


@dataclass
class Spell:
    """A club managed, from ``start`` until ``end`` (None: still there)."""
    club_id: int
    start: str
    end: str | None = None


@dataclass
class Course:
    skill: str
    done: str  # the day it ends


@dataclass
class Offer:
    """A contract on the table: a new club's, or (``renewal``) his own club's."""
    club_id: int
    salary: int  # EUR a year
    years: int
    made: str
    until: str
    renewal: bool = False
    talked: bool = False  # he has asked for more already


@dataclass
class Vacancy:
    club_id: int
    opened: str
    until: str
    sacked: bool  # the last manager was; else he moved on


@dataclass
class Money:
    day: str
    amount: int
    what: str


@dataclass
class Profile:
    reputation: float
    salary: int  # EUR a year at his club (0: he has none)
    until_season: int  # the last season of his contract
    skills: dict[str, int] = field(default_factory=lambda: dict.fromkeys(SKILLS, 1))
    savings: int = 0
    course: Course | None = None
    spells: list[Spell] = field(default_factory=list)
    ledger: list[Money] = field(default_factory=list)  # the latest last
    board_wanted: bool = True  # whether he plays with a board, for after a college job
    vacancies: list[Vacancy] = field(default_factory=list)
    applications: dict[int, str] = field(default_factory=dict)  # club: the day it answers
    refused: dict[int, str] = field(default_factory=dict)  # club: the day it said no
    offers: list[Offer] = field(default_factory=list)
    opened: bool = False  # the job market has had its first vacancies
    nation_id: int | None = None  # his country's job, and the day he took it
    nation_since: str = ""

    def post(self, day: date, amount: int, what: str) -> None:
        self.savings += amount
        self.ledger = [*self.ledger, Money(day.isoformat(), amount, what)][-LEDGER_KEPT:]


def _from_json(raw: dict[str, Any]) -> Profile:
    course = raw.get("course")
    return Profile(
        reputation=float(raw["reputation"]), salary=int(raw["salary"]),
        until_season=int(raw["until_season"]),
        skills={k: int(raw.get("skills", {}).get(k, 1)) for k in SKILLS},
        savings=int(raw.get("savings", 0)), course=Course(**course) if course else None,
        spells=[Spell(**s) for s in raw.get("spells", [])],
        ledger=[Money(**m) for m in raw.get("ledger", [])],
        board_wanted=bool(raw.get("board_wanted", True)),
        vacancies=[Vacancy(**v) for v in raw.get("vacancies", [])],
        applications={int(k): str(v) for k, v in raw.get("applications", {}).items()},
        refused={int(k): str(v) for k, v in raw.get("refused", {}).items()},
        offers=[Offer(**o) for o in raw.get("offers", [])],
        opened=bool(raw.get("opened", False)), nation_id=raw.get("nation_id"),
        nation_since=str(raw.get("nation_since", "")))


def to_json(profile: Profile) -> dict[str, Any]:
    return asdict(profile)


def save(conn: Connection, profile: Profile) -> None:
    write_key(conn, KEY, to_json(profile))


def club_reputation(conn: Connection, club_id: int) -> float:
    return float(conn.execute(text("SELECT reputation FROM club WHERE id = :c"),
                              {"c": club_id}).scalar_one())


def nation_reputation(conn: Connection, world: World, club_id: int) -> float:
    elo: float = conn.execute(text("SELECT elo FROM national_team WHERE club_id = :c"),
                       {"c": club_id}).scalar_one()
    return world.defs.international.rules.reputation.of(float(elo))


def _round_pay(eur: float) -> int:
    """A yearly salary as contracts are written: two significant figures and a half."""
    step = 10 ** max(3, len(str(int(eur))) - 2) // 2
    return int(round(eur / step) * step)


def pay_for(conn: Connection, world: World, club_id: int, reputation: float) -> int:
    """What ``club_id`` pays a year for a manager of ``reputation``."""
    rules = world.defs.manager.pay
    club = club_reputation(conn, club_id)
    curve = rules.college if is_college_club(conn, club_id) else rules.club
    factor = min(rules.range[1], max(rules.range[0], 1 + rules.per_point * (reputation - club)))
    return _round_pay(along(curve, club) * factor)


def nation_pay(conn: Connection, world: World, meta: CareerMeta, reputation: float) -> int:
    """What his national team pays him a year (0 without one). Any country will have him
    (world/international), so it pays for his name as a manager, not for its own."""
    if meta.user_nation_id is None:
        return 0
    rules = world.defs.manager.pay
    return _round_pay(rules.nation_share * along(
        rules.club, min(reputation, nation_reputation(conn, world, meta.user_nation_id))))


def load(conn: Connection, world: World, meta: CareerMeta) -> Profile | None:
    """The manager; None in a career that only watches. Made (not yet kept) the first time."""
    raw = read_key(conn, KEY, None)
    if raw is not None:
        return _from_json(raw)
    if meta.user_club_id is None and meta.user_nation_id is None:
        return None
    if meta.user_club_id is None:
        assert meta.user_nation_id is not None
        return Profile(nation_reputation(conn, world, meta.user_nation_id), 0, 0,
                       board_wanted=meta.board_enabled)
    reputation = club_reputation(conn, meta.user_club_id)
    began: str = conn.execute(text("SELECT start_date FROM season ORDER BY id LIMIT 1")
                              ).scalar_one()
    college = is_college_club(conn, meta.user_club_id)
    return Profile(reputation, pay_for(conn, world, meta.user_club_id, reputation),
                   meta.season_id + world.defs.manager.pay.years[1] - 1,
                   spells=[Spell(meta.user_club_id, began)],
                   board_wanted=True if college else meta.board_enabled)


def managed_seasons(conn: Connection, world: World, meta: CareerMeta, club_id: int) -> set[int]:
    """The seasons he managed ``club_id`` for at least a month of."""
    profile = load(conn, world, meta)
    if profile is None:
        return set()
    found = set()
    for s in conn.execute(text("SELECT id, start_date, end_date FROM season")):
        for spell in profile.spells:
            if spell.club_id != club_id:
                continue
            start = max(spell.start, s.start_date)
            end = min(spell.end or meta.current_date.isoformat(), s.end_date)
            days = (date.fromisoformat(end) - date.fromisoformat(start)).days
            if days >= 30 or (spell.end is None and s.id == meta.season_id):
                found.add(int(s.id))
    return found


# --- what the skills do ----------------------------------------------------------------------


def above_first(conn: Connection, meta: CareerMeta, skill: str) -> int:
    """How many levels above the first he has in ``skill`` (0 for a career without him)."""
    raw = read_key(conn, KEY, None)
    return max(0, int(raw.get("skills", {}).get(skill, 1)) - 1) if raw is not None else 0


def growth_factors(conn: Connection, world: World, meta: CareerMeta) -> dict[int, float]:
    """The factor on growth of each player he trains: his own club's."""
    levels = above_first(conn, meta, "training")
    if meta.user_club_id is None or not levels:
        return {}
    factor = 1 + levels * world.defs.manager.skills.training.growth
    return dict.fromkeys(own_players(conn, meta.user_club_id), factor)


def own_players(conn: Connection, club_id: int) -> list[int]:
    return [int(r.person_id) for r in conn.execute(text(
        "SELECT DISTINCT person_id FROM contract WHERE club_id = :c AND is_active = 1 "
        "AND kind != 'loan' ORDER BY person_id"), {"c": club_id})]


def position_factors(conn: Connection, world: World, meta: CareerMeta) -> dict[int, float]:
    """How much faster each of his club's players learns a position."""
    levels = above_first(conn, meta, "training")
    if meta.user_club_id is None or not levels:
        return {}
    return dict.fromkeys(own_players(conn, meta.user_club_id),
                         1 + levels * world.defs.manager.skills.training.positions)


def academy_bonus(conn: Connection, world: World, meta: CareerMeta) -> tuple[float, float]:
    """What his club's youngsters gain in (overall, potential)."""
    levels = above_first(conn, meta, "recruiting")
    rules = world.defs.manager.skills.recruiting
    return levels * rules.overall, levels * rules.potential


def program_appeal(conn: Connection, world: World, meta: CareerMeta) -> float:
    """What he adds to his NCAA program's prestige in recruits' eyes."""
    return (above_first(conn, meta, "recruiting")
            * world.defs.manager.skills.recruiting.prestige)


def wage_factor(conn: Connection, world: World, meta: CareerMeta) -> float:
    """The share of their usual wage that players ask of him."""
    return 1 - above_first(conn, meta, "people") * world.defs.manager.skills.people.wages


def stay_bonus(conn: Connection, world: World, meta: CareerMeta) -> float:
    """What he adds to the chance that a college player he asks to stay does."""
    return above_first(conn, meta, "people") * world.defs.manager.skills.people.stay


def sharper(conn: Connection, world: World, meta: CareerMeta) -> float:
    """What he adds to his staff's knowledge of a player's potential."""
    return above_first(conn, meta, "scouting") * world.defs.manager.skills.scouting.knowledge
