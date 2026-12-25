"""Loading squads and team sheets from the save database."""

import json
from collections import defaultdict
from datetime import date

import numpy as np
from sqlalchemy import Connection, bindparam, select, text

from footsim.domain.attributes import ATTRIBUTES
from footsim.importers.generate import age_on
from footsim.match.teams import SquadPlayer, TeamSheet
from footsim.persistence.schema import club, player_attr, player_position, tactic
from footsim.world.context import World, default_instructions
from footsim.world.managing.drills import drills_of

# In a fixed order: who's picked when ratings tie, and so every match, mustn't depend on how
# SQLite happens to walk the playing view (player-id order is what the squads came in before it).
_SQUAD_SQL = text("""
    SELECT p.id, p.first_name, p.last_name, p.known_as, p.birth_date,
           pl.height_cm, pl.preferred_foot, pl.weak_foot,
           s.condition, s.injured_until, s.suspended_matches
    FROM playing k
    JOIN person p ON p.id = k.person_id
    JOIN player pl ON pl.person_id = p.id
    LEFT JOIN player_state s ON s.player_id = p.id
    WHERE k.club_id = :club
    ORDER BY p.id
""")


# A national team's players are its current squad (world/international), not a club's contracts.
_NATIONAL_SQUAD_SQL = text("""
    SELECT p.id, p.first_name, p.last_name, p.known_as, p.birth_date,
           pl.height_cm, pl.preferred_foot, pl.weak_foot,
           s.condition, s.injured_until, s.suspended_matches
    FROM national_squad k
    JOIN person p ON p.id = k.player_id
    JOIN player pl ON pl.person_id = p.id
    LEFT JOIN player_state s ON s.player_id = p.id
    WHERE k.club_id = :club
    ORDER BY p.id
""")


# A Club World Cup guest's players (world/international/guests.py): no contracts.
_GUEST_SQUAD_SQL = text(str(_NATIONAL_SQUAD_SQL).replace("national_squad", "guest_player"))


# Built once: with a column for each attribute, building them took longer than running them.
_ATTRS = select(player_attr.c.player_id, *(player_attr.c[a] for a in ATTRIBUTES)).where(
    player_attr.c.player_id.in_(bindparam("ids", expanding=True)))
_POSITIONS = select(player_position.c.player_id, player_position.c.position,
                    player_position.c.familiarity).where(
    player_position.c.player_id.in_(bindparam("ids", expanding=True)))


def display_name(first: str, last: str, known_as: str | None) -> str:
    return known_as or f"{first} {last}".strip()


def short_name(first: str, last: str, known_as: str | None) -> str:
    if known_as:
        return known_as
    return last if len(last) <= 14 else last.split()[0]


def load_squad(conn: Connection, club_id: int, day: date) -> list[SquadPlayer]:
    kind = conn.execute(text(
        "SELECT (SELECT 1 FROM national_team WHERE club_id = :c) AS national, "
        "(SELECT 1 FROM guest_club WHERE club_id = :c) AS guest"), {"c": club_id}).one()
    national = kind.national is not None
    sql = (_NATIONAL_SQUAD_SQL if national else _GUEST_SQUAD_SQL if kind.guest is not None
           else _SQUAD_SQL)
    rows = conn.execute(sql, {"club": club_id}).all()
    # A club's players away with their national teams can't play for it (world/international).
    # Imported here: world.international's package imports the lifecycle, which imports this
    # module, so a top-level import is a cycle when this module loads first.
    from footsim.world.international.common import away_players
    from footsim.world.international.discipline import banned

    ids = [r.id for r in rows]
    away = set() if national else away_players(conn, day, ids)
    # A national team's players: its own bans (none for a friendly), not their clubs'.
    bans = banned(conn, club_id, day) if national else set()
    if not ids:
        return []
    found = conn.execute(_ATTRS, {"ids": ids}).all()
    attrs = dict(zip((r[0] for r in found),
                     np.array([r[1:] for r in found], dtype=np.float64), strict=True))
    positions: dict[int, dict[str, int]] = defaultdict(dict)
    for player_id, position, familiarity in conn.execute(_POSITIONS, {"ids": ids}).all():
        positions[player_id][position] = familiarity
    squad = []
    for r in rows:
        fams = positions[r.id]
        injured = r.injured_until is not None and date.fromisoformat(r.injured_until) > day
        squad.append(SquadPlayer(
            player_id=r.id,
            name=display_name(r.first_name, r.last_name, r.known_as),
            short_name=short_name(r.first_name, r.last_name, r.known_as),
            primary_position=max(fams, key=lambda pos: fams[pos]) if fams else "CM",
            positions=fams,
            attrs=attrs[r.id],
            condition=float(r.condition if r.condition is not None else 100.0),
            available=(not injured and r.id not in away
                       and (r.id not in bans if national else not (r.suspended_matches or 0))),
            height_cm=r.height_cm or 180,
            preferred_foot=r.preferred_foot,
            weak_foot=r.weak_foot,
            age=age_on(date.fromisoformat(r.birth_date), day),
        ))
    return squad


def club_name(conn: Connection, club_id: int) -> str:
    return str(conn.execute(select(club.c.name).where(club.c.id == club_id)).scalar_one())


def team_sheet(conn: Connection, world: World, club_id: int, day: date) -> TeamSheet:
    squad = load_squad(conn, club_id, day)
    row = conn.execute(select(tactic).where(tactic.c.club_id == club_id)).first()
    instructions = default_instructions(world.defs)
    formation_key, roles, lineup = "4-3-3", {}, None
    if row is not None:
        formation_key = row.formation
        roles = json.loads(row.roles)
        lineup = {k: int(v) for k, v in json.loads(row.lineup).items()} if row.lineup else None
        instructions.update(json.loads(row.instructions))
    sheet = world.picker.pick(
        club_id, club_name(conn, club_id), squad, world.defs.formations[formation_key],
        roles=roles, fixed=lineup, instructions=instructions,
    )
    sheet.drills = drills_of(conn, club_id)
    return sheet
