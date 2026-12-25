"""The managers' job market, and the days that move the manager's own career along.

Clubs lose their managers: the lower a board's confidence (world/finance.py), the likelier, and
some simply move on; NCAA programs change coaches in January. The user applies for a vacancy and
hears within days; now and then a club comes to him. Whether they want him depends on his
reputation and skills against the club's reputation. An offer is a salary and a length: he may
ask for more once, sign, or let it lapse. Signing takes him there at once (``take_club``): the
computer runs his old club from then on. He always has a job: a contract that runs out is
extended on the same terms, and nobody sacks him.

Every draw comes from ``derive_rng`` by the day and club, so asking again after a reload gets the
same answer.
"""

import json
import math
from datetime import date, timedelta

from sqlalchemy import Connection, text

from footsim.core.rng import derive_rng
from footsim.world.college.common import is_college_club
from footsim.world.context import World
from footsim.world.managing import profile as pf
from footsim.world.managing.profile import Course, Offer, Profile, Spell, Vacancy
from footsim.world.meta import CareerMeta, read_key, write_meta
from footsim.world.money import money_text


class JobRefused(ValueError):
    """Why something on the job market can't happen (shown to the user)."""


def _name(conn: Connection, club_id: int) -> str:
    return str(conn.execute(text("SELECT name FROM club WHERE id = :c"),
                            {"c": club_id}).scalar_one())


def _manager(conn: Connection, world: World, meta: CareerMeta) -> Profile:
    found = pf.load(conn, world, meta)
    if found is None:
        raise JobRefused("You're only watching: you have no team to manage.")
    return found


def _nice(day: str | date) -> str:
    return (day if isinstance(day, date) else date.fromisoformat(day)).strftime("%-d %B")


# --- his chances -----------------------------------------------------------------------------


def chance(conn: Connection, world: World, meta: CareerMeta, profile: Profile, club_id: int
           ) -> float:
    """The chance ``club_id`` would take him today."""
    rules = world.defs.manager.jobs
    standing = profile.reputation + rules.per_level * sum(v - 1 for v in profile.skills.values())
    if meta.user_club_id is not None:
        if is_college_club(conn, club_id) != is_college_club(conn, meta.user_club_id):
            standing -= rules.crossing
        standing -= rules.per_year * max(0, profile.until_season - meta.season_id)
    gap = standing - pf.club_reputation(conn, club_id)
    return 1 / (1 + math.exp(-gap / rules.scale))


def _offer(conn: Connection, world: World, meta: CareerMeta, profile: Profile, club_id: int,
           day: date, better: float = 1.0, renewal: bool = False) -> Offer:
    pay, rules = world.defs.manager.pay, world.defs.manager.jobs
    rng = derive_rng(meta.seed, "manager-offer", club_id, day.isoformat())
    return Offer(club_id, pf._round_pay(pf.pay_for(conn, world, club_id, profile.reputation)
                                        * better),
                 int(rng.integers(pay.years[0], pay.years[1] + 1)), day.isoformat(),
                 (day + timedelta(days=rules.offer_days * (3 if renewal else 1))).isoformat(),
                 renewal)


# --- vacancies -------------------------------------------------------------------------------


