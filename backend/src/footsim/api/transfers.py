"""The user's transfer market (W4-6): searching for players, a player's terms, offers answered
at once, transfer-listing, AI clubs' bids for the user's players, and the history. Thin: the
rules are world/market.py's and world/transfers.py's, the same as every AI club's."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import Connection, text

from footsim.api.market_view import market_view
from footsim.api.queries import players_named
from footsim.api.routes import Session, _not_simulating
from footsim.api.schemas import ClubRef
from footsim.world.clauses import Clauses, live_clauses_sql
from footsim.world.context import World, get_world
from footsim.world.loans import LENGTH_NAMES
from footsim.world.market import (
    FREE,
    OfferResult,
    SaleClauses,
    _Market,
    answer_bid,
    loan_options,
    make_loan_offer,
    make_offer,
    player_terms,
    quote_bid_clauses,
    season_calendar_end,
    use_buy_back,
)
from footsim.world.meta import CareerMeta, read_key, read_meta, write_key
from footsim.world.money import quote
from footsim.world.renewals import RenewalRefused, expiring_for_user, renew
from footsim.world.squads import display_name
from footsim.world.transfers import MoveRefused, owner_contract

router = APIRouter(prefix="/api/transfers")
SEARCH_LIMIT = 60
SHORTLIST = "shortlist"  # game_meta: the players the user keeps an eye on, in the order added
SHORTLIST_LIMIT = 60


class MarketPlayerOut(BaseModel):
    id: int
    name: str
    age: int
    position: str  # his position group
    overall: int
    club: ClubRef | None  # None: a free agent
    league: str | None
    value_eur: int
    contract_end: str | None
    listed: bool
    shortlisted: bool = False


class TalksOut(BaseModel):
    """Where your haggling over him stands this window."""

    their_price_eur: int
    your_last_bid_eur: int
    rounds_used: int
    rounds_left: int
    final: bool
    ended: bool


class ClausesOut(BaseModel):
    """Clauses in a sale: a sell-on percentage (0: none) and a buy-back (``buy_back_until``
    None: none)."""

    sell_on_percent: int = 0
    buy_back_eur: int = 0
    buy_back_until: str | None = None


def _clauses_out(c: Clauses) -> ClausesOut:
    return ClausesOut(sell_on_percent=c.sell_on_percent, buy_back_eur=c.buy_back_fee_cents // 100,
                      buy_back_until=c.buy_back_until.isoformat() if c.buy_back_until else None)


class LoanOptionOut(BaseModel):
    """One length a loan could run: ``half`` | ``season`` | ``two_seasons``."""

    length: str
    label: str
    end: str
    allowed: bool  # it ends by his contract's end


def _loan_options_out(options: list[tuple[str, date, bool]]) -> list[LoanOptionOut]:
    return [LoanOptionOut(length=name, label=LENGTH_NAMES[name], end=end.isoformat(),
                          allowed=fits) for name, end, fits in options]


class TermsOut(BaseModel):
    player_id: int
    value_eur: int
    wage_eur: int  # what he'd ask of your club, a week
    years: int
    listed: bool
    free_agent: bool
    window_open: bool
    budget_eur: int  # your budget left (a signing costs the fee and wages to June)
    weeks_left: float  # weeks of wages a signing costs this season
    max_rounds: int
    talks: TalksOut | None
    clauses: ClausesOut  # what his club writes into a sale to you (its price allows for them)


class OfferIn(BaseModel):
    player_id: int
    fee_eur: int = Field(ge=0)
    wage_eur: int | None = Field(default=None, ge=0)
    years: int | None = Field(default=None, ge=1, le=5)


class OfferOut(BaseModel):
    status: str  # accepted | countered | rejected | refused
    message: str
    fee_eur: int  # countered or rejected by the club: its price now
    wage_eur: int
    years: int
    final: bool = False  # the club's last word: another refusal ends talks for the window
    rounds_left: int = 0
    ended: bool = False  # talks are over for this window


class BidOut(BaseModel):
    """An AI club's bid for one of the user's players (``kind`` transfer), or its request to
    borrow him (``loan``: ``wage_eur`` is the share it pays, ``loan_end`` the end it asks for,
    ``loan_options`` the lengths the user may lend him for instead)."""

    id: int
    kind: str
    player: ClubRef  # id and name of the player
    bidder: ClubRef
    fee_eur: int
    wage_eur: int
    years: int
    expires: str
    loan_end: str | None = None
    loan_options: list[LoanOptionOut] = []


class SaleClausesIn(BaseModel):
    """Clauses the user writes into a sale: a sell-on percentage, and a buy-back fee lasting
    ``buy_back_years`` seasons (0: none)."""

    sell_on_percent: int = Field(default=0, ge=0, le=100)
    buy_back_eur: int = Field(default=0, ge=0)
    buy_back_years: int = Field(default=0, ge=0, le=10)

    def sale(self) -> SaleClauses:
        return SaleClauses(self.sell_on_percent, self.buy_back_eur, self.buy_back_years)


class AnswerIn(SaleClausesIn):
    action: str  # accept | reject | counter
    fee_eur: int | None = Field(default=None, ge=0)
    loan_length: Literal["half", "season", "two_seasons"] | None = None  # a loan's length


class QuoteIn(SaleClausesIn):
    fee_eur: int | None = Field(default=None, ge=0)  # a counter's fee; None: their bid


class QuoteOut(BaseModel):
    fee_eur: int  # what they'd pay with these clauses (accepting their bid), or the counter
    discount: float  # the share the clauses take off
    too_much: bool  # they'd walk away from that many strings
    problem: str | None  # why these clauses can't go in


class HistoryOut(BaseModel):
    date: str
    player: ClubRef
    from_club: ClubRef | None
    to_club: ClubRef | None
    kind: str
    fee_eur: int
    yours: bool


def _offer_out(result: OfferResult) -> OfferOut:
    return OfferOut(status=result.status, message=result.message, fee_eur=result.fee_eur,
                    wage_eur=result.wage_eur, years=result.years, final=result.final,
                    rounds_left=result.rounds_left, ended=result.ended)


def _leagues(conn: Connection, meta: CareerMeta) -> dict[int, tuple[str, str]]:
    """Every club's league this season: its key and name."""
    return {int(r.club_id): (str(r.key), str(r.name)) for r in conn.execute(text(
        "SELECT m.club_id, c.key, c.name FROM club_league_membership m JOIN competition c "
        "ON c.id = m.competition_id WHERE m.season_id = :s"), {"s": meta.season_id})}


