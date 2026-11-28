"""Discipline in competitive internationals (rules.yaml ``discipline``), apart from club bans.

Every national team's World Cup qualifiers and finals book players and send them off, the
user's and the others' alike, and the bans that follow keep the players out of their country's
next competitive matches, as FIFA's disciplinary code: every ``yellows_for_ban`` yellows in a
competition is a one-match ban, a sending-off a ban by its reason. A ban from the qualifiers that
isn't served by their end carries into the finals (or the next qualifiers); yellows start again
with each competition, and at the finals after the rounds in ``wipe_yellows_after``. Friendlies
neither book nor serve. Club bans (world/results.py) neither count here nor keep a player out of
his country's matches, and these don't keep him out of his club's.

The book is in game_meta ``intl_discipline``: player id -> his team (``t``, the national team's
club id), the competition his yellows are in (``c``, its key), the yellows (``y``) and the
competitive matches left to serve (``b``). Players with neither are dropped.
"""

import json
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Connection, text

from footsim.match.report import RED_DOGSO, RED_SECOND_YELLOW, MatchReport
from footsim.world.context import World
from footsim.world.international.common import FRIENDLY, TYPE
from footsim.world.international.editions import FINALS, of_stage

KEY = "intl_discipline"  # game_meta


@dataclass(frozen=True)
class Standing:
    yellows: int  # in the competition he was last booked in
    banned: int  # competitive matches left to serve


def _load(conn: Connection) -> dict[str, dict[str, Any]]:
    value = conn.execute(text("SELECT value FROM game_meta WHERE key = :k"), {"k": KEY}).scalar()
    found = json.loads(value) if value is not None else {}
    return found if isinstance(found, dict) else {}


def _save(conn: Connection, book: dict[str, dict[str, Any]]) -> None:
    kept = {pid: e for pid, e in sorted(book.items(), key=lambda kv: int(kv[0]))
            if e["y"] or e["b"]}
    conn.execute(text("INSERT INTO game_meta (key, value) VALUES (:k, :v) "
                      "ON CONFLICT(key) DO UPDATE SET value = excluded.value"),
                 {"k": KEY, "v": json.dumps(kept)})


def competitive(conn: Connection, fixture_id: int) -> tuple[str, str] | None:
    """A competitive international fixture's (competition key, stage); None for any other."""
    row = conn.execute(text(
        "SELECT c.key, c.type, f.stage FROM fixture f JOIN competition c "
        "ON c.id = f.competition_id WHERE f.id = :f"), {"f": fixture_id}).first()
    if row is None or row.type != TYPE or row.key == FRIENDLY:
        return None
    return str(row.key), str(row.stage or "")


def is_international(conn: Connection, fixture_id: int) -> bool:
    return conn.execute(text(
        "SELECT 1 FROM fixture f JOIN competition c ON c.id = f.competition_id "
        "WHERE f.id = :f AND c.type = :t"), {"f": fixture_id, "t": TYPE}).first() is not None


def record(conn: Connection, world: World, fixture_id: int, report: MatchReport) -> None:
    """After a competitive international: both teams' banned players have served a match, then
    this match's bookings and sendings-off are added."""
    found = competitive(conn, fixture_id)
    if found is None:
        return
    comp, stage = found
    rules = world.defs.international.rules.discipline
    book = _load(conn)
    teams = {report.home_club_id, report.away_club_id}
    for entry in book.values():
        if entry["t"] in teams and entry["b"] > 0:
            entry["b"] -= 1
    reds = {e.player_id: e.detail for e in report.events if e.type == "red"}
    for ln in sorted(report.players.values(), key=lambda p: p.player_id):
        if not (ln.yellow or ln.red):
            continue
        entry = book.setdefault(str(ln.player_id), {"t": ln.club_id, "c": comp, "y": 0, "b": 0})
        entry["t"] = ln.club_id
        if entry["c"] != comp:  # yellows start again with each competition
            entry["c"], entry["y"] = comp, 0
        if ln.red:
            reason = reds.get(ln.player_id)
            entry["b"] += (rules.second_yellow_ban if reason == RED_SECOND_YELLOW else
                           rules.dogso_ban if reason == RED_DOGSO else rules.straight_red_ban)
        else:
            entry["y"] += 1
            if entry["y"] % rules.yellows_for_ban == 0:
                entry["b"] += 1
    if stage.startswith(FINALS):
        place = of_stage(world, stage)
        if place is not None and place[1] in rules.wipe_yellows_after:
            for entry in book.values():
                if entry["t"] in teams and entry["c"] == comp:
                    entry["y"] = 0
    _save(conn, book)


def standings(conn: Connection, club_id: int) -> dict[int, Standing]:
    """A national team's booked and banned players."""
    return {int(pid): Standing(int(e["y"]), int(e["b"])) for pid, e in _load(conn).items()
            if e["t"] == club_id}


def next_is_competitive(conn: Connection, club_id: int, day: date) -> bool:
    """Whether a national team's next match from ``day`` on is a competitive one (its bans
    count for it); False with none scheduled."""
    row = conn.execute(text(
        "SELECT f.id FROM fixture f WHERE f.status = 'scheduled' AND f.date >= :d "
        "AND (f.home_club_id = :c OR f.away_club_id = :c) ORDER BY f.date, f.id LIMIT 1"),
        {"d": day.isoformat(), "c": club_id}).first()
    return row is not None and competitive(conn, int(row.id)) is not None


def banned(conn: Connection, club_id: int, day: date) -> set[int]:
    """The national team's players banned from its next match (none when it's a friendly)."""
    if not next_is_competitive(conn, club_id, day):
        return set()
    return {pid for pid, s in standings(conn, club_id).items() if s.banned > 0}
