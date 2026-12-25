"""The season's biggest transfers in the world. Read-only."""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import text

from footsim.api.market_view import market_view
from footsim.api.routes import Session
from footsim.api.schemas import ClubRef
from footsim.world.context import get_world
from footsim.world.meta import read_meta
from footsim.world.squads import display_name

router = APIRouter(prefix="/api/market")


class OverviewTransfer(BaseModel):
    date: str
    player: ClubRef
    age: int | None
    position: str | None
    overall: int | None
    from_club: ClubRef | None
    to_club: ClubRef | None
    fee_eur: int
    yours: bool


class MarketOverviewOut(BaseModel):
    season: str
    total: int  # the season's transfers for a fee, of which ``biggest_transfers`` are the first
    biggest_transfers: list[OverviewTransfer]


@router.get("/overview")
def overview(session: Session, limit: Annotated[int, Query(ge=1, le=500)] = 50
             ) -> MarketOverviewOut:
    world = get_world()
    with session.read() as conn:
        meta = read_meta(conn)
        market = market_view(session, conn, world, meta)
        p = market.players
        season = conn.execute(text("SELECT label, start_date, end_date FROM season WHERE id = :s"),
                              {"s": meta.season_id}).one()
        clubs = {r.id: r.name for r in conn.execute(text("SELECT id, name FROM club"))}
        moves = conn.execute(text(
            "SELECT t.*, pe.first_name, pe.last_name, pe.known_as FROM transfer t "
            "JOIN person pe ON pe.id = t.player_id WHERE t.kind = 'transfer' AND t.date >= :a "
            "AND t.date <= :b ORDER BY t.fee_cents DESC, t.id"),
            {"a": season.start_date, "b": season.end_date}).all()

        def ref(club_id: int | None) -> ClubRef | None:
            return ClubRef(id=club_id, name=clubs.get(club_id, "")) if club_id else None

        transfers = []
        for r in moves[:limit]:
            at = p.index.get(int(r.player_id))
            transfers.append(OverviewTransfer(
                date=r.date,
                player=ClubRef(id=r.player_id, name=display_name(
                    r.first_name, r.last_name, r.known_as)),
                age=int(market.age[at]) if at is not None else None,
                position=str(p.primary[at]) if at is not None else None,
                overall=int(p.overall[at]) if at is not None else None,
                from_club=ref(r.from_club_id), to_club=ref(r.to_club_id),
                fee_eur=r.fee_cents // 100,
                yours=meta.user_club_id in (r.from_club_id, r.to_club_id)))
        return MarketOverviewOut(season=season.label, total=len(moves),
                                 biggest_transfers=transfers)
