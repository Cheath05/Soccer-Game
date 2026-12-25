"""The manager's own career: his contract, savings, coaching skills and the job market
(world/managing)."""

from collections.abc import Callable
from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import Connection, text

from footsim.api import queries
from footsim.api.routes import Session, _not_simulating
from footsim.api.schemas import ClubRef
from footsim.api.session import CareerSession
from footsim.world.college.common import is_college_club
from footsim.world.context import World, get_world
from footsim.world.managing import coaches as staff
from footsim.world.managing import jobs
from footsim.world.managing import profile as pf
from footsim.world.meta import CareerMeta, read_meta

router = APIRouter(prefix="/api/manager")


class SkillOut(BaseModel):
    key: str
    name: str
    level: int
    levels: int
    does: str  # what it's for, in this job
    now: str  # what it gives him now
    next: str | None  # and at the next level (None: at the top)
    cost_eur: int | None
    weeks: int | None


class CourseOut(BaseModel):
    skill: str
    done: str


class JobClubOut(BaseModel):
    club: ClubRef
    league: str | None
    nation: str | None
    college: bool
    reputation: int


class OfferOut(JobClubOut):
    salary_eur: int
    years: int
    until: str
    renewal: bool
    talked: bool


class VacancyOut(JobClubOut):
    opened: str
    sacked: bool
    salary_eur: int  # about what they'd pay him
    chance: float  # 0-1, of his application succeeding
    applied: bool
    answer_by: str | None
    refused: bool  # they said no to him, or he to them


class SpellOut(BaseModel):
    club: ClubRef
    start: str
    end: str | None
    played: int
    won: int
    drawn: int
    lost: int


class MoneyOut(BaseModel):
    day: str
    amount_eur: int
    what: str


class ManagerOut(BaseModel):
    name: str | None
    club: JobClubOut | None
    nation: ClubRef | None
    reputation: int
    salary_eur: int  # a year, at his club
    nation_salary_eur: int
    contract_until: str | None  # the summer it runs out
    savings_eur: int
    skills: list[SkillOut]
    course: CourseOut | None
    offers: list[OfferOut]
    vacancies: list[VacancyOut]  # the best chances first
    applications: int
    max_applications: int
    rises: list[int]  # the percentages he may ask for on an offer
    spells: list[SpellOut]  # the latest first
    ledger: list[MoneyOut]  # the latest first


class CoachOut(BaseModel):
    id: str
    name: str
    nation: str | None
    tier: int  # from 1
    tier_name: str
    style: str
    style_name: str
    second: str | None
    second_name: str | None
    pay_eur: int  # a year
    fee_eur: int  # to sign him, or to let him go once he's yours
    limit: float  # 0-1: how well a side can learn his style from him...
    second_limit: float  # ...and his second
    growth: float  # how much faster the players his style leans on grow (0.02: 2%; 0: no club)
    reputation: int  # what yours must be for him to come
    would_come: bool


class KnownOut(BaseModel):
    """How well the side knows a style."""

    style: str
    name: str
    known: float  # 0-1
    limit: float  # how far his coaches can take it
    weeks: int | None  # until it's there (None: it is, or it's fading)


class CoachesOut(BaseModel):
    hired: list[CoachOut]
    places: int
    market: list[CoachOut]
    known: list[KnownOut]  # the best known first
    tiers: list[str]
    savings_eur: int
    pay_eur: int  # a year, for all of them
    income_eur: int  # what he earns himself


class HireIn(BaseModel):
    coach_id: str


class ApplyIn(BaseModel):
    club_id: int


class CourseIn(BaseModel):
    skill: str


class RiseIn(BaseModel):
    percent: int


class TalksOut(BaseModel):
    said: str
    manager: ManagerOut


def _percent(value: float) -> str:
    return f"{value * 100:.1f}".rstrip("0").rstrip(".") + "%"


def _gives(world: World, skill: str, level: int, college: bool) -> str:
    """What ``level`` in ``skill`` gives him, in words, from the same numbers the game uses."""
    rules, up = world.defs.manager.skills, level - 1
    if not up:
        return "No bonus yet"
    if skill == "training":
        return (f"Players grow {_percent(up * rules.training.growth)} faster and learn positions "
                f"{_percent(up * rules.training.positions)} faster")
    if skill == "recruiting":
        if college:
            return f"+{up * rules.recruiting.prestige:.1f} prestige in recruits’ eyes"
        return f"Academy intake: +{up * rules.recruiting.potential:.1f} potential"
    if skill == "people":
        if college:
            return f"+{_percent(up * rules.people.stay)} chance that a player you ask to stay does"
        return f"Players ask for {_percent(up * rules.people.wages)} less in wages"
    return f"{_percent(up * rules.scouting.knowledge)} surer of a player’s potential"


