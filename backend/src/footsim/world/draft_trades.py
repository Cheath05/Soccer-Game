"""Trading SuperDraft picks (W9a follow-up; rules/mls.yaml ``pick_trades``).

MLS clubs trade their picks, this season's (until its draft is made) and the next seasons',
for GAM, a player, or other picks:
- **A pick** is a draft (its season), a round and the club whose place in the order it is; its
  owner makes it (world/draft.py ``picks``). Its worth is GAM dollars by its place in its round
  (this season's order as it stands), the middle of the round, discounted, for a later draft.
- **A trade** is what each side gives: picks, GAM (from what it holds beyond what its buy-downs
  take) and at most one player in the whole trade, who moves with his contract as any MLS move
  does (a transfer window, the roster rules, no fee). It needs a pick on at least one side.
- **The user** proposes; the AI club takes it when what it gets is worth ``ai_margin`` more to it
  than what it gives (a player it gets counted at ``receive_share`` of his value, ``need_share``
  where it's short in his line). It never trades away its ``protected_players`` best.
- **AI clubs** trade among themselves on ``ai_dates``: GAM for a pick (a club short of GAM sells
  one to a club with GAM to spare) or a pick for a player (a club short in a line takes a spare
  player from a club with more than it needs there), at a fair price.

Every trade goes into the career's trade log (its own game_meta key) and the GAM ledger
(``mls_gam`` kind pick_trade, the other club as ``ref_id``). Deterministic: AI trades are
seeded by the career and the day."""

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import Connection, text

from footsim.core.rng import derive_rng
from footsim.defs.mls import PickTradesDef
from footsim.world.context import World
from footsim.world.draft import LINE, _needs, draft_order, pick_owners, set_pick_owner
from footsim.world.meta import CareerMeta, read_key, write_key
from footsim.world.mls import _gam, figures, gam_held, mls_club_ids, money_for, state, under_rules
from footsim.world.overall_history import player_overalls
from footsim.world.squads import club_name, display_name
from footsim.world.transfers import (
    Move,
    MoveRefused,
    complete_move,
    owner_contract,
    player_values,
    senior_squad,
    validate_move,
)

LOG_KEY = "draft_trades"
ROUND_NAMES = {1: "first", 2: "second", 3: "third", 4: "fourth"}


class TradeRefused(Exception):
    """Why a trade can't be made, or why the other club turns it down (shown to the user)."""


@dataclass(frozen=True, order=True)
class PickRef:
    season_id: int
    round: int
    original_club_id: int  # whose place in the order it is


@dataclass
class Side:
    """What one club gives in a trade."""

    picks: list[PickRef] = field(default_factory=list)
    gam: int = 0  # euro cents
    player_id: int | None = None

    @property
    def empty(self) -> bool:
        return not self.picks and not self.gam and self.player_id is None


def rules(world: World) -> PickTradesDef:
    return world.defs.mls.pick_trades


def _draft_made(conn: Connection, season_id: int) -> bool:
    return conn.execute(text("SELECT 1 FROM draft_pick WHERE season_id = :s LIMIT 1"),
                        {"s": season_id}).first() is not None


def tradeable_seasons(conn: Connection, world: World, meta: CareerMeta) -> list[int]:
    """The drafts whose picks can be traded now: this season's until it's made, and the next."""
    now = meta.season_id
    seasons = [s for s in range(now, now + rules(world).seasons_ahead + 1)]
    return [s for s in seasons if not (s == now and _draft_made(conn, s))]


def owner(conn: Connection, ref: PickRef) -> int:
    return pick_owners(conn).get((ref.season_id, ref.round, ref.original_club_id),
                                 ref.original_club_id)


def owned_picks(conn: Connection, world: World, meta: CareerMeta, club_id: int
                ) -> list[PickRef]:
    """The tradeable picks a club owns, its own and those it got, by draft and round."""
    clubs = sorted(mls_club_ids(conn, world, meta.season_id))
    owners = pick_owners(conn)
    rounds = world.defs.mls.superdraft.rounds
    return sorted(PickRef(s, r, c) for s in tradeable_seasons(conn, world, meta)
                  for r in range(1, rounds + 1) for c in clubs
                  if owners.get((s, r, c), c) == club_id)