def _open_vacancies(conn: Connection, world: World, meta: CareerMeta, profile: Profile,
                    day: date) -> None:
    rules = world.defs.manager.jobs
    taken = {v.club_id for v in profile.vacancies} | {meta.user_club_id}
    rng = derive_rng(meta.seed, "manager-vacancies", day.isoformat())
    first = not profile.opened
    base = rules.summer_moves_on if first or day.month in (6, 7) else rules.moves_on
    leaving: list[tuple[int, bool]] = []
    for r in conn.execute(text(
            "SELECT m.club_id, f.board_confidence FROM club_league_membership m "
            "JOIN competition c ON c.id = m.competition_id "
            "JOIN club_finance f ON f.club_id = m.club_id "
            "WHERE m.season_id = :s AND c.type = 'league' ORDER BY m.club_id"),
            {"s": meta.season_id}):
        confidence = 100 if r.board_confidence is None else int(r.board_confidence)
        sacked = next((p for limit, p in rules.sacked if confidence <= limit), None)
        roll = float(rng.random())
        if r.club_id not in taken and roll < (base if sacked is None else sacked):
            leaving.append((int(r.club_id), sacked is not None))
    if day.month == rules.college_month or first:
        below = _college_shortfall(conn, world, meta) if not first else {}
        for (club_id,) in conn.execute(text("SELECT club_id FROM college_team ORDER BY club_id")):
            sacked_now = below.get(int(club_id), 0.0) >= rules.college_gap
            limit = rules.college_sacked if sacked_now else rules.college_moves_on
            if float(rng.random()) < limit and club_id not in taken:
                leaving.append((int(club_id), sacked_now))
    room = max(0, rules.max_open - len(profile.vacancies))
    if len(leaving) > room:
        keep = sorted(rng.permutation(len(leaving))[:room].tolist())
        leaving = [leaving[k] for k in keep]
    until = (day + timedelta(days=rules.open_days)).isoformat()
    profile.vacancies += [Vacancy(c, day.isoformat(), until, s) for c, s in leaving]
    profile.opened = True


def college_standing(conn: Connection) -> dict[int, float]:
    """Each program's prestige today."""
    return {int(r.club_id): float(r.prestige or 0.0) for r in conn.execute(text(
        "SELECT club_id, prestige FROM college_team"))}


def _college_shortfall(conn: Connection, world: World, meta: CareerMeta) -> dict[int, float]:
    """How far below its standing each program finished this season's ranking (0-1; negative
    above it)."""
    from footsim.world.college.season import rankings  # college.season imports the finances

    rpi = rankings(conn, world, meta.season_id)
    if not rpi:
        return {}
    standing = college_standing(conn)
    clubs = sorted(c for c in rpi if c in standing)
    last = max(1, len(clubs) - 1)
    finished = {c: k / last for k, c in enumerate(sorted(clubs, key=lambda c: (-rpi[c], c)))}
    expected = {c: k / last for k, c in enumerate(sorted(clubs, key=lambda c: (-standing[c], c)))}
    return {c: finished[c] - expected[c] for c in clubs}


def _fill_vacancies(conn: Connection, world: World, profile: Profile, day: date) -> None:
    """Vacancies whose time is up go to somebody else, whose board starts afresh with him."""
    filled = [v.club_id for v in profile.vacancies if v.until <= day.isoformat()]
    if not filled:
        return
    profile.vacancies = [v for v in profile.vacancies if v.club_id not in filled]
    _fresh_start(conn, world, filled)


def _fresh_start(conn: Connection, world: World, clubs: list[int]) -> None:
    start = world.defs.finance.board.confidence_start
    conn.execute(text("UPDATE club_finance SET board_confidence = MAX(board_confidence, :s) "
                      "WHERE club_id = :c"), [{"c": c, "s": start} for c in clubs])


# --- what he does ----------------------------------------------------------------------------


def apply_for(conn: Connection, world: World, meta: CareerMeta, club_id: int, day: date) -> None:
    profile, rules = _manager(conn, world, meta), world.defs.manager.jobs
    if all(v.club_id != club_id for v in profile.vacancies):
        raise JobRefused("That job isn't open.")
    if club_id in profile.applications:
        raise JobRefused("You've applied there already.")
    if any(o.club_id == club_id for o in profile.offers):
        raise JobRefused("They've already made you an offer.")
    if len(profile.applications) >= rules.max_applications:
        raise JobRefused(f"You can have {rules.max_applications} applications in at once.")
    if club_id in profile.refused:
        raise JobRefused("You and they couldn't agree not long ago.")
    rng = derive_rng(meta.seed, "manager-answer-day", club_id, day.isoformat())
    wait = int(rng.integers(rules.answer_days[0], rules.answer_days[1] + 1))
    profile.applications[club_id] = (day + timedelta(days=wait)).isoformat()
    pf.save(conn, profile)