def _market_players(conn: Connection, world: World, meta: CareerMeta, market: _Market,
                    rows: list[int], leagues: dict[int, tuple[str, str]]
                    ) -> list[MarketPlayerOut]:
    """The market's players in ``rows``, in that order, as the lists show them."""
    p = market.players
    ids = [int(p.ids[k]) for k in rows]
    if not ids:
        return []
    marks = ", ".join(str(i) for i in ids)
    info = {r.id: r for r in conn.execute(text(
        f"SELECT pe.id, pe.first_name, pe.last_name, pe.known_as, k.end_date, c.name AS club "
        f"FROM person pe LEFT JOIN contract k ON k.person_id = pe.id AND k.is_active = 1 "
        f"AND k.kind != 'loan' LEFT JOIN club c ON c.id = k.club_id WHERE pe.id IN ({marks})"
    ))}
    starred = set(read_key(conn, SHORTLIST, []))
    result = []
    for k, player_id in zip(rows, ids, strict=True):
        r = info[player_id]
        owner = int(market.owner[k])
        league = leagues.get(owner)
        result.append(MarketPlayerOut(
            id=player_id, name=display_name(r.first_name, r.last_name, r.known_as),
            age=int(market.age[k]), position=str(p.primary[k]), overall=int(p.overall[k]),
            club=ClubRef(id=owner, name=r.club) if owner != FREE else None,
            league=league[1] if league else None,
            value_eur=quote(float(market.value[k]), world, meta.currency),
            contract_end=r.end_date, listed=bool(market.listed[k]),
            shortlisted=player_id in starred))
    return result


