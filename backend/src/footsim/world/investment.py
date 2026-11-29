"""Computer-run clubs put the cash they don't need into their grounds and facilities
(data/config/finance/finance.yaml ``investment``).

Without it a club's season-end money (league merit, cup and European prizes) and its yearly
surplus had nowhere to go: transfer fees only move cash between clubs, so the world's cash kept
growing season after season (the multi-season market report, 17 Oct). Now, as each season
begins and before its budgets are set, every computer-run club keeps a reserve of
``reserve`` x its season's revenue and invests ``share`` of the cash above it: a stand, a
training ground, an academy building. The money leaves the game (an ``investment`` row), and the
club's own income (commercial and matchday) rises by ``income_return`` of it a year from then on,
so a well-run club grows, slowly. The user's club is the user's to run: it never invests on its
own. Nothing here is random.
"""

from datetime import date

from sqlalchemy import Connection, select, text

from footsim.persistence.schema import club_finance
from footsim.world.context import World
from footsim.world.finance import Entry, club_leagues, post, projected_revenue_cents
from footsim.world.meta import CareerMeta


def invest_surplus(conn: Connection, world: World, meta: CareerMeta, day: date) -> int:
    """Every computer-run club invests part of the cash above its reserve, at the start of the
    season ``meta.season_id`` (once promotion and relegation are settled, before the budgets).
    Returns the total invested (cents)."""
    rules = world.defs.finance.investment
    leagues = club_leagues(conn, meta.season_id)
    entries, raises = [], []
    for r in conn.execute(select(club_finance).order_by(club_finance.c.club_id)).all():
        if r.club_id == meta.user_club_id:
            continue
        key = leagues[r.club_id][0] if r.club_id in leagues else None
        revenue = projected_revenue_cents(world, key, r.club_income_cents)
        amount = round(rules.share * (r.balance_cents - rules.reserve * revenue))
        if amount <= 0:
            continue
        entries.append(Entry(r.club_id, "investment", -amount))
        raises.append({"club": r.club_id, "raise": round(rules.income_return * amount)})
    post(conn, day, meta.season_id, entries)
    if raises:
        conn.execute(text("UPDATE club_finance SET club_income_cents = club_income_cents + :raise "
                          "WHERE club_id = :club"), raises)
    return -sum(e.amount_cents for e in entries)