def withdraw(conn: Connection, world: World, meta: CareerMeta, club_id: int) -> None:
    profile = _manager(conn, world, meta)
    if profile.applications.pop(club_id, None) is None:
        raise JobRefused("You haven't applied there.")
    pf.save(conn, profile)


def _standing_offer(profile: Profile, club_id: int, day: date) -> Offer:
    for offer in profile.offers:
        if offer.club_id == club_id and offer.until >= day.isoformat():
            return offer
    raise JobRefused("That offer is no longer on the table.")


def ask_for_more(conn: Connection, world: World, meta: CareerMeta, club_id: int, percent: int,
                 day: date) -> str:
    """Ask for ``percent`` more on an offer, once. Returns how it went."""
    profile, rules = _manager(conn, world, meta), world.defs.manager.talks
    offer = _standing_offer(profile, club_id, day)
    if offer.talked:
        raise JobRefused("You've asked them once: this is their final offer.")
    if percent not in rules.agree:
        raise JobRefused("You can ask for " + ", ".join(f"{p}%" for p in rules.agree) + " more.")
    offer.talked = True
    rng = derive_rng(meta.seed, "manager-talks", club_id, offer.made)
    agrees = rules.agree[percent] + (profile.skills["people"] - 1
                                     ) * world.defs.manager.skills.people.talks
    if float(rng.random()) < agrees:
        offer.salary = pf._round_pay(offer.salary * (1 + percent / 100))
        said = (f"They agree: {money_text(offer.salary, world, meta.currency)} a year.")
    elif not offer.renewal and float(rng.random()) < rules.walk_away:
        profile.offers.remove(offer)
        profile.refused[club_id] = day.isoformat()
        said = "That's too much for them: they've withdrawn the offer."
    else:
        said = "They won't go higher. The offer stands."
    pf.save(conn, profile)
    return said


def decline(conn: Connection, world: World, meta: CareerMeta, club_id: int, day: date) -> None:
    profile = _manager(conn, world, meta)
    offer = _standing_offer(profile, club_id, day)
    profile.offers.remove(offer)
    if not offer.renewal:  # or he'd apply again and ask for more again
        profile.refused[club_id] = day.isoformat()
    pf.save(conn, profile)


def sign(conn: Connection, world: World, meta: CareerMeta, club_id: int, day: date) -> None:
    """Sign an offer: a new contract at his club, or a new club, his from today."""
    profile = _manager(conn, world, meta)
    offer = _standing_offer(profile, club_id, day)
    profile.salary = offer.salary
    until = meta.season_id + offer.years - (1 if day.month >= 7 else 0)
    profile.until_season = max(until, profile.until_season) if offer.renewal else until
    profile.offers.remove(offer)
    pf.save(conn, profile)
    if not offer.renewal:
        take_club(conn, world, meta, club_id, day)


def start_course(conn: Connection, world: World, meta: CareerMeta, skill: str, day: date) -> None:
    profile, rules = _manager(conn, world, meta), world.defs.manager.skills
    if skill not in pf.SKILLS:
        raise JobRefused(f"No such skill: {skill}.")
    if profile.course is not None:
        raise JobRefused("You're on a course already: one at a time.")
    level = profile.skills[skill]
    if level >= rules.levels:
        raise JobRefused("You've nothing left to learn there.")
    cost = rules.cost(level)
    if cost > profile.savings:
        raise JobRefused("You can't afford that course yet.")
    profile.post(day, -cost, f"{pf.SKILLS[skill]} course")
    profile.course = Course(skill, (day + timedelta(weeks=rules.course_weeks(level))).isoformat())
    pf.save(conn, profile)