@router.get("/search")
def search(session: Session, position: str | None = None, min_overall: int = 0,
           max_overall: int = 99, max_age: int = 45, max_value_eur: int | None = None,
           league: str | None = None, free_agents: bool = False, listed_only: bool = False,
           name: Annotated[str | None, Query(max_length=40)] = None) -> list[MarketPlayerOut]:
    """Players anywhere but the user's club, best first: by position group, overall, age,
    value, league; free agents or listed players only; or by name."""
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        market = market_view(session, conn, world, meta)
        p = market.players
        leagues = _leagues(conn, meta)
        rows = []
        for k in range(len(p.ids)):
            owner = int(market.owner[k])
            if owner == meta.user_club_id or (free_agents and owner != FREE):
                continue
            if listed_only and not market.listed[k]:
                continue
            if position and str(p.primary[k]) != position:
                continue
            if not (min_overall <= p.overall[k] <= max_overall) or market.age[k] > max_age:
                continue
            if max_value_eur is not None and market.value[k] > max_value_eur:
                continue
            if league and leagues.get(owner, ("", ""))[0] != league:
                continue
            rows.append(k)
        if name:
            people = {pid for pid, _ in players_named(conn, name)}
            rows = [k for k in rows if int(p.ids[k]) in people]
        rows.sort(key=lambda k: (-p.overall[k], market.age[k], int(p.ids[k])))
        return _market_players(conn, world, meta, market, rows[:SEARCH_LIMIT], leagues)


class ShortlistIn(BaseModel):
    shortlisted: bool


@router.get("/shortlist")
def shortlist(session: Session) -> list[MarketPlayerOut]:
    """The players the user keeps an eye on, the last added first. One who has joined the
    user's club or retired isn't shown."""
    world = get_world()
    with session.read() as conn:
        ids = read_key(conn, SHORTLIST, [])
        if not ids:
            return []
        meta = read_meta(conn)
        market = market_view(session, conn, world, meta)
        rows = [k for k in (market.players.index.get(int(i)) for i in reversed(ids))
                if k is not None and int(market.owner[k]) != meta.user_club_id]
        return _market_players(conn, world, meta, market, rows, _leagues(conn, meta))


@router.put("/shortlist/{player_id}")
def set_shortlisted(player_id: int, body: ShortlistIn, session: Session) -> ShortlistIn:
    """Put a player on the user's shortlist, or take him off."""
    _not_simulating(session)
    with session.write() as conn:
        if conn.execute(text("SELECT 1 FROM player WHERE person_id = :p"),
                        {"p": player_id}).first() is None:
            raise HTTPException(404, "no such player")
        ids = [int(i) for i in read_key(conn, SHORTLIST, []) if int(i) != player_id]
        if body.shortlisted:
            if len(ids) >= SHORTLIST_LIMIT:
                raise HTTPException(400, f"Your shortlist is full ({SHORTLIST_LIMIT} players): "
                                    "take somebody off it first.")
            ids.append(player_id)
        write_key(conn, SHORTLIST, ids)
    session.autosave()
    return body


@router.get("/terms/{player_id}")
def terms(player_id: int, session: Session) -> TermsOut:
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        try:
            t = player_terms(conn, world, meta, meta.current_date, player_id,
                             market_view(session, conn, world, meta))
        except MoveRefused as exc:
            raise HTTPException(404, str(exc)) from exc
    return TermsOut(player_id=t.player_id, value_eur=t.value_eur, wage_eur=t.wage_eur,
                    years=t.years, listed=t.listed, free_agent=t.club_id is None,
                    window_open=t.window_open, budget_eur=t.budget_eur,
                    weeks_left=t.weeks_left, max_rounds=t.max_rounds,
                    talks=TalksOut(**vars(t.talks)) if t.talks is not None else None,
                    clauses=_clauses_out(t.clauses))


