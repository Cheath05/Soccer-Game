"""The sandbox: money out of nowhere for the user's club and for himself, in any career at any
time, and coaches who work for him whatever his reputation. Computer clubs get none of it."""

from sqlalchemy import Connection, text

from footsim.world.college import program as pg
from footsim.world.college.common import is_college_club
from footsim.world.college.recruiting import FULL_RIDES
from footsim.world.context import World
from footsim.world.finance import Entry, post
from footsim.world.managing import coaches
from footsim.world.managing import profile as pf
from footsim.world.meta import CareerMeta, read_key, write_key

MOST = 10_000_000_000  # euros he or his club may have been given to


class NothingToGive(ValueError):
    """This career has nobody to give that money to."""


def club_money(conn: Connection, meta: CareerMeta) -> tuple[str, int] | None:
    """What his club has to spend, in cents, and what it's for (``transfers`` or a college
    ``program``); None if his team has no money of its own."""
    club_id = meta.user_club_id
    if club_id is None:
        return None
    if is_college_club(conn, club_id):
        builder = meta.college_mode == pg.BUILDER
        return ("program", pg.balance_of(conn, club_id)) if builder else None
    budget = conn.execute(text("SELECT transfer_budget_cents FROM club_finance WHERE club_id = :c"),
                          {"c": club_id}).scalar()
    return ("transfers", int(budget)) if budget is not None else None


def give_club(conn: Connection, meta: CareerMeta, euros: int) -> None:
    """``euros`` more in his club's bank, all of it to spend: the owner puts it in."""
    found = club_money(conn, meta)
    if found is None or meta.user_club_id is None:
        raise NothingToGive("Your team has no money of its own to spend.")
    kind, has = found
    cents = min(euros, max(0, MOST - has // 100)) * 100
    if kind == "program":
        pg.donate(conn, meta.user_club_id, meta.season_id, meta.current_date, cents)
        return
    post(conn, meta.current_date, meta.season_id, [Entry(meta.user_club_id, "adjustment", cents)])
    conn.execute(text("UPDATE club_finance SET transfer_budget_cents = transfer_budget_cents + :a "
                      "WHERE club_id = :c"), {"a": cents, "c": meta.user_club_id})


def give_manager(conn: Connection, world: World, meta: CareerMeta, euros: int) -> None:
    """``euros`` more in his own savings, which pay for his coaches and his coaching skills."""
    profile = pf.load(conn, world, meta)
    if profile is None:
        raise NothingToGive("You're only watching: there's nobody to give money to.")
    amount = min(euros, max(0, MOST - profile.savings))
    if amount:
        profile.post(meta.current_date, amount, "Sandbox money")
        pf.save(conn, profile)


def full_rides(conn: Connection, meta: CareerMeta) -> bool | None:
    """Whether his college program can afford a full scholarship for every player: a classic
    career's, where the program has no money of its own (None in any other)."""
    club_id = meta.user_club_id
    if club_id is None or not is_college_club(conn, club_id) or meta.college_mode == pg.BUILDER:
        return None
    return bool(read_key(conn, FULL_RIDES, False))


def set_full_rides(conn: Connection, meta: CareerMeta, on: bool) -> None:
    if full_rides(conn, meta) is None:
        raise NothingToGive("Only a classic college program can have that.")
    write_key(conn, FULL_RIDES, on)


def set_any_coach(conn: Connection, on: bool) -> None:
    write_key(conn, coaches.ANYBODY, on)