class Valuer:
    """What picks and players are worth to clubs today (the order worked out once)."""

    def __init__(self, conn: Connection, world: World, meta: CareerMeta, day: date) -> None:
        self.conn, self.world, self.meta, self.day = conn, world, meta, day
        self.order = draft_order(conn, world, meta, meta.season_id)
        self.fig = figures(world)
        self._needs: dict[int, set[str]] = {}
        self._values: dict[int, int] = {}
        self._lines: dict[int, str] = {}

    def prime(self, ids: list[int]) -> None:
        """Value these players in one go."""
        todo = [i for i in ids if i not in self._values]
        if todo:
            found = player_values(self.conn, self.world, self.day, todo)
            self._values.update({i: found.get(i, 0) * 100 for i in todo})

    def pick(self, ref: PickRef) -> int:
        """A pick's worth in GAM (euro cents)."""
        r = rules(self.world)
        first, last = r.value_by_round.get(ref.round, (0.0, 0.0))
        if ref.season_id == self.meta.season_id and ref.original_club_id in self.order:
            k, n = self.order.index(ref.original_club_id), len(self.order)
            usd = first - (first - last) * k / max(1, n - 1)
        else:
            usd = (first + last) / 2 * r.future_share
        return self.fig.c(usd)

    def player(self, player_id: int) -> int:
        """His market value (euro cents)."""
        self.prime([player_id])
        return self._values[player_id]

    def needs(self, club_id: int) -> set[str]:
        if club_id not in self._needs:
            self._needs[club_id] = _needs(self.conn, self.world, club_id, self.day)
        return self._needs[club_id]

    def line(self, player_id: int) -> str:
        if player_id not in self._lines:
            pos = self.conn.execute(text(
                "SELECT position FROM player_position WHERE player_id = :p "
                "ORDER BY familiarity DESC LIMIT 1"), {"p": player_id}).scalar()
            spec = self.world.defs.positions.get(str(pos))
            self._lines[player_id] = LINE[spec.group.value] if spec is not None else ""
        return self._lines[player_id]

    def received_player(self, club_id: int, player_id: int) -> int:
        """A player a club gets, as it values him (his wage and roster place: a share)."""
        r = rules(self.world)
        share = r.receive_share * (r.need_share if self.line(player_id) in self.needs(club_id)
                                   else 1.0)
        return round(self.player(player_id) * share)

    def side(self, side: Side) -> int:
        """What a side gives, at face value: its picks, its GAM, its player's value."""
        return (sum(self.pick(p) for p in side.picks) + side.gam
                + (self.player(side.player_id) if side.player_id is not None else 0))

    def to_club(self, club_id: int, side: Side) -> int:
        """What a side's gift is worth to the club getting it."""
        return (sum(self.pick(p) for p in side.picks) + side.gam
                + (self.received_player(club_id, side.player_id)
                   if side.player_id is not None else 0))


def gam_available(conn: Connection, club_id: int, season_id: int) -> int:
    """The GAM a club may trade: what it holds less what its buy-downs take this season."""
    row = state(conn, club_id, season_id)
    if row is None:
        return 0
    return max(0, gam_held(conn, club_id, season_id) - int(row.gam_committed_cents))


def protected(conn: Connection, world: World, club_id: int, day: date) -> set[int]:
    """An AI club's best players by overall, whom it won't trade."""
    ids = senior_squad(conn, world, club_id, day)
    overall = player_overalls(conn, world, ids)
    best = sorted(ids, key=lambda p: (-overall.get(p, 0), p))
    return set(best[:rules(world).protected_players])


def _player_move(conn: Connection, player_id: int, giver: int, receiver: int,
                 by_user: bool) -> Move:
    contract = owner_contract(conn, player_id)
    if contract is None or int(contract.club_id) != giver:
        raise TradeRefused("He isn't that club's player.")
    return Move(player_id, receiver, 0, int(contract.wage_weekly_cents),
                date.fromisoformat(str(contract.end_date)), by_user=by_user)