def _from(conn: Connection, club_id: int, day: date) -> str:
    """The first day whose match at ``club_id`` is still to come: a change of manager on ``day``
    counts from then."""
    played = conn.execute(text(
        "SELECT 1 FROM fixture WHERE date = :d AND status = 'played' "
        "AND (home_club_id = :c OR away_club_id = :c)"), {"d": day.isoformat(), "c": club_id})
    return (day + timedelta(days=1) if played.first() is not None else day).isoformat()


def take_club(conn: Connection, world: World, meta: CareerMeta, club_id: int, day: date) -> None:
    """Make ``club_id`` the user's club from today (his country stays his). His old club goes to
    the computer: talks and bids in progress there end, and what he had set up for its players
    doesn't follow him."""
    from footsim.world.finance import set_budgets  # these import this module, or its package
    from footsim.world.managing.coaches import new_side
    from footsim.world.re_entry import forget_lists
    from footsim.world.season import set_ai_tactic
    from footsim.world.style_training import stop_gone

    profile = _manager(conn, world, meta)
    old = meta.user_club_id
    to_college = is_college_club(conn, club_id)
    unbudgeted: set[int] = set()  # clubs whose budget is worked out by other rules from now on
    if old is not None:
        from_college = is_college_club(conn, old)
        if not from_college:
            profile.board_wanted = meta.board_enabled
            if not meta.board_enabled:
                unbudgeted.add(old)
        meta.board_enabled = not to_college and profile.board_wanted
        conn.execute(text(
            "UPDATE transfer_offer SET status = 'withdrawn' WHERE status IN "
            "('pending', 'negotiating') AND (by_user = 1 OR owner_club_id = :c)"), {"c": old})
        set_ai_tactic(conn, world, old, day, True)
        conn.execute(text("DELETE FROM position_training WHERE player_id IN (SELECT person_id "
                          "FROM contract WHERE club_id = :c AND is_active = 1)"), {"c": old})
        forget_lists(conn, meta.season_id)
        for spell in profile.spells:
            if spell.end is None:
                spell.end = _from(conn, old, day)
    profile.spells.append(Spell(club_id, _from(conn, club_id, day)))
    profile.offers, profile.applications = [], {}
    profile.vacancies = [v for v in profile.vacancies if v.club_id != club_id]
    if not profile.salary:  # an offer from before he had pay (his country's job alone)
        profile.salary = pf.pay_for(conn, world, club_id, profile.reputation)
        profile.until_season = meta.season_id + world.defs.manager.pay.years[0] - 1
    meta.user_club_id = club_id
    stop_gone(conn, meta)
    meta.asking_prices, meta.gameday_visits = {}, {}
    meta.assistant_offers, meta.recruits_waiting = [], []
    write_meta(conn, meta)
    pf.save(conn, profile)
    new_side(conn, meta)
    _fresh_start(conn, world, [club_id])
    if not to_college and not meta.board_enabled:
        unbudgeted.add(club_id)  # without a board, all its cash is his to spend
    if unbudgeted:
        set_budgets(conn, world, meta, unbudgeted)


def offer_arrived(conn: Connection, day: date) -> bool:
    """Whether a new club made him an offer on ``day`` (the game stops for him to see it)."""
    raw = read_key(conn, pf.KEY, None)
    return raw is not None and any(o["made"] == day.isoformat() and not o["renewal"]
                                   for o in raw.get("offers", []))


# --- the days --------------------------------------------------------------------------------


