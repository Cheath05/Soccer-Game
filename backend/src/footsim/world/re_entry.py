"""MLS's Re-Entry Draft (W9a follow-up; rules/mls.yaml ``re_entry``).

At the rollover (the game's off-season) the contracts that end leave as free agents
(world/renewals.py ``settle_expiring``). Those of MLS clubs' players who are at least
``min_age`` with ``min_mls_seasons`` seasons on MLS rosters, but don't meet MLS's free-agency
rules (``free_agency_min_age`` and ``free_agency_min_seasons``), go into the Re-Entry Draft first:
- **Until Stage 2** no MLS club may sign them but through the draft (clubs elsewhere may).
- **Stage 1** (``stage1``): the clubs take turns in the SuperDraft's order (last season's table,
  adjusted for the play-offs); a club that passes is done for the stage. A selection signs him at
  once on ``stage1_wage_share`` of his last wage (MLS: his option or last salary), if the rules
  allow.
- **Stage 2** (``stage2``): the same order with those left; the club holds his MLS rights for the
  season (``mls_rights`` kind re_entry) and offers ``stage2_wage_share`` of his last wage (at
  least the senior minimum); an AI club selects only a player it can sign then, the user signs
  from the Draft page (or as any free agent:
  no other MLS club may sign him).
- **After Stage 2** the players nobody selected are free agents like any other.

The user's club selects from its own lists, one per stage (the best of each still there when it's
on the clock); an AI club the best player left who'd be among its ``ai_squad_rank`` best by overall
and fits its roster on that wage.

A season's Re-Entry Draft (its pool, the user's lists, the selections) is kept under its own
game_meta key. Deterministic: no randomness."""

from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Connection, text

from footsim.defs.mls import ReEntryDef
from footsim.transfers.valuation import years_old
from footsim.world.context import World
from footsim.world.draft import draft_order
from footsim.world.meta import CareerMeta, read_key, write_key
from footsim.world.mls import _club_country, _weekly, figures, mls_club_ids, under_rules
from footsim.world.overall_history import player_overalls
from footsim.world.squads import display_name
from footsim.world.transfers import Move, MoveRefused, complete_move, owner_contract, senior_squad

KEY = "re_entry"


@dataclass(frozen=True)
class Entrant:
    player_id: int
    club_id: int  # his last MLS club
    wage: int  # his last weekly wage (euro cents)
    mls_seasons: int


def rules(world: World) -> ReEntryDef:
    return world.defs.mls.re_entry


def _season(conn: Connection, season_id: int) -> tuple[date, date]:
    row = conn.execute(text("SELECT start_date, end_date FROM season WHERE id = :s"),
                       {"s": season_id}).one()
    return date.fromisoformat(str(row.start_date)), date.fromisoformat(str(row.end_date))


def stage_dates(conn: Connection, world: World, season_id: int) -> tuple[date, date]:
    """The two stages' days of a season's Re-Entry Draft (the year its season starts)."""
    start, _ = _season(conn, season_id)
    r = rules(world)
    days = []
    for md in (r.stage1, r.stage2):
        month, day = (int(x) for x in md.split("-"))
        when = date(start.year, month, day)
        days.append(when if when >= start else date(start.year + 1, month, day))
    return days[0], days[1]


def mls_seasons(conn: Connection, world: World, player_id: int) -> int:
    """His seasons on MLS rosters: those in the save, and those credited from before it (the
    world's data has no history): for a player on a roster in the save's first MLS season, a
    season a year from ``domestic_from_age`` if he was domestic there, else
    ``international_seasons``."""
    seasons = int(conn.execute(text("SELECT COUNT(DISTINCT season_id) FROM mls_roster "
                                    "WHERE player_id = :p"), {"p": player_id}).scalar_one())
    first = conn.execute(text("SELECT MIN(season_id) FROM mls_club_season")).scalar()
    row = conn.execute(text(
        "SELECT r.club_id, pe.birth_date, n.code, s.start_date FROM mls_roster r "
        "JOIN person pe ON pe.id = r.player_id LEFT JOIN nation n ON n.id = pe.nation_id "
        "JOIN season s ON s.id = r.season_id WHERE r.player_id = :p AND r.season_id = :s"),
        {"p": player_id, "s": first}).first()
    if row is None:
        return seasons
    credit = rules(world).start_service
    domestic = row.code in world.defs.mls.domestic_nations.get(
        _club_country(conn, world, int(row.club_id)), [])
    age = int(years_old(row.birth_date, date.fromisoformat(str(row.start_date))))
    before = (max(0, age - credit.domestic_from_age) if domestic
              else credit.international_seasons)
    return seasons + min(credit.max_seasons, before)


