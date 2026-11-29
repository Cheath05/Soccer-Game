"""MLS's SuperDraft for the Draft page (W9a B5; world/draft.py): the draft's day and order, the
prospects as the user's scouts see them, the user's own ranking, the picks once made, and
signing an unsigned pick."""

from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import Connection, text

from footsim.api.routes import Session, _not_simulating
from footsim.api.schemas import ClubRef
from footsim.scouting.estimates import RATING_MAX
from footsim.world import draft, draft_trades, re_entry
from footsim.world.college import draft_pool
from footsim.world.context import World, get_world
from footsim.world.meta import CareerMeta, read_meta
from footsim.world.mls import mls_club_ids
from footsim.world.mls import money_for as mls_money
from footsim.world.squads import display_name
from footsim.world.transfers import MoveRefused

router = APIRouter(prefix="/api/draft")
BAND = 5  # the scouts' potential is shown as a band this wide


def potential_band(seen: float, overall: int) -> tuple[int, int]:
    """The ``BAND``-wide band the scouts' ``seen`` potential falls in, never below the
    prospect's ``overall`` nor above the top of the rating scale."""
    low = int(seen // BAND * BAND)
    return (min(RATING_MAX, max(low, overall)), min(RATING_MAX, max(low + BAND, overall)))


class ProspectOut(BaseModel):
    player_id: int
    name: str
    college: ClubRef
    class_year: str
    age: int
    position: str
    overall: int
    potential_low: int  # as the user's scouts see it: a band
    potential_high: int
    ga: bool  # Generation adidas
    board_rank: int | None  # where the user ranked him


class PickOut(BaseModel):
    pick: int
    round: int
    club: ClubRef
    player_id: int | None
    name: str | None
    position: str | None
    college: str | None
    signed: bool
    mine: bool
    via: ClubRef | None = None  # a traded pick: the club whose place in the order it is


class DraftOut(BaseModel):
    season: str
    date: str  # the draft's day
    made: bool  # the draft has been made
    in_mls: bool  # the user's club is an MLS club (has picks)
    rounds: int
    picks: list[PickOut]  # every pick (to come, or made)
    prospects: list[ProspectOut]  # still in the pool, best first by the scouts' view
    board: list[int]  # the user's ranking, best first


class BoardIn(BaseModel):
    player_ids: list[int]


def _names(conn: Connection) -> dict[int, str]:
    return {int(r.id): str(r.name) for r in conn.execute(text("SELECT id, name FROM club"))}


def _draft(conn: Connection, world: World, meta: CareerMeta) -> DraftOut:
    season_id = meta.season_id
    names = _names(conn)
    user = meta.user_club_id
    when = draft.draft_date(world, conn, season_id)
    made = draft.picks(conn, world, meta, season_id)
    taken = {p.player_id for p in made if p.player_id is not None}
    people = {}
    if taken:
        people = {int(r.player_id): r for r in conn.execute(text(
            "SELECT d.player_id, d.signed, p.first_name, p.last_name, p.known_as, "
            "(SELECT position FROM player_position pp WHERE pp.player_id = p.id "
            " ORDER BY familiarity DESC LIMIT 1) AS position, c.name AS college "
            "FROM draft_pick d JOIN person p ON p.id = d.player_id "
            "LEFT JOIN college_player cp ON cp.player_id = p.id "
            "LEFT JOIN club c ON c.id = cp.club_id WHERE d.season_id = :s"),
            {"s": season_id})}
    picks = []
    for p in made:
        r = people.get(p.player_id) if p.player_id is not None else None
        picks.append(PickOut(
            pick=p.pick, round=p.round, club=ClubRef(id=p.club_id, name=names[p.club_id]),
            player_id=p.player_id,
            name=display_name(r.first_name, r.last_name, r.known_as) if r else None,
            position=r.position if r else None, college=r.college if r else None,
            signed=bool(r.signed) if r else False, mine=p.club_id == user,
            via=ClubRef(id=p.via, name=names[p.via]) if p.via is not None else None))
    ranked = draft.board(conn, season_id, user) if user is not None else []
    rank_of = {pid: k for k, pid in enumerate(ranked, start=1)}
    sd = draft.rules(world).scouting_sd
    prospects = []
    for pr in draft_pool(conn, world, meta, season_id):
        seen = draft.scouted_potential(meta, season_id, user or 0, pr, sd)
        low, high = potential_band(seen, pr.overall)
        prospects.append(ProspectOut(
            player_id=pr.player_id, name=pr.name,
            college=ClubRef(id=pr.college_id, name=pr.college), class_year=pr.class_year,
            age=pr.age, position=pr.position, overall=pr.overall,
            potential_low=low, potential_high=high,
            ga=pr.ga, board_rank=rank_of.get(pr.player_id)))
    prospects.sort(key=lambda x: (-(x.overall + x.potential_low), x.player_id))
    label = str(conn.execute(text("SELECT label FROM season WHERE id = :s"),
                             {"s": season_id}).scalar_one())
    return DraftOut(
        season=label, date=when.isoformat(), made=bool(taken),
        in_mls=user is not None and user in mls_club_ids(conn, world, season_id),
        rounds=draft.rules(world).rounds, picks=picks, prospects=prospects,
        board=[pid for pid in ranked if pid in {x.player_id for x in prospects}])


@router.get("")
def get_draft(session: Session) -> DraftOut:
    """This season's SuperDraft: the order, the prospects (before) or the picks (after)."""
    world = get_world()
    if world.defs.mls.league not in world.defs.leagues:
        raise HTTPException(404, "The game has no MLS.")
    with session.read() as conn:
        return _draft(conn, world, read_meta(conn))


@router.put("/board")
def put_board(body: BoardIn, session: Session) -> DraftOut:
    """The user's ranking of the prospects, best first (the draft takes the best still there)."""
    _not_simulating(session)
    world = get_world()
    with session.write() as conn:
        meta = read_meta(conn)
        if meta.user_club_id is None:
            raise HTTPException(404, "Watching only: there's no club of your own.")
        try:
            draft.set_board(conn, world, meta, meta.user_club_id, body.player_ids)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        result = _draft(conn, world, meta)
    session.autosave()
    return result


@router.post("/sign/{player_id}")
def sign(player_id: int, session: Session) -> DraftOut:
    """Sign one of the user's unsigned picks while the club holds his rights."""
    _not_simulating(session)
    world = get_world()
    with session.write() as conn:
        meta = read_meta(conn)
        day: date = meta.current_date
        try:
            draft.sign_pick(conn, world, meta, player_id, day)
        except MoveRefused as exc:
            raise HTTPException(409, str(exc)) from exc
        result = _draft(conn, world, meta)
    session.autosave()
    return result


# --- history (22 Nov) ----------------------------------------------------------------------


class HistoryPickOut(BaseModel):
    season: str  # the draft's season ("2026-27": the January 2027 draft)
    pick: int
    round: int
    mls_club: ClubRef  # who picked him
    player_id: int
    name: str
    position: str  # his best now
    college: ClubRef | None  # the program he was drafted from
    alumnus: bool  # one of the user's program's
    ga: bool  # an underclassman who declared early (Generation adidas)
    signed: bool  # signed by the club that picked him
    age: int
    overall: int  # now
    value_eur: int  # his market value now, in the career's currency
    now: str  # with_club | free_agent | retired
    club: ClubRef | None  # where he plays now
    pro_apps: int  # appearances since, outside college soccer
    pro_goals: int
    pro_assists: int


@router.get("/history")
def draft_history(session: Session) -> list[HistoryPickOut]:
    """Every SuperDraft made in the career, pick by pick, the latest first: where each pick came
    from (the user's alumni marked) and how he has done since."""
    import numpy as np

    from footsim.domain.attributes import ATTRIBUTES
    from footsim.importers.generate import age_on
    from footsim.transfers.valuation import value_eur, years_old
    from footsim.world.college.common import ALL_TYPE, LOWER_TYPE
    from footsim.world.money import quote

    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        rows = conn.execute(text(
            "SELECT d.season_id, d.pick, d.round, d.club_id AS mls, d.player_id, d.signed, "
            "s.label, cp.club_id AS college, cp.ga, p.first_name, p.last_name, p.known_as, "
            "p.birth_date, pl.retired_on, pl.reputation AS player_reputation, pl.value_premium, "
            "(SELECT c.club_id FROM contract c WHERE c.person_id = d.player_id AND c.is_active = 1 "
            " AND c.kind != 'staff' ORDER BY c.kind = 'loan' LIMIT 1) AS now_club, "
            "(SELECT position FROM player_position pp WHERE pp.player_id = d.player_id "
            " ORDER BY familiarity DESC, position LIMIT 1) AS position "
            "FROM draft_pick d JOIN season s ON s.id = d.season_id "
            "JOIN person p ON p.id = d.player_id JOIN player pl ON pl.person_id = d.player_id "
            "LEFT JOIN college_player cp ON cp.player_id = d.player_id "
            "ORDER BY d.season_id DESC, d.pick")).all()
        if not rows:
            return []
        ids = [int(r.player_id) for r in rows]
        marks = ",".join(str(i) for i in ids)
        attrs = {int(r.player_id): r for r in conn.execute(text(
            f"SELECT * FROM player_attr WHERE player_id IN ({marks})"))}
        names = {int(r.id): str(r.name) for r in conn.execute(text("SELECT id, name FROM club"))}
        reputation = {int(r.id): r.reputation for r in conn.execute(text(
            "SELECT id, reputation FROM club"))}
        stats = {int(r.player_id): r for r in conn.execute(text(
            f"SELECT pm.player_id, COUNT(*) AS apps, SUM(pm.goals) AS goals, "
            f"SUM(pm.assists) AS assists FROM player_match pm JOIN fixture f "
            f"ON f.id = pm.fixture_id JOIN competition c ON c.id = f.competition_id "
            f"WHERE pm.player_id IN ({marks}) AND c.type NOT IN ('college', :lower, :all) "
            f"GROUP BY pm.player_id"), {"lower": LOWER_TYPE, "all": ALL_TYPE})}
        known = [i for i in ids if i in attrs]
        groups = world.model.group_overalls(np.array(
            [[getattr(attrs[i], a) for a in ATTRIBUTES] for i in known], dtype=float))
        overall_of = {}
        for k, pid in enumerate(known):
            pos = next(str(r.position or "CM") for r in rows if int(r.player_id) == pid)
            spec = world.defs.positions.get(pos) or world.defs.positions["CM"]
            overall_of[pid] = round(float(groups[spec.group][k]))
        today = meta.current_date
        out = []
        for r in rows:
            pid = int(r.player_id)
            position = str(r.position or "CM")
            overall = overall_of.get(pid, 0)
            club_id = int(r.now_club) if r.now_club is not None else None
            rep = reputation.get(club_id) if club_id is not None else None
            value = 0 if r.retired_on else value_eur(
                world.defs.valuation, overall, years_old(r.birth_date, today), position == "GK",
                rep if rep is not None else r.player_reputation, r.value_premium or 0.0)
            st = stats.get(pid)
            college = int(r.college) if r.college is not None else None
            out.append(HistoryPickOut(
                season=str(r.label), pick=int(r.pick), round=int(r.round),
                mls_club=ClubRef(id=int(r.mls), name=names[int(r.mls)]), player_id=pid,
                name=display_name(r.first_name, r.last_name, r.known_as), position=position,
                college=ClubRef(id=college, name=names[college]) if college else None,
                alumnus=college is not None and college == meta.user_club_id,
                ga=bool(r.ga), signed=bool(r.signed),
                age=age_on(date.fromisoformat(r.birth_date), today), overall=overall,
                value_eur=quote(value, world, meta.currency),
                now="retired" if r.retired_on else "with_club" if club_id else "free_agent",
                club=ClubRef(id=club_id, name=names[club_id]) if club_id and not r.retired_on
                else None,
                pro_apps=int(st.apps) if st else 0, pro_goals=int(st.goals or 0) if st else 0,
                pro_assists=int(st.assists or 0) if st else 0))
        return out


# --- trading picks (world/draft_trades.py) ---------------------------------------------------


class PickAssetOut(BaseModel):
    season_id: int
    round: int
    original_club: ClubRef  # whose place in the order it is
    label: str  # "2026-27 round 1 (Atlanta United's)"
    value_eur: int  # its worth in GAM, as the clubs see it


class TradePlayerOut(BaseModel):
    id: int
    name: str
    position: str
    age: int
    overall: int
    value_eur: int
    wage_eur: int  # a year
    tradeable: bool  # an AI club won't trade its best players


class TradeClubOut(BaseModel):
    club: ClubRef
    picks: list[PickAssetOut]
    gam_eur: int  # GAM it may trade
    players: list[TradePlayerOut]


class TradeLogOut(BaseModel):
    date: str
    a: ClubRef
    b: ClubRef
    a_gives: str
    b_gives: str
    yours: bool


class TradesOut(BaseModel):
    in_mls: bool
    seasons: list[int]  # the drafts whose picks can be traded now
    mine: TradeClubOut | None
    partner: TradeClubOut | None  # the club asked for (?club_id=)
    clubs: list[ClubRef]  # the other MLS clubs
    log: list[TradeLogOut]  # this season's pick trades, the latest first


class SideIn(BaseModel):
    picks: list[tuple[int, int, int]] = []  # (season_id, round, original club id)
    gam_eur: int = 0
    player_id: int | None = None


class TradeIn(BaseModel):
    club_id: int
    give: SideIn
    get: SideIn


class VerdictOut(BaseModel):
    accepted: bool
    message: str  # why not, or the trade's news


def _side(raw: SideIn) -> draft_trades.Side:
    return draft_trades.Side([draft_trades.PickRef(s, r, c) for s, r, c in raw.picks],
                             raw.gam_eur * 100, raw.player_id)


def _assets(conn: Connection, world: World, meta: CareerMeta, value: draft_trades.Valuer,
            club_id: int, names: dict[int, str]) -> TradeClubOut:
    from footsim.importers.generate import age_on
    from footsim.world.overall_history import player_overalls
    from footsim.world.transfers import senior_squad

    picks = []
    for ref in draft_trades.owned_picks(conn, world, meta, club_id):
        label = draft_trades.pick_label(conn, ref, club_id)
        picks.append(PickAssetOut(
            season_id=ref.season_id, round=ref.round,
            original_club=ClubRef(id=ref.original_club_id, name=names[ref.original_club_id]),
            label=label[0].upper() + label[1:], value_eur=value.pick(ref) // 100))
    day = meta.current_date
    ids = senior_squad(conn, world, club_id, day)
    overall = player_overalls(conn, world, ids)
    value.prime(ids)
    keep = (set() if club_id == meta.user_club_id
            else draft_trades.protected(conn, world, club_id, day))
    players = []
    for r in conn.execute(text(
            "SELECT p.id, p.first_name, p.last_name, p.known_as, p.birth_date, "
            "k.wage_weekly_cents, (SELECT position FROM player_position pp "
            "WHERE pp.player_id = p.id ORDER BY familiarity DESC LIMIT 1) AS position "
            "FROM person p JOIN contract k ON k.person_id = p.id AND k.club_id = :c "
            "AND k.is_active = 1 AND k.kind = 'player' ORDER BY p.id"), {"c": club_id}):
        pid = int(r.id)
        if pid not in overall:
            continue
        players.append(TradePlayerOut(
            id=pid, name=display_name(r.first_name, r.last_name, r.known_as),
            position=str(r.position or "CM"), age=age_on(date.fromisoformat(r.birth_date), day),
            overall=overall[pid], value_eur=value.player(pid) // 100,
            wage_eur=int(r.wage_weekly_cents) * draft.WEEKS // 100, tradeable=pid not in keep))
    players.sort(key=lambda p: (-p.overall, p.id))
    return TradeClubOut(club=ClubRef(id=club_id, name=names[club_id]), picks=picks,
                        gam_eur=draft_trades.gam_available(conn, club_id, meta.season_id) // 100,
                        players=players)


def _trades(conn: Connection, world: World, meta: CareerMeta, club_id: int | None) -> TradesOut:
    names = _names(conn)
    user = meta.user_club_id
    clubs = mls_club_ids(conn, world, meta.season_id)
    in_mls = user is not None and user in clubs
    value = draft_trades.Valuer(conn, world, meta, meta.current_date)
    log = []
    for e in draft_trades.trade_log(conn, meta.season_id):
        a, b = int(e["a"]), int(e["b"])
        log.append(TradeLogOut(
            date=str(e["date"]), a=ClubRef(id=a, name=names[a]), b=ClubRef(id=b, name=names[b]),
            a_gives=draft_trades.describe(conn, world, meta,
                                          draft_trades.side_from_json(e["a_gives"]), a),
            b_gives=draft_trades.describe(conn, world, meta,
                                          draft_trades.side_from_json(e["b_gives"]), b),
            yours=user in (a, b)))
    partner = None
    if club_id is not None and club_id in clubs and club_id != user:
        partner = _assets(conn, world, meta, value, club_id, names)
    return TradesOut(
        in_mls=in_mls, seasons=draft_trades.tradeable_seasons(conn, world, meta),
        mine=_assets(conn, world, meta, value, user, names) if in_mls and user else None,
        partner=partner,
        clubs=sorted((ClubRef(id=c, name=names[c]) for c in clubs if c != user),
                     key=lambda c: c.name),
        log=log)


@router.get("/trades")
def get_trades(session: Session, club_id: int | None = None) -> TradesOut:
    """The picks the user's club can trade, another MLS club's picks, GAM and players
    (``club_id``), and this season's pick trades."""
    world = get_world()
    with session.read() as conn:
        return _trades(conn, world, read_meta(conn), club_id)


@router.post("/trades/evaluate")
def evaluate_trade(body: TradeIn, session: Session) -> VerdictOut:
    """Whether the other club would take the trade (nothing is made)."""
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        if meta.user_club_id is None:
            raise HTTPException(404, "Watching only: there's no club of your own.")
        give, get = _side(body.give), _side(body.get)
        day = meta.current_date
        try:
            draft_trades.check(conn, world, meta, meta.user_club_id, body.club_id, give, get,
                               day, by_user=True)
            takes, short = draft_trades.verdict(conn, world, meta, body.club_id, give, get, day)
        except draft_trades.TradeRefused as exc:
            return VerdictOut(accepted=False, message=str(exc))
        if takes:
            return VerdictOut(accepted=True, message="They would take it.")
        money = mls_money(world, meta)
        return VerdictOut(accepted=False, message=f"They'd want about {money(short)} more.")


@router.post("/trades")
def make_trade(body: TradeIn, session: Session) -> VerdictOut:
    """Propose the trade: made if the other club takes it."""
    _not_simulating(session)
    world = get_world()
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            news = draft_trades.propose(conn, world, meta, body.club_id, _side(body.give),
                                        _side(body.get), meta.current_date)
        except draft_trades.TradeRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    session.autosave()
    return VerdictOut(accepted=True, message=news)


# --- the Re-Entry Draft (world/re_entry.py) ----------------------------------------------------


class ReEntryPlayerOut(BaseModel):
    player_id: int
    name: str
    age: int
    position: str
    overall: int
    last_club: ClubRef
    mls_seasons: int
    last_wage_eur: int  # a year
    stage1_wage_eur: int  # what a Stage 1 selection pays (a year)
    stage2_wage_eur: int  # what a Stage 2 club offers (a year)
    selected_by: ClubRef | None
    mine: bool  # selected by the user's club
    stage: int | None  # the stage he was selected in
    signed: bool
    now: ClubRef | None  # where he plays now (gone elsewhere, or signed)
    list1: int | None  # his place on the user's Stage 1 list
    list2: int | None


class ReEntryOut(BaseModel):
    season: str
    drawn_up: bool  # this season's Re-Entry Draft has its pool (from the rollover on)
    stage1: str
    stage2: str
    stages_done: list[int]
    in_mls: bool
    rules: str  # who goes into it
    players: list[ReEntryPlayerOut]
    lists: dict[str, list[int]]


class ListIn(BaseModel):
    stage: int
    player_ids: list[int]


def _re_entry(conn: Connection, world: World, meta: CareerMeta) -> ReEntryOut:
    from footsim.importers.generate import age_on
    from footsim.world.overall_history import player_overalls
    from footsim.world.transfers import owner_contract

    r = world.defs.mls.re_entry
    names = _names(conn)
    stage1, stage2 = re_entry.stage_dates(conn, world, meta.season_id)
    found = re_entry.season_state(conn, meta.season_id)
    label = str(conn.execute(text("SELECT label FROM season WHERE id = :s"),
                             {"s": meta.season_id}).scalar_one())
    user = meta.user_club_id
    rules_text = (f"Out-of-contract MLS players at least {r.min_age} with {r.min_mls_seasons} "
                  f"seasons on MLS rosters; those {r.free_agency_min_age} or older with "
                  f"{r.free_agency_min_seasons} seasons are free agents instead.")
    out = ReEntryOut(season=label, drawn_up=found is not None, stage1=stage1.isoformat(),
                     stage2=stage2.isoformat(), stages_done=list(found["stages"]) if found else [],
                     in_mls=user is not None and user in mls_club_ids(conn, world,
                                                                       meta.season_id),
                     rules=rules_text, players=[],
                     lists=dict(found["lists"]) if found else {"1": [], "2": []})
    if found is None:
        return out
    pool = found["pool"]
    ids = [int(e["player_id"]) for e in pool]
    overall = player_overalls(conn, world, ids)
    picked = {int(p["player_id"]): p for p in found["picks"]}
    rank = {s: {pid: k for k, pid in enumerate(found["lists"][s], start=1)} for s in ("1", "2")}
    for e in pool:
        pid = int(e["player_id"])
        who = conn.execute(text(
            "SELECT p.first_name, p.last_name, p.known_as, p.birth_date, (SELECT position "
            "FROM player_position pp WHERE pp.player_id = p.id ORDER BY familiarity DESC "
            "LIMIT 1) AS position FROM person p WHERE p.id = :p"), {"p": pid}).one()
        pick = picked.get(pid)
        contract = owner_contract(conn, pid)
        now = int(contract.club_id) if contract is not None else None
        by = int(pick["club_id"]) if pick else None
        weekly = int(e["wage"])
        out.players.append(ReEntryPlayerOut(
            player_id=pid, name=display_name(who.first_name, who.last_name, who.known_as),
            age=age_on(date.fromisoformat(who.birth_date), stage1),
            position=str(who.position or "CM"), overall=overall.get(pid, 0),
            last_club=ClubRef(id=int(e["club_id"]), name=names[int(e["club_id"])]),
            mls_seasons=int(e["mls_seasons"]), last_wage_eur=weekly * draft.WEEKS // 100,
            stage1_wage_eur=re_entry.stage_wage(world, 1, weekly) * draft.WEEKS // 100,
            stage2_wage_eur=re_entry.stage_wage(world, 2, weekly) * draft.WEEKS // 100,
            selected_by=ClubRef(id=by, name=names[by]) if by is not None else None,
            mine=by is not None and by == user, stage=int(pick["stage"]) if pick else None,
            signed=pick is not None and (bool(pick["signed"]) or now == by),
            now=ClubRef(id=now, name=names[now]) if now is not None else None,
            list1=rank["1"].get(pid), list2=rank["2"].get(pid)))
    out.players.sort(key=lambda p: (-p.overall, p.player_id))
    return out


@router.get("/re-entry")
def get_re_entry(session: Session) -> ReEntryOut:
    """This season's Re-Entry Draft: its days, the players in it, the selections, the user's
    lists."""
    world = get_world()
    if world.defs.mls.league not in world.defs.leagues:
        raise HTTPException(404, "The game has no MLS.")
    with session.read() as conn:
        return _re_entry(conn, world, read_meta(conn))


@router.put("/re-entry/list")
def put_re_entry_list(body: ListIn, session: Session) -> ReEntryOut:
    """The user's selections for a stage, best first."""
    _not_simulating(session)
    world = get_world()
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            re_entry.set_list(conn, meta, body.stage, body.player_ids)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        result = _re_entry(conn, world, meta)
    session.autosave()
    return result


@router.post("/re-entry/sign/{player_id}")
def sign_re_entry(player_id: int, session: Session) -> ReEntryOut:
    """Sign one of the user's Stage 2 selections on the Stage 2 offer."""
    _not_simulating(session)
    world = get_world()
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            re_entry.sign_selection(conn, world, meta, player_id, meta.current_date)
        except MoveRefused as exc:
            raise HTTPException(409, str(exc)) from exc
        result = _re_entry(conn, world, meta)
    session.autosave()
    return result