def manager_day(conn: Connection, world: World, meta: CareerMeta, day: date) -> list[str]:
    """After ``day``: pay, courses, answers, offers that ran out, vacancies and approaches.
    Returns news for him."""
    profile = pf.load(conn, world, meta)
    if profile is None:
        return []
    before, today, news = json.dumps(pf.to_json(profile)), day.isoformat(), []
    if profile.nation_id != meta.user_nation_id:
        profile.nation_id, profile.nation_since = meta.user_nation_id, today
    if day.day == 1:
        club = meta.user_club_id
        if club is not None and profile.salary:
            profile.post(day, round(profile.salary / 12), f"Salary, {_name(conn, club)}")
        nation = pf.nation_pay(conn, world, meta, profile.reputation)
        if nation and meta.user_nation_id is not None:
            month = (day - timedelta(days=1)).replace(day=1)  # last month: for the days he had it
            held = max(0, (day - max(month, date.fromisoformat(profile.nation_since))).days)
            if held:
                profile.post(day, round(nation / 12 * held / (day - month).days),
                             f"Salary, {_name(conn, meta.user_nation_id)}")
    if profile.course is not None and profile.course.done <= today:
        skill = profile.course.skill
        profile.skills[skill] += 1
        profile.course = None
        news.append(f"Your {pf.SKILLS[skill].lower()} course is done: you're now level "
                    f"{profile.skills[skill]}.")
    news += _answers(conn, world, meta, profile, day)
    for lapsed in [o for o in profile.offers if o.until < today]:
        profile.offers.remove(lapsed)
        if not lapsed.renewal:
            profile.refused[lapsed.club_id] = today
        news.append(f"Your contract offer from {_name(conn, lapsed.club_id)} has run out.")
    wait = (day - timedelta(days=world.defs.manager.jobs.wait_days)).isoformat()
    profile.refused = {c: d for c, d in profile.refused.items() if d > wait}
    _fill_vacancies(conn, world, profile, day)
    if day.day == 1 or not profile.opened:
        _open_vacancies(conn, world, meta, profile, day)
    if day.day == world.defs.manager.jobs.approach_day:
        news += _approach(conn, world, meta, profile, day)
    if json.dumps(pf.to_json(profile)) != before:
        pf.save(conn, profile)
    return news


def _answers(conn: Connection, world: World, meta: CareerMeta, profile: Profile, day: date
             ) -> list[str]:
    news = []
    for club_id, due in sorted(profile.applications.items()):
        if due > day.isoformat():
            continue
        applied = profile.applications.pop(club_id)
        name = _name(conn, club_id)
        roll = float(derive_rng(meta.seed, "manager-application", club_id, applied).random())
        if all(v.club_id != club_id for v in profile.vacancies):
            news.append(f"Your application to {name}: the job has gone to somebody else.")
        elif roll < chance(conn, world, meta, profile, club_id):
            offer = _offer(conn, world, meta, profile, club_id, day)
            profile.offers.append(offer)
            news.append(f"Your application to {name}: they want you! "
                        f"{money_text(offer.salary, world, meta.currency)} a year for "
                        f"{offer.years} years. Their offer stands until {_nice(offer.until)}: "
                        "see My career.")
        else:
            profile.refused[club_id] = day.isoformat()
            news.append(f"Your application to {name}: they've chosen somebody else.")
    return news


def _approach(conn: Connection, world: World, meta: CareerMeta, profile: Profile, day: date
              ) -> list[str]:
    """A club with a vacancy may come to a manager who has a club. (One with only a country hears
    from clubs through world/international/club_offers.py.)"""
    rules = world.defs.manager.jobs
    if meta.user_club_id is None or any(not o.renewal for o in profile.offers):
        return []
    rng = derive_rng(meta.seed, "manager-approach", day.isoformat())
    if float(rng.random()) >= rules.approach:
        return []
    own = pf.club_reputation(conn, meta.user_club_id)
    keen = [v.club_id for v in profile.vacancies
            if v.club_id not in profile.applications and v.club_id not in profile.refused
            and pf.club_reputation(conn, v.club_id) >= own - rules.approach_below
            and chance(conn, world, meta, profile, v.club_id) >= rules.approach_min_chance]
    if not keen:
        return []
    club_id = keen[int(rng.integers(len(keen)))]
    offer = _offer(conn, world, meta, profile, club_id, day, better=rules.approach_pay)
    profile.offers.append(offer)
    return [f"{_name(conn, club_id)} want you as their manager: "
            f"{money_text(offer.salary, world, meta.currency)} a year for {offer.years} years. "
            f"Your answer is due by {_nice(offer.until)}: see My career."]