@router.post("/offer")
def offer(body: OfferIn, session: Session) -> OfferOut:
    """An offer for a player, answered at once by his club and then by him."""
    _not_simulating(session)
    if session.live_matches:
        raise HTTPException(409, "finish the match being played first")
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            result = make_offer(conn, get_world(), meta, meta.current_date, body.player_id,
                                body.fee_eur, body.wage_eur, body.years)
        except MoveRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    if result.status == "accepted":
        session.autosave()
    return _offer_out(result)


@router.put("/listed/{player_id}")
def set_listed(player_id: int, session: Session, listed: bool = True) -> dict[str, bool]:
    """Put one of the user's players up for sale (AI clubs see him as available and cheaper),
    or take him off."""
    _not_simulating(session)
    with session.write() as conn:
        meta = read_meta(conn)
        owner = owner_contract(conn, player_id)
        if owner is None or owner.club_id != meta.user_club_id:
            raise HTTPException(400, "not one of your players")
        conn.execute(text("UPDATE contract SET listed = :l, loan_listed = 0 WHERE id = :id"),
                     {"l": int(listed), "id": owner.id})
    session.autosave()
    return {"listed": listed}


class AvailabilityIn(BaseModel):
    status: Literal["none", "transfer", "loan"]


class AvailabilityOut(BaseModel):
    transfer: list[int]  # your players up for sale
    loan: list[int]  # your players up for loan


@router.put("/availability/{player_id}")
def set_availability(player_id: int, body: AvailabilityIn, session: Session
                     ) -> AvailabilityOut:
    """Put one of the user's players up for sale (``transfer``: clubs see him as available, and
    cheaper), up for loan (``loan``: clubs that need cover ask to borrow him, at any age), or
    neither."""
    _not_simulating(session)
    with session.write() as conn:
        meta = read_meta(conn)
        owner = owner_contract(conn, player_id)
        if owner is None or owner.club_id != meta.user_club_id:
            raise HTTPException(400, "not one of your players")
        conn.execute(text("UPDATE contract SET listed = :t, loan_listed = :l WHERE id = :id"),
                     {"t": int(body.status == "transfer"), "l": int(body.status == "loan"),
                      "id": owner.id})
    session.autosave()
    return availability(session)


@router.get("/availability")
def availability(session: Session) -> AvailabilityOut:
    """The user's players up for sale and up for loan."""
    with session.read() as conn:
        meta = read_meta(conn)
        rows = conn.execute(text(
            "SELECT person_id, listed, loan_listed FROM contract WHERE club_id = :u AND "
            "is_active = 1 AND kind != 'loan' AND (listed = 1 OR loan_listed = 1) "
            "ORDER BY person_id"), {"u": meta.user_club_id}).all()
    return AvailabilityOut(transfer=[int(r.person_id) for r in rows if r.listed],
                           loan=[int(r.person_id) for r in rows if r.loan_listed])


