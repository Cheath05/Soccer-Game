"""News of the players the user has saved for later (his shortlist): one is put up for sale, moves,
nears the end of his contract, is out of one, enters college's transfer portal or retires, and the
day the user's own transfer window opens. Each day compares them with the day before, kept in the
save; somebody just saved is only noted. The lines go into the day's news, and the latest are kept
for the Saved players page and Home."""

from datetime import date
from typing import Any

from sqlalchemy import BindParameter, Connection, bindparam, text

from footsim.world.context import World
from footsim.world.meta import CareerMeta, read_key, write_key
from footsim.world.squads import display_name
from footsim.world.windows import club_window_nation, open_window

SHORTLIST = "shortlist"  # game_meta: the players the user keeps an eye on, in the order added
_BEFORE = "shortlist_before"  # how each of them stood yesterday
UPDATES = "shortlist_updates"  # {"unread": how many he hasn't looked at, "lines": the latest first}
SAVED = "On your saved list: "  # how each line starts (api/news.py puts them together)
KEPT = 30  # lines
ENDS_SOON = 183  # days before a contract runs out that he's told: when others may talk to him
AGAIN = 120  # days before he's told again that the same man is up for sale
NAMED = 4  # players named in one line


def saved_day(conn: Connection, world: World, meta: CareerMeta, day: date) -> list[str]:
    """What has become of the user's saved players since yesterday."""
    ids = [int(i) for i in read_key(conn, SHORTLIST, [])]
    before: dict[str, dict[str, Any]] = read_key(conn, _BEFORE, {})
    if not ids and not before:
        return []
    now = _standing(conn, ids, day)
    found: list[tuple[int | None, str]] = []
    mine = (meta.user_club_id,) if meta.user_club_id is not None else ()
    window = _window_opens(conn, world, meta, day)
    if window is not None and now:
        found.append((None, _window_line(now, window)))
    for pid in ids:
        was, him = before.get(str(pid)), now.get(str(pid))
        if him is not None and was is not None and him["club"] not in mine and (
                line := _change(was, him, day)):
            found.append((pid, line))
        if him is not None and was is not None:
            him["told"] |= was["told"] and him["ends"] == was["ends"]
            him["sale"] = him["sale"] if him["listed"] and not was["listed"] else was["sale"]
    if now != before:
        write_key(conn, _BEFORE, now)
    if not found:
        return []
    kept = read_key(conn, UPDATES, {"unread": 0, "lines": []})
    lines = [{"day": day.isoformat(), "player_id": pid, "text": line} for pid, line in found]
    write_key(conn, UPDATES, {"unread": min(KEPT, kept["unread"] + len(lines)),
                              "lines": (lines + kept["lines"])[:KEPT]})
    return [SAVED + line for _, line in found]


def _standing(conn: Connection, ids: list[int], day: date) -> dict[str, dict[str, Any]]:
    """How each of them stands: his club, whether he's for sale, when his contract ends (and
    whether that's been told), if he's in the transfer portal, or has retired."""
    if not ids:
        return {}
    who: BindParameter[list[int]] = bindparam("ids", expanding=True)
    rows = conn.execute(text(
        "SELECT pe.id, pe.first_name, pe.last_name, pe.known_as, p.retired_on, k.club_id, "
        "k.listed, k.end_date, k.kind, c.name AS club FROM person pe "
        "JOIN player p ON p.person_id = pe.id "
        "LEFT JOIN contract k ON k.person_id = pe.id AND k.is_active = 1 AND k.kind != 'loan' "
        "LEFT JOIN club c ON c.id = k.club_id WHERE pe.id IN :ids").bindparams(who),
        {"ids": ids}).all()
    portal = {int(i) for (i,) in conn.execute(text(
        "SELECT player_id FROM recruit WHERE player_id IN :ids AND source = 'portal' "
        "AND status = 'open'").bindparams(who), {"ids": ids})}
    return {str(r.id): {
        "name": display_name(r.first_name, r.last_name, r.known_as), "club": r.club_id,
        "club_name": r.club, "listed": bool(r.listed), "ends": r.end_date,
        "college": r.kind == "college", "portal": int(r.id) in portal,
        "retired": r.retired_on is not None, "sale": day.isoformat() if r.listed else None,
        "told": r.end_date is not None and _soon(r.end_date, day)} for r in rows}


def _soon(ends: str, day: date) -> bool:
    return 0 <= (date.fromisoformat(ends) - day).days <= ENDS_SOON


def _change(was: dict[str, Any], him: dict[str, Any], day: date) -> str | None:
    """The one thing worth saying of what has changed about him, if anything has."""
    name, club = him["name"], him["club_name"]
    if him["retired"]:
        return None if was["retired"] else f"{name} has retired."
    if him["club"] != was["club"]:
        if him["club"] is None:
            return f"{name} has left {was['club_name']} and is free to sign."
        return f"{name} has joined {club}."
    if him["portal"] and not was["portal"]:
        return f"{name} ({club}) has entered the transfer portal: you can recruit him."
    if him["listed"] and not was["listed"] and (
            was["sale"] is None or (day - date.fromisoformat(was["sale"])).days > AGAIN):
        return f"{name} has been put up for sale by {club}."
    # A college player's runs out when he has used up his years: no news to a club.
    if him["told"] and not (was["told"] and was["ends"] == him["ends"]) and not him["college"]:
        ends = date.fromisoformat(him["ends"])
        return f"{name}’s contract with {club} runs out on {ends.day} {ends:%B}."
    return None


def _window_opens(conn: Connection, world: World, meta: CareerMeta, day: date) -> date | None:
    """The last day of the user's club's transfer window, if it opens today."""
    if meta.user_club_id is None:
        return None
    if conn.execute(text("SELECT 1 FROM college_team WHERE club_id = :c"),
                    {"c": meta.user_club_id}).first() is not None:
        return None  # a college program recruits instead
    window = open_window(world, club_window_nation(conn, meta.user_club_id, meta.season_id),
                         meta.season_id, day)
    return window.end if window is not None and window.start == day else None


def _window_line(now: dict[str, dict[str, Any]], until: date) -> str:
    sale = [h["name"] for h in now.values() if h["listed"] and not h["retired"]]
    free = [h["name"] for h in now.values() if h["club"] is None and not h["retired"]]
    parts = [f"{_names(who)} {'is' if len(who) == 1 else 'are'} {what}"
             for who, what in ((sale, "up for sale"), (free, "free to sign")) if who]
    line = f"the transfer window is open until {until.day} {until:%B}"
    return f"{line}; {' and '.join(parts)}." if parts else f"{line}."


def _names(who: list[str]) -> str:
    if len(who) > NAMED:
        return f"{', '.join(who[:NAMED])} and {len(who) - NAMED} more"
    return " and ".join([", ".join(who[:-1]), who[-1]] if len(who) > 1 else who)