def check(conn: Connection, world: World, meta: CareerMeta, a: int, b: int, a_gives: Side,
          b_gives: Side, day: date, by_user: bool = False) -> Move | None:
    """Raise TradeRefused unless the trade can be made (not whether a club wants it). Returns
    the player's move, if one moves."""
    clubs = mls_club_ids(conn, world, meta.season_id)
    if a == b or a not in clubs or b not in clubs or not (
            under_rules(conn, a, meta.season_id) and under_rules(conn, b, meta.season_id)):
        raise TradeRefused("Picks are traded between two MLS clubs.")
    if not a_gives.picks and not b_gives.picks:
        raise TradeRefused("A trade here has a draft pick in it (other trades are transfers).")
    if a_gives.empty or b_gives.empty:
        raise TradeRefused("Each club gives something.")
    if a_gives.player_id is not None and b_gives.player_id is not None:
        raise TradeRefused("One player a trade: swap players as two trades.")
    tradeable = set(tradeable_seasons(conn, world, meta))
    rounds = world.defs.mls.superdraft.rounds
    for giver, side in ((a, a_gives), (b, b_gives)):
        if len(set(side.picks)) != len(side.picks):
            raise TradeRefused("Each pick once.")
        for ref in side.picks:
            if (ref.season_id not in tradeable or not 1 <= ref.round <= rounds
                    or ref.original_club_id not in clubs):
                raise TradeRefused("That pick can't be traded (its draft has been made).")
            if owner(conn, ref) != giver:
                raise TradeRefused(f"{club_name(conn, giver)} don't own that pick.")
        if side.gam < 0:
            raise TradeRefused("GAM can't be negative.")
        held = gam_available(conn, giver, meta.season_id)
        if side.gam > held:
            raise TradeRefused(f"{club_name(conn, giver)} have {money_for(world, meta)(held)} "
                               "of GAM to trade.")
    move = None
    if a_gives.player_id is not None:
        move = _player_move(conn, a_gives.player_id, a, b, by_user)
    elif b_gives.player_id is not None:
        move = _player_move(conn, b_gives.player_id, b, a, by_user)
    if move is not None:
        try:
            validate_move(conn, world, meta, move, day)
        except MoveRefused as refused:
            raise TradeRefused(str(refused)) from refused
    return move


def make(conn: Connection, world: World, meta: CareerMeta, a: int, b: int, a_gives: Side,
         b_gives: Side, day: date, by_user: bool = False) -> str:
    """Make a trade (checked first). Returns its news line."""
    move = check(conn, world, meta, a, b, a_gives, b_gives, day, by_user)
    if move is not None:
        try:
            complete_move(conn, world, meta, move, day)
        except MoveRefused as refused:
            raise TradeRefused(str(refused)) from refused
    for giver, receiver, side in ((a, b, a_gives), (b, a, b_gives)):
        for ref in side.picks:
            set_pick_owner(conn, ref.season_id, ref.round, ref.original_club_id, receiver)
        if side.gam:
            _gam(conn, meta, giver, "pick_trade", -side.gam, day, receiver)
            _gam(conn, meta, receiver, "pick_trade", side.gam, day, giver)
    log = read_key(conn, LOG_KEY, [])
    log.append({"date": day.isoformat(), "season": meta.season_id, "a": a, "b": b,
                "a_gives": _side_json(a_gives), "b_gives": _side_json(b_gives),
                "by_user": by_user})
    write_key(conn, LOG_KEY, log)
    return (f"Trade: {club_name(conn, a)} send {describe(conn, world, meta, a_gives)} to "
            f"{club_name(conn, b)} for {describe(conn, world, meta, b_gives)}.")


def _side_json(side: Side) -> dict[str, Any]:
    return {"picks": [[p.season_id, p.round, p.original_club_id] for p in side.picks],
            "gam": side.gam, "player_id": side.player_id}


