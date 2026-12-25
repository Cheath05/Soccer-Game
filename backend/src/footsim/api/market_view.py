"""The transfer market to look at. Working it out reads every contract in the world, so the
pages that only read it (a search, each change of its filters, a player's price, the overview)
share one until the career changes. Never for an offer, a sale or anything else that writes: a
market keeps count of the deals made on it."""

from sqlalchemy import Connection

from footsim.api.session import CareerSession
from footsim.world.context import World
from footsim.world.market import _Market, season_calendar_end
from footsim.world.meta import CareerMeta


def market_view(session: CareerSession, conn: Connection, world: World, meta: CareerMeta
                ) -> _Market:
    """Today's market. Its ``conn`` may be closed: ask it only what it has already read."""
    watch = session.watch
    if watch is not None:
        version, kept = watch.get(market_view)
        if kept is not None and kept.meta == meta:  # (``meta`` was read a moment before)
            return kept  # type: ignore[no-any-return]
    market = _Market(conn, world, meta, meta.current_date, season_calendar_end(world, meta))
    if watch is not None:
        watch.keep(market_view, market, version)
    return market
