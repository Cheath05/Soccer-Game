"""Saving places for the better recruits (the user's request of 25 Dec).

Lower-ranked recruits make up their minds faster than the best ones, so they used to take a
college coach's last places and scholarship money, or the one place the recruiting assistant had
at a position, before the better ones had decided. With ``meta.hold_places`` (on unless the coach
turns it off) a recruit ready to commit to the coach's program waits while there isn't room for
him beside the better ones who have an offer and are still deciding:

- **Better** is the staff's estimate of his potential, then his national rank: the assistant's own
  order. Only recruits the program can realistically land hold a place (``fit_labels``: a good fit
  or a reach), so a long shot never keeps the others out.
- **Room** is a roster place and the scholarship money for each of them. While the assistant
  recruits, it's also the places it still needs at his position, where it withdraws its other offers
  once those are filled.
- **He won't wait for ever:** once his readiness passes ``user.hold_patience`` he takes his next
  best offer, if he has one. That's what saving a place costs. One with no other offer waits until
  the class closes, and signs then if there's still room.

Computer-run programs take commitments as they come."""

from collections import Counter
from typing import TYPE_CHECKING

from sqlalchemy import Connection

from footsim.world.meta import write_meta

if TYPE_CHECKING:
    from footsim.world.college.recruiting import Board, Program, Recruit

REALISTIC = ("good", "reach")
NAMED = 2  # the news names at most this many of those he's waiting for


class Holding:
    """The coach's open offers in order, best first, for one step of recruiting."""

    def __init__(self, board: "Board", order: list[int], needs: Counter[str] | None,
                 own: set[int]) -> None:
        self.board = board
        self.order = order  # recruits offered whom the program can land, best first
        self.places = {rid: n for n, rid in enumerate(order)}
        self.needs = needs  # the assistant's: places short by position group; None when it's off
        self.own = own  # the recruits the assistant offered
        user = board.user_program()
        assert user is not None
        self.program: Program = board.programs[user]
        self.before = Counter(self.program.class_groups)
        self.waiting: list[int] = []

    def _short(self, group: str) -> int:
        """Places the assistant still needs in ``group``, less those taken this step."""
        assert self.needs is not None
        return self.needs[group] - (self.program.class_groups[group] - self.before[group])

    def covered(self, r: "Recruit") -> bool:
        """The assistant offered him, and someone has taken the last place at his position."""
        return (self.needs is not None and r.id in self.own
                and self.program.class_groups[r.group] > self.before[r.group]
                and self._short(r.group) <= 0)

    def ahead(self, r: "Recruit", share: float) -> list[int]:
        """The better recruits still deciding whose places leave none for him; none if there's
        room for everyone."""
        last = self.places.get(r.id, len(self.order))
        better = [rid for rid in self.order[:last] if self._deciding(rid)]
        if not better:
            return []
        offers = self.board.by_club[self.program.club_id]
        kept = sum(offers[rid].share for rid in better)
        if (self.program.places_left(self.board.hs) - len(better) < 1
                or self.program.money_left() - kept + 1e-6 < share):
            return better
        if self.needs is not None:
            rivals = [rid for rid in better if self.board.recruits[rid].group == r.group]
            if (rivals and (r.id in self.own or not self.own.isdisjoint(rivals))
                    and self._short(r.group) - len(rivals) < 1):
                return rivals
        return []

    def _deciding(self, rid: int) -> bool:
        from footsim.world.college.recruiting import OFFERED, OPEN

        return (self.board.recruits[rid].status == OPEN
                and self.board.by_club[self.program.club_id][rid].status == OFFERED)

    def wait(self, r: "Recruit", ahead: list[int]) -> None:
        """He's asked to wait; the news says so the first time."""
        self.waiting.append(r.id)
        if r.id in self.board.meta.recruits_waiting:
            return
        names = [self.board.recruits[rid].name for rid in ahead[:NAMED]]
        more = len(ahead) - len(names)
        who = " and ".join(names) if not more else f"{', '.join(names)} and {more} more"
        self.board.news.append(
            f"{r.name} is ready to commit to you. You're saving the place for better recruits "
            f"still deciding ({who}), so he's waiting, but he won't wait for ever.")


def prepare(conn: Connection, board: "Board") -> Holding | None:
    """The coach's order for this step, or None when he doesn't save places (or there's no
    college coach)."""
    from footsim.world.college import coach
    from footsim.world.college.assistant import needs
    from footsim.world.college.recruiting import OFFERED, prestige_part
    from footsim.world.managing.profile import sharper

    user, meta = board.user_program(), board.meta
    if user is None or not meta.hold_places:
        return None
    sharp = sharper(conn, board.world, meta)
    ranked = []
    for rid, offer in board.by_club.get(user, {}).items():
        r = board.recruits[rid]
        fit = coach.fit_label(board.hs, prestige_part(board, r, board.programs[user]))
        if offer.status == OFFERED and fit in REALISTIC:
            _overall, potential = coach.seen(board, user, r, sharp)
            ranked.append((*wanted_first(potential.low + potential.high, r.national_rank), rid))
    short = needs(conn, board.world, meta) if meta.auto_recruiting else None
    return Holding(board, [rid for *_key, rid in sorted(ranked)], short,
                   set(meta.assistant_offers))


def wanted_first(potential: int, national_rank: int) -> tuple[int, int]:
    """How a coach's staff order recruits: the best by their estimate of his potential (the
    range's two ends added), then by national rank."""
    return -potential, national_rank


def keep(conn: Connection, board: "Board") -> None:
    """Remember who's waiting, for the recruiting page and the next step's news."""
    waiting = sorted(board.holding.waiting) if board.holding is not None else []
    if board.user_program() is not None and waiting != board.meta.recruits_waiting:
        board.meta.recruits_waiting = waiting
        write_meta(conn, board.meta)