@router.get("/bids")
def bids(session: Session) -> list[BidOut]:
    """AI clubs' bids for the user's players, waiting for an answer."""
    with session.read() as conn:
        meta = read_meta(conn)
        rows = conn.execute(text(
            "SELECT o.*, pe.first_name, pe.last_name, pe.known_as, c.name AS bidder "
            "FROM transfer_offer o JOIN person pe ON pe.id = o.player_id "
            "JOIN club c ON c.id = o.bidder_club_id WHERE o.owner_club_id = :u "
            "AND o.status = 'pending' AND o.by_user = 0 AND o.expires >= :d ORDER BY o.id"),
            {"u": meta.user_club_id, "d": meta.current_date.isoformat()}).all()
        world = get_world()
        options = {r.id: _loan_options_out(loan_options(
            conn, world, meta, meta.current_date, r.bidder_club_id, r.player_id))
            for r in rows if r.kind == "loan"}
        ends = {o.length: o.end for opts in options.values() for o in opts if o.length == "season"}
    return [BidOut(id=r.id, kind=r.kind, player=ClubRef(id=r.player_id, name=display_name(
        r.first_name, r.last_name, r.known_as)), bidder=ClubRef(id=r.bidder_club_id,
                                                                  name=r.bidder),
        fee_eur=r.fee_cents // 100, wage_eur=r.wage_weekly_cents // 100, years=r.years or 1,
        expires=r.expires,
        loan_end=(r.loan_end or ends.get("season")) if r.kind == "loan" else None,
        loan_options=options.get(r.id, [])) for r in rows]


@router.post("/bids/{offer_id}")
def answer(offer_id: int, body: AnswerIn, session: Session) -> OfferOut:
    """Accept, reject or counter an AI club's bid for one of the user's players."""
    _not_simulating(session)
    if session.live_matches:
        raise HTTPException(409, "finish the match being played first")
    with session.write() as conn:
        meta = read_meta(conn)
        result = answer_bid(conn, get_world(), meta, meta.current_date, offer_id, body.action,
                            body.fee_eur, body.sale(), body.loan_length)
    session.autosave()
    return _offer_out(result)


@router.post("/bids/{offer_id}/quote")
def quote_clauses(offer_id: int, body: QuoteIn, session: Session) -> QuoteOut:
    """What an AI club's bid becomes with the clauses the user would write in (nothing is
    written)."""
    with session.read() as conn:
        meta = read_meta(conn)
        try:
            q = quote_bid_clauses(conn, get_world(), meta, meta.current_date, offer_id,
                                  body.sale(), body.fee_eur)
        except MoveRefused as exc:
            raise HTTPException(404, str(exc)) from exc
    return QuoteOut(fee_eur=q.fee_eur, discount=q.discount, too_much=q.too_much,
                    problem=q.problem)


class ClauseOut(BaseModel):
    """A clause still binding: one the user's club holds (``yours``) or one on a player it
    bought."""

    id: int
    kind: str  # sell_on | buy_back
    player: ClubRef
    holder: ClubRef
    buyer: ClubRef
    percent: int | None
    fee_eur: int | None
    until: str | None
    yours: bool
    signed: str  # the date of the sale that wrote it


class ClauseRulesOut(BaseModel):
    sell_on_max: int
    sell_on_step: int
    buy_back_max_years: int
    buy_back_min_ratio: float


class ClausesListOut(BaseModel):
    clauses: list[ClauseOut]
    rules: ClauseRulesOut
    window_open: bool