def season_review(conn: Connection, world: World, meta: CareerMeta, old_season: int, day: date,
                  standing: dict[int, float]) -> list[str]:
    """At the season's turn, before the boards set their new targets: his reputation moves with
    how the season went at each club he had, for the share of its matches that were his; his
    contract is looked at, and a club that owes him more offers it. ``standing``: the programs'
    prestige before the season counted towards it."""
    profile = pf.load(conn, world, meta)
    if profile is None or meta.user_club_id is None:
        return []
    club_id, rules, news = meta.user_club_id, world.defs.manager.reputation, []
    earned = sum(_share(conn, spell, old_season)
                 * _season_earned(conn, world, spell.club_id, old_season, standing)
                 for spell in profile.spells)
    moved = earned + rules.pull * (pf.club_reputation(conn, club_id) - profile.reputation)
    was = round(profile.reputation)
    profile.reputation = round(min(99.0, max(1.0, profile.reputation + moved)), 2)
    now = round(profile.reputation)
    if now != was:
        news.append(f"Your reputation as a manager {'rises' if now > was else 'falls'} from "
                    f"{was} to {now} after the season.")
    if profile.until_season < meta.season_id:
        profile.until_season = meta.season_id
        news.append("Your contract had run out: the club keeps you for another season on the "
                    "same pay.")
    worth = pf.pay_for(conn, world, club_id, profile.reputation)
    if worth >= profile.salary * world.defs.manager.pay.raise_from:
        offer = _offer(conn, world, meta, profile, club_id, day, renewal=True)
        profile.offers = [o for o in profile.offers if o.club_id != club_id] + [offer]
        news.append(f"Your club offer you a new contract: "
                    f"{money_text(offer.salary, world, meta.currency)} a year, up from "
                    f"{money_text(profile.salary, world, meta.currency)}. See My career.")
    pf.save(conn, profile)
    return news


def _share(conn: Connection, spell: Spell, season_id: int) -> float:
    """The share of the club's matches in the season that were his."""
    r = conn.execute(text(
        "SELECT COUNT(*) AS played, SUM(date >= :a AND date < :b) AS his FROM fixture "
        "WHERE season_id = :s AND status = 'played' AND (home_club_id = :c OR away_club_id = :c)"),
        {"s": season_id, "c": spell.club_id, "a": spell.start, "b": spell.end or "9999"}).one()
    return r.his / r.played if r.played else 0.0


def _season_earned(conn: Connection, world: World, club_id: int, season_id: int,
                   standing: dict[int, float]) -> float:
    """What a season at ``club_id`` did for his reputation, before the pull of the club's."""
    from footsim.world.college.season import NATIONAL_TITLE, rankings

    rules = world.defs.manager.reputation
    if is_college_club(conn, club_id):
        rpi = rankings(conn, world, season_id)
        earned = 0.0
        if club_id in rpi:
            below = sum(v < rpi[club_id] for v in rpi.values()) / len(rpi)
            smaller = sum(v < standing[club_id] for v in standing.values()) / len(standing)
            earned = max(-rules.most, min(rules.most, rules.college_rank * (below - smaller)))
        champion = conn.execute(text(
            "SELECT 1 FROM league_title WHERE season_id = :s AND club_id = :c AND title = :t"),
            {"s": season_id, "c": club_id, "t": NATIONAL_TITLE}).first()
        return earned + (rules.college_title if champion is not None else 0.0)
    row = conn.execute(text(
        "SELECT f.position, k.board_target FROM league_final f "
        "JOIN club_finance k ON k.club_id = f.club_id "
        "WHERE f.season_id = :s AND f.club_id = :c"), {"s": season_id, "c": club_id}).first()
    if row is None:
        return 0.0
    target = row.position if row.board_target is None else row.board_target
    earned = max(-rules.most, min(rules.most, rules.per_place * (target - row.position)))
    return float(earned + (rules.title if row.position == 1 else 0.0))