def side_from_json(raw: dict[str, Any]) -> Side:
    return Side([PickRef(int(s), int(r), int(c)) for s, r, c in raw.get("picks", [])],
                int(raw.get("gam", 0)), raw.get("player_id"))


def pick_label(conn: Connection, ref: PickRef, owner_id: int | None = None) -> str:
    """ "their 2026-27 first-round pick", "Toronto FC's 2027-28 second-round pick"."""
    label = conn.execute(text("SELECT label FROM season WHERE id = :s"),
                         {"s": ref.season_id}).scalar()
    if label is None:  # a season not yet begun: the one after the latest known
        latest = conn.execute(text("SELECT id, label FROM season ORDER BY id DESC LIMIT 1")
                              ).one()
        first = int(str(latest.label)[:4]) + ref.season_id - int(latest.id)
        label = f"{first}-{str(first + 1)[2:]}"
    whose = ("their" if owner_id == ref.original_club_id
             else f"{club_name(conn, ref.original_club_id)}'s")
    return f"{whose} {label} {ROUND_NAMES.get(ref.round, str(ref.round))}-round pick"


def describe(conn: Connection, world: World, meta: CareerMeta, side: Side,
             giver: int | None = None) -> str:
    parts = [pick_label(conn, p, giver) for p in side.picks]
    if side.gam:
        parts.append(f"{money_for(world, meta)(side.gam)} of GAM")
    if side.player_id is not None:
        who = conn.execute(text("SELECT first_name, last_name, known_as FROM person "
                                "WHERE id = :p"), {"p": side.player_id}).one()
        parts.append(display_name(who.first_name, who.last_name, who.known_as))
    return " and ".join(parts) if parts else "nothing"


# --- the user's proposals ------------------------------------------------------------------


def verdict(conn: Connection, world: World, meta: CareerMeta, ai: int, ai_gets: Side,
            ai_gives: Side, day: date) -> tuple[bool, int]:
    """Whether an AI club takes a trade, and how much more (euro cents) it would want if not."""
    if ai_gives.player_id is not None and ai_gives.player_id in protected(conn, world, ai, day):
        raise TradeRefused(f"{club_name(conn, ai)} won't trade one of their best players.")
    value = Valuer(conn, world, meta, day)
    gets = value.to_club(ai, ai_gets)
    wants = round(value.side(ai_gives) * (1 + rules(world).ai_margin))
    return gets >= wants, max(0, wants - gets)


def propose(conn: Connection, world: World, meta: CareerMeta, other: int, user_gives: Side,
            user_gets: Side, day: date) -> str:
    """The user's proposal to an AI MLS club: made if it takes it (the news line), else
    TradeRefused with why."""
    user = meta.user_club_id
    if user is None:
        raise TradeRefused("Watching only: there's no club of your own.")
    if other == user:
        raise TradeRefused("Trade with another MLS club.")
    if user_gets.player_id is not None and user_gets.player_id in protected(
            conn, world, other, day):
        raise TradeRefused(f"{club_name(conn, other)} won't trade one of their best players.")
    check(conn, world, meta, user, other, user_gives, user_gets, day, by_user=True)
    takes, short = verdict(conn, world, meta, other, user_gives, user_gets, day)
    if not takes:
        raise TradeRefused(f"{club_name(conn, other)} turn it down: they'd want about "
                           f"{money_for(world, meta)(short)} more.")
    return make(conn, world, meta, user, other, user_gives, user_gets, day, by_user=True)


# --- the AI's trades -------------------------------------------------------------------------


def _fair(a: int, b: int, band: float) -> bool:
    return abs(a - b) <= band * max(a, b, 1)