DOES = {
    "training": ("How fast your players improve", "How fast your players improve"),
    "recruiting": ("How good your academy’s youngsters are", "How keen recruits are on you"),
    "people": ("What players ask to sign or stay, and your own pay talks",
               "Whether your best players stay, and your own pay talks"),
    "scouting": ("How clearly you see a player’s potential",
                 "How clearly you see what a recruit could become"),
}


def _clubs(conn: Connection, meta: CareerMeta, ids: list[int]) -> dict[int, JobClubOut]:
    """Each club with its league (or conference) and standing."""
    found = {}
    for club_id in dict.fromkeys(ids):
        r = conn.execute(text(
            "SELECT k.name, k.reputation, n.code AS nation, "
            "(SELECT c.name FROM club_league_membership m JOIN competition c "
            " ON c.id = m.competition_id WHERE m.club_id = k.id AND m.season_id = :s) AS league "
            "FROM club k LEFT JOIN nation n ON n.id = k.nation_id WHERE k.id = :c"),
            {"s": meta.season_id, "c": club_id}).one()
        college = is_college_club(conn, club_id)
        found[club_id] = JobClubOut(
            club=ClubRef(id=club_id, name=r.name), league="NCAA Division I" if college
            else r.league, nation=r.nation, college=college, reputation=round(r.reputation))
    return found


def _record(conn: Connection, spell: pf.Spell, names: dict[int, str]) -> SpellOut:
    won = drawn = lost = 0
    for r in conn.execute(text(
            "SELECT home_club_id, home_goals, away_goals FROM fixture WHERE status = 'played' "
            "AND (home_club_id = :c OR away_club_id = :c) AND date >= :a AND date < :b"),
            {"c": spell.club_id, "a": spell.start, "b": spell.end or "9999"}):
        ours, theirs = ((r.home_goals, r.away_goals) if r.home_club_id == spell.club_id
                        else (r.away_goals, r.home_goals))
        won, drawn, lost = (won + (ours > theirs), drawn + (ours == theirs), lost + (ours < theirs))
    return SpellOut(club=ClubRef(id=spell.club_id, name=names[spell.club_id]), start=spell.start,
                    end=spell.end, played=won + drawn + lost, won=won, drawn=drawn, lost=lost)


def _manager(conn: Connection) -> ManagerOut:
    world = get_world()
    meta = read_meta(conn)
    p = pf.load(conn, world, meta)
    if p is None:
        raise HTTPException(404, "watching only: you have no team to manage")
    rules, names = world.defs.manager, queries._club_names(conn)
    college = is_college_club(conn, meta.user_club_id)
    own = [meta.user_club_id] if meta.user_club_id is not None else []
    clubs = _clubs(conn, meta, own + [o.club_id for o in p.offers]
                   + [v.club_id for v in p.vacancies])
    skills = []
    for key, name in pf.SKILLS.items():
        level = p.skills[key]
        top = level >= rules.skills.levels
        skills.append(SkillOut(
            key=key, name=name, level=level, levels=rules.skills.levels, does=DOES[key][college],
            now=_gives(world, key, level, college),
            next=None if top else _gives(world, key, level + 1, college),
            cost_eur=None if top else rules.skills.cost(level),
            weeks=None if top else rules.skills.course_weeks(level)))
    vacancies = [VacancyOut(
        **clubs[v.club_id].model_dump(), opened=v.opened, sacked=v.sacked,
        salary_eur=pf.pay_for(conn, world, v.club_id, p.reputation),
        chance=round(jobs.chance(conn, world, meta, p, v.club_id), 2),
        applied=v.club_id in p.applications, answer_by=p.applications.get(v.club_id),
        refused=v.club_id in p.refused) for v in p.vacancies]
    until: str = conn.execute(text("SELECT end_date FROM season WHERE id = :s"),
                         {"s": meta.season_id}).scalar_one()
    today = meta.current_date.isoformat()
    return ManagerOut(
        name=meta.manager_name, club=clubs[own[0]] if own else None,
        nation=(ClubRef(id=meta.user_nation_id, name=names[meta.user_nation_id])
                if meta.user_nation_id is not None else None),
        reputation=round(p.reputation), salary_eur=p.salary if own else 0,
        nation_salary_eur=pf.nation_pay(conn, world, meta, p.reputation),
        contract_until=(str(date.fromisoformat(until).year + max(0, p.until_season
                                                                 - meta.season_id))
                        if own else None),
        savings_eur=p.savings, skills=skills,
        course=CourseOut(skill=p.course.skill, done=p.course.done) if p.course else None,
        offers=[OfferOut(**clubs[o.club_id].model_dump(), salary_eur=o.salary, years=o.years,
                         until=o.until, renewal=o.renewal, talked=o.talked)
                for o in p.offers if o.until >= today],
        vacancies=sorted(vacancies, key=lambda v: (-v.reputation, v.club.name)),
        applications=len(p.applications), max_applications=rules.jobs.max_applications,
        rises=sorted(rules.talks.agree),
        spells=[_record(conn, s, names) for s in reversed(p.spells)],
        ledger=[MoneyOut(day=m.day, amount_eur=m.amount, what=m.what)
                for m in reversed(p.ledger)])