def find_pool(conn: Connection, world: World, meta: CareerMeta) -> list[Entrant]:
    """This season's entrants: MLS clubs' players whose contracts ran out at the rollover, of
    Re-Entry age and service but short of free agency, still without a club."""
    r = rules(world)
    old = meta.season_id - 1
    if old < 1:
        return []
    clubs = mls_club_ids(conn, world, old)
    stage1, _ = stage_dates(conn, world, meta.season_id)
    found = []
    for row in conn.execute(text(
            "SELECT t.player_id, t.from_club_id, pe.birth_date FROM transfer t "
            "JOIN person pe ON pe.id = t.player_id JOIN player pl ON pl.person_id = t.player_id "
            "WHERE t.kind = 'expired' AND t.season_id = :s AND pl.retired_on IS NULL "
            "ORDER BY t.player_id"), {"s": old}):
        pid, club = int(row.player_id), int(row.from_club_id)
        if club not in clubs or owner_contract(conn, pid) is not None:
            continue
        age = int(years_old(row.birth_date, stage1))
        seasons = mls_seasons(conn, world, pid)
        if age < r.min_age or seasons < r.min_mls_seasons:
            continue
        if age >= r.free_agency_min_age and seasons >= r.free_agency_min_seasons:
            continue  # a free agent under MLS's rules
        wage = conn.execute(text(
            "SELECT wage_weekly_cents FROM contract WHERE person_id = :p AND club_id = :c "
            "AND kind = 'player' ORDER BY end_date DESC, id DESC LIMIT 1"),
            {"p": pid, "c": club}).scalar()
        found.append(Entrant(pid, club, int(wage or 0), seasons))
    return found


def _all(conn: Connection) -> dict[str, Any]:
    stored: dict[str, Any] = read_key(conn, KEY, {})
    return stored


def season_state(conn: Connection, season_id: int) -> dict[str, Any] | None:
    """A season's Re-Entry Draft as kept: {pool: [...], lists: {"1": [...], "2": [...]},
    picks: [...], stages: [done]}, or None before it's drawn up."""
    found: dict[str, Any] | None = _all(conn).get(str(season_id))
    return found


def _save(conn: Connection, season_id: int, value: dict[str, Any]) -> None:
    stored = _all(conn)
    stored[str(season_id)] = value
    write_key(conn, KEY, stored)


def forget_lists(conn: Connection, season_id: int) -> None:
    """The user has changed clubs: the lists he made were his old club's."""
    found = _all(conn).get(str(season_id))
    if found is not None:
        found["lists"] = {"1": [], "2": []}
        _save(conn, season_id, found)


def _draw_up(conn: Connection, world: World, meta: CareerMeta) -> dict[str, Any]:
    """This season's pool, kept (once), with the user's lists and the selections to come."""
    found = season_state(conn, meta.season_id)
    if found is not None:
        return found
    pool = find_pool(conn, world, meta)
    value: dict[str, Any] = {
        "pool": [{"player_id": e.player_id, "club_id": e.club_id, "wage": e.wage,
                  "mls_seasons": e.mls_seasons} for e in pool],
        "lists": {"1": [], "2": []}, "picks": [], "stages": []}
    _save(conn, meta.season_id, value)
    return value


def blocked(conn: Connection, world: World, meta: CareerMeta, player_id: int) -> str | None:
    """Why an MLS club can't sign this player today outside the Re-Entry Draft, or None."""
    found = season_state(conn, meta.season_id)
    if found is None or 2 in found["stages"]:
        return None
    if not any(int(e["player_id"]) == player_id for e in found["pool"]):
        return None
    if any(int(p["player_id"]) == player_id for p in found["picks"]):
        return None  # selected: his rights are the club's (mls_rights)
    _, stage2 = stage_dates(conn, world, meta.season_id)
    return (f"He's in MLS's Re-Entry Draft: MLS clubs may select him there until Stage 2 "
            f"({stage2.day} {stage2.strftime('%B')}).")