def _gam_for_pick(conn: Connection, world: World, meta: CareerMeta, value: Valuer,
                  clubs: list[int], rng: Any, day: date) -> str | None:
    """A club short of GAM sells a pick of this season's first two rounds to one with GAM to
    spare, at the pick's worth."""
    reserve = world.defs.mls.ai.gam_reserve_share
    spare = {c: gam_available(conn, c, meta.season_id)
             - round(reserve * gam_held(conn, c, meta.season_id)) for c in clubs}
    sellers = sorted(clubs, key=lambda c: (spare[c], c))[:max(1, len(clubs) // 3)]
    seller = sellers[int(rng.integers(len(sellers)))]
    mine = [p for p in owned_picks(conn, world, meta, seller) if p.round <= 2]
    if not mine:
        return None
    ref = mine[int(rng.integers(len(mine)))]
    price = value.pick(ref)
    buyers = [c for c in clubs if c != seller and spare[c] >= price]
    if not buyers or price <= 0:
        return None
    buyer = buyers[int(rng.integers(len(buyers)))]
    try:
        return make(conn, world, meta, seller, buyer, Side([ref]), Side(gam=price), day)
    except TradeRefused:
        return None


def _pick_for_player(conn: Connection, world: World, meta: CareerMeta, value: Valuer,
                     clubs: list[int], rng: Any, day: date) -> str | None:
    """A club short in a line gives a pick for a spare player there of a club with more than it
    needs in that line, the pick and the player near enough in worth."""
    band = rules(world).fair_band
    targets = world.defs.mls.superdraft.group_targets
    order = [clubs[int(k)] for k in rng.permutation(len(clubs))]
    spare: dict[int, dict[str, list[int]]] = {}  # a club's tradeable players beyond its needs

    def spares(club_id: int) -> dict[str, list[int]]:
        if club_id not in spare:
            keep = protected(conn, world, club_id, day)
            lines: dict[str, list[int]] = {}
            for pid in senior_squad(conn, world, club_id, day):
                lines.setdefault(value.line(pid), []).append(pid)
            spare[club_id] = {line: sorted(p for p in ids if p not in keep)
                              for line, ids in lines.items() if len(ids) > targets.get(line, 0)}
            value.prime([p for ids in spare[club_id].values() for p in ids])
        return spare[club_id]

    for buyer in order:
        short = value.needs(buyer)
        picks = owned_picks(conn, world, meta, buyer) if short else []
        if not picks:
            continue
        for seller in order:
            if seller == buyer:
                continue
            for line in sorted(short):
                for pid in spares(seller).get(line, []):
                    worth = value.received_player(buyer, pid)
                    ref = next((p for p in picks if _fair(value.pick(p), worth, band)), None)
                    if ref is None:
                        continue
                    try:
                        return make(conn, world, meta, seller, buyer, Side(player_id=pid),
                                    Side([ref]), day)
                    except TradeRefused:
                        continue
    return None


def ai_trade_day(conn: Connection, world: World, meta: CareerMeta, day: date) -> list[str]:
    """On ``ai_dates``, AI MLS clubs trade picks among themselves. Returns news (the league's
    news, when the user follows it)."""
    from footsim.world.news_scope import news_scope

    r = rules(world)
    if (day.month, day.day) not in r.ai_days() or not tradeable_seasons(conn, world, meta):
        return []
    clubs = sorted(c for c in mls_club_ids(conn, world, meta.season_id)
                   if c != meta.user_club_id and under_rules(conn, c, meta.season_id))
    if len(clubs) < 2:
        return []
    rng = derive_rng(meta.seed, "pick-trades", meta.season_id, day.toordinal())
    value = Valuer(conn, world, meta, day)
    news = []
    for _ in range(r.ai_per_day):
        if rng.random() < r.ai_gam_share:
            line = _gam_for_pick(conn, world, meta, value, clubs, rng, day)
        else:
            line = _pick_for_player(conn, world, meta, value, clubs, rng, day)
        if line is not None:
            news.append(line)
    return news if news_scope(conn, world, meta).follows_league(world.defs.mls.league) else []


def trade_log(conn: Connection, season_id: int | None = None) -> list[dict[str, Any]]:
    """The career's pick trades (a season's, or all), the latest first."""
    log = read_key(conn, LOG_KEY, [])
    return [e for e in reversed(log) if season_id is None or int(e["season"]) == season_id]