@router.get("")
def manager(session: Session) -> ManagerOut:
    with session.read() as conn:
        return _manager(conn)


def _change[T](session: CareerSession, change: Callable[[Connection, World, CareerMeta], T],
               moves: bool = False) -> T:
    """One change to his career, saved. ``moves``: he may change clubs, so no match can be on."""
    _not_simulating(session)
    with session.write() as conn:
        if moves and session.live_matches:
            raise HTTPException(409, "finish the match being watched first")
        try:
            result = change(conn, get_world(), read_meta(conn))
        except jobs.JobRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    session.autosave()
    return result


@router.post("/course")
def start_course(body: CourseIn, session: Session) -> ManagerOut:
    _change(session, lambda c, w, m: jobs.start_course(c, w, m, body.skill, m.current_date))
    return manager(session)


@router.post("/applications")
def apply_for(body: ApplyIn, session: Session) -> ManagerOut:
    _change(session, lambda c, w, m: jobs.apply_for(c, w, m, body.club_id, m.current_date))
    return manager(session)


@router.delete("/applications/{club_id}")
def withdraw(club_id: int, session: Session) -> ManagerOut:
    _change(session, lambda c, w, m: jobs.withdraw(c, w, m, club_id))
    return manager(session)


@router.post("/offers/{club_id}/rise")
def ask_for_more(club_id: int, body: RiseIn, session: Session) -> TalksOut:
    said = _change(session, lambda c, w, m: jobs.ask_for_more(c, w, m, club_id, body.percent,
                                                              m.current_date))
    return TalksOut(said=said, manager=manager(session))


@router.post("/offers/{club_id}")
def sign(club_id: int, session: Session) -> ManagerOut:
    """Sign: a new contract at his club, or a new club from today."""
    _change(session, lambda c, w, m: jobs.sign(c, w, m, club_id, m.current_date), moves=True)
    return manager(session)


@router.delete("/offers/{club_id}")
def decline(club_id: int, session: Session) -> ManagerOut:
    _change(session, lambda c, w, m: jobs.decline(c, w, m, club_id, m.current_date))
    return manager(session)


def _coach(world: World, coach: staff.Coach, fee: int, reputation: float,
           club: bool) -> CoachOut:
    tier, styles = world.defs.coaches.tiers[coach.tier], world.defs.styles
    return CoachOut(
        id=coach.id, name=coach.name, nation=coach.nation, tier=coach.tier + 1,
        tier_name=tier.name, style=coach.style, style_name=styles[coach.style].name,
        second=coach.second, second_name=styles[coach.second].name if coach.second else None,
        pay_eur=coach.pay, fee_eur=fee, limit=tier.known[0], second_limit=tier.known[1],
        growth=tier.growth if club else 0.0, reputation=round(tier.reputation),
        would_come=staff.comes(reputation, tier))


@router.get("/coaches")
def coaches(session: Session) -> CoachesOut:
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        p = pf.load(conn, world, meta)
        if p is None:
            raise HTTPException(404, "watching only: you have no team to coach")
        has, club = staff.load(conn), meta.user_club_id is not None
        known = has.known if has.team == staff.side_of(meta) else {}
        limits = staff.limits(world, has.hired)
        standing = staff.standing(conn, world, p.reputation)
        rows = []
        for style in sorted(set(known) | set(limits), key=lambda s: (-known.get(s, 0.0),
                                                                     -limits.get(s, 0.0), s)):
            now = known.get(style, 0.0)
            days = staff.days_to_learn(world, now, has.hired, style)
            rows.append(KnownOut(style=style, name=world.defs.styles[style].name,
                                 known=round(now, 3), limit=limits.get(style, 0.0),
                                 weeks=max(1, round(days / 7)) if days else None))
        return CoachesOut(
            hired=[_coach(world, c, staff.leaving_fee(world, c), standing, club)
                   for c in has.hired],
            places=world.defs.coaches.staff,
            market=[_coach(world, c, staff.signing_fee(world, c), standing, club)
                    for c in staff.market(conn, world, meta, p.reputation)],
            known=rows, tiers=[t.name for t in world.defs.coaches.tiers],
            savings_eur=p.savings, pay_eur=sum(c.pay for c in has.hired),
            income_eur=(p.salary if meta.user_club_id is not None else 0)
            + pf.nation_pay(conn, world, meta, p.reputation))


@router.post("/coaches")
def hire_coach(body: HireIn, session: Session) -> CoachesOut:
    _change(session, lambda c, w, m: staff.hire(c, w, m, body.coach_id, m.current_date))
    return coaches(session)


@router.delete("/coaches/{coach_id}")
def let_coach_go(coach_id: str, session: Session) -> CoachesOut:
    _change(session, lambda c, w, m: staff.let_go(c, w, m, coach_id, m.current_date))
    return coaches(session)