@router.get("/clauses")
def clauses(session: Session) -> ClausesListOut:
    """Sell-on and buy-back clauses still binding that concern the user's club: those it holds
    on players it sold, and those on players it bought."""
    from footsim.world.windows import club_window_nation, window_open

    world = get_world()
    rules = world.defs.market.clauses
    with session.read() as conn:
        meta = read_meta(conn)
        rows = conn.execute(text(
            "SELECT x.*, pe.first_name, pe.last_name, pe.known_as, h.name AS holder_name, "
            "b.name AS buyer_name, t.date AS signed FROM (" + live_clauses_sql(
                "(tc.holder_club_id = :u OR tc.buyer_club_id = :u)") + ") x "
            "JOIN person pe ON pe.id = x.player_id JOIN club h ON h.id = x.holder_club_id "
            "JOIN club b ON b.id = x.buyer_club_id JOIN transfer t ON t.id = x.transfer_id "
            "ORDER BY x.id"), {"u": meta.user_club_id, "d": meta.current_date.isoformat()}
        ).all()
        is_open = meta.user_club_id is not None and window_open(
            world, club_window_nation(conn, meta.user_club_id, meta.season_id), meta.season_id,
            meta.current_date)
    return ClausesListOut(clauses=[ClauseOut(
        id=r.id, kind=r.kind, player=ClubRef(id=r.player_id, name=display_name(
            r.first_name, r.last_name, r.known_as)),
        holder=ClubRef(id=r.holder_club_id, name=r.holder_name),
        buyer=ClubRef(id=r.buyer_club_id, name=r.buyer_name), percent=r.percent,
        fee_eur=r.fee_cents // 100 if r.fee_cents is not None else None, until=r.until,
        yours=r.holder_club_id == meta.user_club_id, signed=r.signed) for r in rows],
        rules=ClauseRulesOut(sell_on_max=rules.sell_on_max, sell_on_step=rules.sell_on_step,
                             buy_back_max_years=rules.buy_back_max_years,
                             buy_back_min_ratio=rules.buy_back_min_ratio),
        window_open=is_open)


@router.post("/clauses/{clause_id}/buy-back")
def buy_back(clause_id: int, session: Session) -> OfferOut:
    """Use a buy-back clause the user holds: the player comes back for its fee."""
    _not_simulating(session)
    if session.live_matches:
        raise HTTPException(409, "finish the match being played first")
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            result = use_buy_back(conn, get_world(), meta, meta.current_date, clause_id)
        except MoveRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    if result.status == "accepted":
        session.autosave()
    return _offer_out(result)


@router.get("/history")
def history(session: Session, mine: bool = False, limit: int = 50) -> list[HistoryOut]:
    """Completed moves, latest first: the whole world's, or just the user's club's."""
    with session.read() as conn:
        meta = read_meta(conn)
        where = "WHERE t.kind IN ('transfer', 'free')"
        params: dict[str, object] = {"n": max(1, min(limit, 200))}
        if mine:
            where = ("WHERE (t.from_club_id = :u OR t.to_club_id = :u) AND t.kind IN "
                     "('transfer', 'free', 'release')")
            params["u"] = meta.user_club_id
        rows = conn.execute(text(
            "SELECT t.*, pe.first_name, pe.last_name, pe.known_as, f.name AS from_name, "
            "o.name AS to_name FROM transfer t JOIN person pe ON pe.id = t.player_id "
            "LEFT JOIN club f ON f.id = t.from_club_id LEFT JOIN club o ON o.id = t.to_club_id "
            f"{where} ORDER BY t.date DESC, t.id DESC LIMIT :n"), params).all()
    return [HistoryOut(
        date=r.date, player=ClubRef(id=r.player_id, name=display_name(
            r.first_name, r.last_name, r.known_as)),
        from_club=ClubRef(id=r.from_club_id, name=r.from_name) if r.from_club_id else None,
        to_club=ClubRef(id=r.to_club_id, name=r.to_name) if r.to_club_id else None,
        kind=r.kind, fee_eur=r.fee_cents // 100,
        yours=meta.user_club_id in (r.from_club_id, r.to_club_id)) for r in rows]



@router.get("/listed")
def listed(session: Session) -> list[int]:
    """The user's players up for sale."""
    with session.read() as conn:
        meta = read_meta(conn)
        return [int(r.person_id) for r in conn.execute(text(
            "SELECT person_id FROM contract WHERE club_id = :u AND is_active = 1 AND listed = 1 "
            "ORDER BY person_id"), {"u": meta.user_club_id})]


class ExpiringOut(BaseModel):
    player_id: int
    name: str
    age: int
    overall: int
    end_date: str
    wage_eur: int
    asks_eur: int
    years: int  # the length he wants
    willing: bool
    max_years: int  # the longest he'll sign
    asks_by_years: dict[int, int]  # the wage he asks for each length


