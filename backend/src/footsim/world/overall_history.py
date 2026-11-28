"""Every player's overall as each season began, kept so the season summary can show how the
user's players developed. A season's row is taken on its first day (at the career's start and at
each rollover, after the season's retirements and youth intake), so the next season's row is
also his overall at the end of this one."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date

import numpy as np
from sqlalchemy import Connection, select, text

from footsim.domain.attributes import ATTRIBUTES
from footsim.persistence.schema import player, player_attr, player_position
from footsim.world.context import World


def primary_positions(conn: Connection, ids: Sequence[int] | None = None) -> dict[int, str]:
    """Each player's best position (the alphabetically first of equals, as the squad page
    picks it); every player, or just ``ids``."""
    query = select(player_position).order_by(player_position.c.player_id,
                                             player_position.c.position)
    if ids is not None:
        query = query.where(player_position.c.player_id.in_(ids))
    best: dict[int, tuple[int, str]] = {}
    for pid, position, familiarity in conn.execute(query.with_only_columns(
            player_position.c.player_id, player_position.c.position,
            player_position.c.familiarity)):
        if pid not in best or familiarity > best[pid][0]:
            best[pid] = (familiarity, position)
    return {pid: position for pid, (_, position) in best.items()}


@dataclass
class _Shared:
    conn: Connection
    overalls: dict[int, int] | None = None


# Every player's overalls, worked out once while ``overalls_unchanged`` says they can't change.
_SHARED: ContextVar[_Shared | None] = ContextVar("shared_overalls", default=None)


@contextmanager
def overalls_unchanged(conn: Connection) -> Iterator[None]:
    """A stretch of work on ``conn`` that changes nobody's attributes, positions or retirement
    (the end of starting a career), so ``player_overalls`` of every player is worked out once
    and shared by everything in it that asks."""
    token = _SHARED.set(_Shared(conn))
    try:
        yield
    finally:
        _SHARED.reset(token)


def player_overalls(conn: Connection, world: World, ids: Sequence[int] | None = None
                    ) -> dict[int, int]:
    """Each player's overall now, in the group of his best position, rounded as the squad page
    shows it: every player still playing, or just ``ids`` (retired ones too)."""
    shared = _SHARED.get()
    if ids is not None or shared is None or shared.conn is not conn:
        return _player_overalls(conn, world, ids)
    if shared.overalls is None:
        shared.overalls = _player_overalls(conn, world, None)
    return dict(shared.overalls)


def _player_overalls(conn: Connection, world: World, ids: Sequence[int] | None
                     ) -> dict[int, int]:
    query = select(player_attr.c.player_id, *(player_attr.c[a] for a in ATTRIBUTES))
    if ids is None:
        query = query.join(player, player.c.person_id == player_attr.c.player_id).where(
            player.c.retired_on.is_(None))
    else:
        query = query.where(player_attr.c.player_id.in_(ids))
    rows = conn.execute(query).all()
    if not rows:
        return {}
    positions = primary_positions(conn, ids)
    groups = world.model.group_overalls(np.array([r[1:] for r in rows], dtype=float))
    group_of = {key: p.group for key, p in world.defs.positions.items()}
    return {r[0]: round(float(groups[group_of[positions.get(r[0], "CM")]][i]))
            for i, r in enumerate(rows)}


def record_season_start(conn: Connection, world: World, season_id: int, day: date) -> None:
    """Note every player's overall as ``season_id`` begins. A season already recorded for a
    player keeps its first row."""
    rows = [{"season": season_id, "pid": pid, "overall": overall, "day": day.isoformat()}
            for pid, overall in sorted(player_overalls(conn, world).items())]
    if rows:
        conn.execute(text(
            "INSERT OR IGNORE INTO player_season_overall (season_id, player_id, overall, "
            "recorded_on) VALUES (:season, :pid, :overall, :day)"), rows)