def rights_holder(conn: Connection, player_id: int, season_id: int) -> int | None:
    holder = conn.execute(text(
        "SELECT club_id FROM mls_rights WHERE player_id = :p AND kind = 're_entry' "
        "AND until_season >= :s"), {"p": player_id, "s": season_id}).scalar()
    return int(holder) if holder is not None else None


def set_list(conn: Connection, meta: CareerMeta, stage: int, player_ids: list[int]) -> None:
    """The user's selections for a stage, best first (before that stage)."""
    found = season_state(conn, meta.season_id)
    if found is None:
        raise ValueError("This season's Re-Entry Draft hasn't been drawn up.")
    if stage not in (1, 2) or stage in found["stages"]:
        raise ValueError("That stage has been made.")
    pool = {int(e["player_id"]) for e in found["pool"]}
    if any(p not in pool for p in player_ids) or len(set(player_ids)) != len(player_ids):
        raise ValueError("List each player once, from this season's Re-Entry Draft.")
    found["lists"][str(stage)] = player_ids
    _save(conn, meta.season_id, found)


def stage_wage(world: World, stage: int, last_weekly: int) -> int:
    """What a selection pays a week: a share of his last wage, at least the senior minimum (he
    joins a senior roster place)."""
    r = rules(world)
    share = r.stage1_wage_share if stage == 1 else r.stage2_wage_share
    least = _weekly(figures(world).senior_minimum)
    return max(least, -(-round(last_weekly * share) // 100) * 100)


def _contract_end(conn: Connection, world: World, meta: CareerMeta) -> date:
    _, end = _season(conn, meta.season_id)
    return date(end.year + rules(world).contract_years - 1, end.month, end.day)


def _sign(conn: Connection, world: World, meta: CareerMeta, club_id: int, player_id: int,
          weekly: int, day: date) -> str | None:
    """Sign him for the club; the reason he can't be, or None."""
    try:
        complete_move(conn, world, meta, Move(player_id, club_id, 0, weekly,
                                              _contract_end(conn, world, meta),
                                              by_user=club_id == meta.user_club_id), day)
    except MoveRefused as refused:
        return str(refused)
    return None


def _ai_wants(conn: Connection, world: World, club_id: int, overall: dict[int, int],
              player_id: int, day: date) -> bool:
    """He'd be among the club's ``ai_squad_rank`` best (``overall``: its players' and the
    pool's)."""
    squad = senior_squad(conn, world, club_id, day)
    mine = sorted((overall.get(p, 0) for p in squad), reverse=True)
    rank = rules(world).ai_squad_rank
    bar = mine[rank - 1] if len(mine) >= rank else 0
    return overall.get(player_id, 0) > bar


def run_stage(conn: Connection, world: World, meta: CareerMeta, stage: int,
              day: date) -> list[str]:
    """One stage, made today (once). Returns the user's news."""
    found = _draw_up(conn, world, meta)
    if stage in found["stages"] or (stage == 2 and 1 not in found["stages"]):
        return []
    taken = {int(p["player_id"]) for p in found["picks"]}
    left = {int(e["player_id"]): e for e in found["pool"]
            if int(e["player_id"]) not in taken
            and owner_contract(conn, int(e["player_id"])) is None}
    order = [c for c in draft_order(conn, world, meta, meta.season_id)
             if under_rules(conn, c, meta.season_id)]
    squads = {c: senior_squad(conn, world, c, day) for c in order}
    overall = player_overalls(conn, world, sorted(
        set(left) | {p for ids in squads.values() for p in ids}))
    user = meta.user_club_id
    wanted = [int(p) for p in found["lists"][str(stage)]]
    done: set[int] = set()
    picks: list[dict[str, Any]] = []
    tried: dict[int, set[int]] = {}  # a club's selections that couldn't be signed
    while left and len(done) < len(order):
        for club in order:
            if club in done or not left:
                continue
            if club == user:
                candidates = [p for p in wanted if p in left]
            else:
                candidates = sorted(
                    (p for p in left if p not in tried.get(club, set())
                     and _ai_wants(conn, world, club, overall, p, day)),
                    key=lambda p: (-overall.get(p, 0), p))
            chosen = None
            for pid in candidates:
                weekly = stage_wage(world, stage, int(left[pid]["wage"]))
                record = {"stage": stage, "pick": len(found["picks"]) + 1, "club_id": club,
                          "player_id": pid, "signed": False}
                found["picks"].append(record)  # selected: the draft's block on him lifts
                _save(conn, meta.season_id, found)
                if stage == 1 or club != user:  # an AI club selects only whom it can sign
                    if _sign(conn, world, meta, club, pid, weekly, day) is not None:
                        found["picks"].remove(record)
                        _save(conn, meta.season_id, found)
                        tried.setdefault(club, set()).add(pid)
                        continue
                    record["signed"] = True
                if stage == 2:
                    conn.execute(text(
                        "INSERT OR REPLACE INTO mls_rights (player_id, club_id, kind, "
                        "season_id, until_season) VALUES (:p, :c, 're_entry', :s, :s)"),
                        {"p": pid, "c": club, "s": meta.season_id})
                _save(conn, meta.season_id, found)
                chosen = pid
                break
            if chosen is None:
                done.add(club)
                continue
            left.pop(chosen)
            picks.append(found["picks"][-1])
    found["stages"].append(stage)
    _save(conn, meta.season_id, found)
    return _news(conn, world, meta, stage, picks)


def _name(conn: Connection, player_id: int) -> str:
    who = conn.execute(text("SELECT first_name, last_name, known_as FROM person WHERE id = :p"),
                       {"p": player_id}).one()
    return display_name(who.first_name, who.last_name, who.known_as)


def _news(conn: Connection, world: World, meta: CareerMeta, stage: int,
          picks: list[dict[str, Any]]) -> list[str]:
    user = meta.user_club_id
    if user is None or user not in mls_club_ids(conn, world, meta.season_id):
        return []
    mine = [p for p in picks if p["club_id"] == user]
    line = f"MLS's Re-Entry Draft, Stage {stage}: {len(picks)} selected"
    if mine:
        line += "; yours: " + ", ".join(_name(conn, int(p["player_id"])) for p in mine)
    line += "."
    if stage == 2:
        line += (" Your Stage 2 selections' rights are yours this season: sign them from the "
                 "SuperDraft page." if mine else " Those left are free agents now.")
    return [line]


def sign_selection(conn: Connection, world: World, meta: CareerMeta, player_id: int,
                   day: date) -> None:
    """Sign one of the user's Stage 2 selections on the Stage 2 wage (MoveRefused if he can't
    be)."""
    found = season_state(conn, meta.season_id)
    user = meta.user_club_id
    pick = next((p for p in (found or {}).get("picks", []) if int(p["player_id"]) == player_id
                 and int(p["club_id"]) == user and not p["signed"]), None)
    if found is None or pick is None or user is None or rights_holder(
            conn, player_id, meta.season_id) != user:
        raise MoveRefused("He isn't one of your unsigned Re-Entry selections.")
    entry = next(e for e in found["pool"] if int(e["player_id"]) == player_id)
    refused = _sign(conn, world, meta, user, player_id,
                    stage_wage(world, 2, int(entry["wage"])), day)
    if refused is not None:
        raise MoveRefused(refused)
    pick["signed"] = True
    _save(conn, meta.season_id, found)


def re_entry_day(conn: Connection, world: World, meta: CareerMeta, day: date) -> list[str]:
    """The day's Re-Entry business: drawing it up on the season's first day (with news for an
    MLS user), and the two stages."""
    if meta.season_id < 2:
        return []
    start, _ = _season(conn, meta.season_id)
    stage1, stage2 = stage_dates(conn, world, meta.season_id)
    if not start <= day <= stage2:
        return []
    fresh = season_state(conn, meta.season_id) is None
    found = _draw_up(conn, world, meta)
    news: list[str] = []
    user = meta.user_club_id
    if fresh and user is not None and user in mls_club_ids(conn, world, meta.season_id):
        mine = sum(1 for e in found["pool"] if int(e["club_id"]) == user)
        news.append(
            f"MLS's Re-Entry Draft: {len(found['pool'])} out-of-contract players are in it"
            + (f", {mine} of them yours" if mine else "")
            + f". Stage 1 is on {stage1.day} {stage1.strftime('%B')}, Stage 2 on {stage2.day} "
            f"{stage2.strftime('%B')}: pick whom to select on the SuperDraft page.")
    if day == stage1:
        news += run_stage(conn, world, meta, 1, day)
    if day == stage2:
        news += run_stage(conn, world, meta, 2, day)
    return news