class RenewIn(BaseModel):
    wage_eur: int | None = Field(default=None, ge=0)
    years: int | None = Field(default=None, ge=1, le=5)


@router.get("/contracts")
def contracts(session: Session) -> list[ExpiringOut]:
    """The user's players whose contracts end with this season, and what each asks to stay.
    Those not renewed leave on 30 June."""
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        rows = expiring_for_user(conn, world, meta, meta.current_date,
                                 season_calendar_end(world, meta))
    return [ExpiringOut(**vars(e)) for e in rows]


@router.post("/contracts/{player_id}/renew")
def renew_contract(player_id: int, body: RenewIn, session: Session) -> dict[str, str]:
    _not_simulating(session)
    world = get_world()
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            news = renew(conn, world, meta, meta.current_date, season_calendar_end(world, meta),
                         player_id, body.wage_eur, body.years)
        except RenewalRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    session.autosave()
    return {"message": news}



class LoanIn(BaseModel):
    player_id: int
    share: float = Field(default=1.0, ge=0, le=1)  # of his wage the user's club pays
    length: Literal["half", "season", "two_seasons"] = "season"


class LoanOut(BaseModel):
    player: ClubRef
    parent: ClubRef
    borrower: ClubRef
    end: str
    wage_eur: int  # the borrower's share, a week
    yours_out: bool  # the user's player, out on loan (else one borrowed by the user)


@router.post("/loan")
def loan(body: LoanIn, session: Session) -> OfferOut:
    """Ask to borrow a player for ``length``, paying ``share`` of his wage."""
    _not_simulating(session)
    if session.live_matches:
        raise HTTPException(409, "finish the match being played first")
    with session.write() as conn:
        meta = read_meta(conn)
        try:
            result = make_loan_offer(conn, get_world(), meta, meta.current_date, body.player_id,
                                     body.share, body.length)
        except MoveRefused as exc:
            raise HTTPException(409, str(exc)) from exc
    if result.status == "accepted":
        session.autosave()
    return _offer_out(result)


@router.get("/loan-options/{player_id}")
def loan_lengths(player_id: int, session: Session) -> list[LoanOptionOut]:
    """How long the user could borrow ``player_id`` for, from today."""
    with session.read() as conn:
        meta = read_meta(conn)
        if meta.user_club_id is None:
            raise HTTPException(400, "watching only")
        return _loan_options_out(loan_options(conn, get_world(), meta, meta.current_date,
                                              meta.user_club_id, player_id))


@router.get("/loans")
def loans(session: Session) -> list[LoanOut]:
    """The user's loans now: their players out on loan, and the players they've borrowed."""
    with session.read() as conn:
        meta = read_meta(conn)
        rows = conn.execute(text(
            "SELECT l.person_id, l.club_id AS borrower, l.end_date, l.wage_weekly_cents, "
            "o.club_id AS parent, pe.first_name, pe.last_name, pe.known_as, "
            "b.name AS borrower_name, c.name AS parent_name FROM contract l "
            "JOIN contract o ON o.person_id = l.person_id AND o.is_active = 1 "
            "AND o.kind != 'loan' JOIN person pe ON pe.id = l.person_id "
            "JOIN club b ON b.id = l.club_id JOIN club c ON c.id = o.club_id "
            "WHERE l.is_active = 1 AND l.kind = 'loan' AND (l.club_id = :u OR o.club_id = :u) "
            "ORDER BY l.end_date, l.person_id"), {"u": meta.user_club_id}).all()
    return [LoanOut(player=ClubRef(id=r.person_id, name=display_name(
        r.first_name, r.last_name, r.known_as)), parent=ClubRef(id=r.parent, name=r.parent_name),
        borrower=ClubRef(id=r.borrower, name=r.borrower_name), end=r.end_date,
        wage_eur=r.wage_weekly_cents // 100, yours_out=r.parent == meta.user_club_id)
        for r in rows]
