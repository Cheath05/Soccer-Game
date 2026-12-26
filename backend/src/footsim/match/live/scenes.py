"""What the viewer is told of a watched match, as the picture gets there.

The engine runs some seconds ahead of the picture (match/live/pace.py), so what it knows is still
to come for whoever's watching. ``Scenes`` notes how things stand as the engine goes by (score,
clock, stats, line-up, everyone's condition) and hands it over once the picture is there.

What the user tells his own side is the exception: it shows at once. On the pitch it comes when
the picture reaches the moment the engine was at, as a manager's shout takes a while to sink in.
"""

from collections import deque
from dataclasses import dataclass
from typing import Any

from footsim.match.engine.clock import ClockState, MatchClock
from footsim.match.engine.engine import MatchEngine
from footsim.match.ratings import match_rating
from footsim.match.teams import SquadPlayer
from footsim.ratings.overall import familiarity_factor
from footsim.world.context import World

CLOSELY_EVERY = 2.0  # match seconds between notes of the stats and of everyone's condition
PLACE = ("position", "slot", "role", "ovr", "roles")  # what the user's own changes change
Entry = dict[str, Any]


@dataclass
class Scene:
    t: float  # the match time it belongs to
    changed: Entry  # what's different from the one before


class Scenes:
    """``now`` is how things stand on screen, by the names they have in the viewer's messages.
    ``fresh`` says which of them have changed since the viewer was last told."""

    def __init__(self, engine: MatchEngine, world: World, user_team: int) -> None:
        self.engine = engine
        self.world = world
        self.user_team = user_team
        self.now: Entry = {"shootout": None}
        self.fresh: set[str] = set()
        self.coming: deque[Scene] = deque()
        self.noted: Entry = {}  # how things stand in the last scene of all
        self.lineup_noted = -1
        self.due = engine.t  # when to look closely again
        self._ovr_cache: dict[tuple[int, str, str], int] = {}
        self.note(engine.t)
        self.reach(engine.t)

    def note(self, t: float, closely: bool = False) -> None:
        """How things stand as the picture will get to ``t``: whatever has changed."""
        e = self.engine
        clock, restart = e.clock, e.restart
        view: Entry = {
            "score": list(e.score),
            "clock": (round(e.t - clock.elapsed, 1), clock.period, clock.state, clock.announced),
            "shootout": _shootout(e),
            "restart": ({"kind": restart.kind, "variant": restart.variant, "team": restart.team}
                        if restart is not None else None),
            "instructions": [dict(e.instructions[0]), dict(e.instructions[1])],
            "auto_subs": list(e.auto_subs), "ai_manager": list(e.ai_manager),
        }
        if e.lineup_version != self.lineup_noted:
            self.lineup_noted = e.lineup_version
            closely = True
            view |= {"lineup": e.lineup(), "bench": [e.bench_info(0), e.bench_info(1)],
                     "formation": [e.formation[0].key, e.formation[1].key]}
        if closely or t >= self.due:
            self.due = t + CLOSELY_EVERY
            view |= {"stats": e.live_stats(), "status": self.status(),
                     "lineup_stamina": [round(float(s) * 100) for s in e.stamina]}
        if e.debug:
            view["debug"] = e.debug_snapshot()
        changed = {k: v for k, v in view.items() if v != self.noted.get(k)}
        if changed:
            self.noted |= changed
            self.coming.append(Scene(t, changed))

    def reach(self, t: float) -> None:
        """The picture is at ``t``."""
        while self.coming and self.coming[0].t <= t + 1e-6:
            changed = self.coming.popleft().changed
            self.now |= changed
            self.fresh |= changed.keys()

    def fold(self, t: float) -> None:
        """The picture won't stop anywhere before ``t``: keep one scene for all of that."""
        while len(self.coming) > 1 and self.coming[1].t <= t:
            first = self.coming.popleft()
            self.coming[0].changed = first.changed | self.coming[0].changed

    def told(self) -> None:
        """The user has just told his side something, and the engine has taken it in: show it on
        this scene and on those still to come. Who's on the pitch stays as it is on each."""
        e, team = self.engine, self.user_team
        lineup, status = e.lineup(), self.status()
        plans: dict[str, list[Any]] = {
            "instructions": [dict(chosen) for chosen in e.instructions],
            "auto_subs": e.auto_subs, "ai_manager": e.ai_manager,
            "formation": [f.key for f in e.formation]}
        for scene in (self.now, self.noted, *(s.changed for s in self.coming)):
            for key, value in plans.items():
                if key in scene:
                    scene[key] = [value[k] if k == team else scene[key][k] for k in (0, 1)]
            if "lineup" in scene:
                scene["lineup"] = _placed(scene["lineup"], lineup, team)
            if "status" in scene:
                scene["status"] = _placed_status(scene["status"], status, team)
        self.fresh |= {*plans, "lineup", "status"}

    def clock_at(self, t: float, stopped: bool) -> MatchClock:
        """The match clock with the picture at ``t``. It only says it's a break (or the end)
        once the picture has got there."""
        start, period, state, announced = self.now["clock"]
        e = self.engine
        if e.clock_rate != 1.0:  # in short halves the engine is hardly ahead of the picture
            return MatchClock(e.clock.rules, period, e.clock.elapsed,
                              state if stopped else ClockState.PLAYING, announced)
        return MatchClock(self.engine.clock.rules, period, max(0.0, t - start),
                          state if stopped else ClockState.PLAYING, announced)

    # --- the players ------------------------------------------------------------------------

    def waiting(self, team: int, staged: list[Entry]) -> list[Entry]:
        """Substitutions not made yet, as the viewer sees it: ``staged`` (kept aside while
        paused, which the viewer can still call off), waiting for a stoppage, or made by the
        engine where the picture hasn't got to. For the user's, the roles the newcomer could
        play in the outgoing player's position, with his rating in each."""
        e = self.engine
        rows: list[tuple[int, int, str | None, bool]] = [
            (p["player_id"], e.players[p["index"]].player_id, e.role[p["index"]].key, False)
            for p in self.now["lineup"]
            if p["team"] == team and e.players[p["index"]].player_id != p["player_id"]]
        rows += [(off, on, e.pending_role(team, on), False) for off, on in e.pending_for(team)]
        rows += [(int(c["out"]), int(c["in"]), c.get("role"), True) for c in staged]
        result = []
        for off, on, role, aside in rows:
            entry: Entry = {"out": off, "in": on, "role": role, "staged": aside}
            on_already = e._on_pitch(team, on)
            index = on_already if on_already is not None else e._on_pitch(team, off)
            incoming = next((sp for sp in (*e.bench[team], *e.players) if sp.player_id == on),
                            None)
            if team == self.user_team and index is not None and incoming is not None:
                entry["role"] = role or e.role[index].key
                entry["roles"] = self.role_options(incoming.player, index)
            result.append(entry)
        return result

    def role_options(self, player: SquadPlayer, index: int) -> list[Entry]:
        """The roles of the position at ``index`` and ``player``'s rating in each there."""
        position = self.engine.position[index]
        return sorted(({"key": r.key, "name": r.name,
                        "ovr": self._ovr(player, position, r.key)}
                       for r in self.world.defs.roles.values()
                       if r.group == self.engine.group[index]),
                      key=lambda r: -int(r["ovr"]))

    def _ovr(self, player: SquadPlayer, position: str, role: str) -> int:
        """Ability in a slot: the role overall, adjusted for familiarity with the position."""
        key = (player.player_id, position, role)
        if key not in self._ovr_cache:
            model = self.world.model
            overall = float(model.role_overalls(player.attrs)[model.role_index(role)])
            self._ovr_cache[key] = round(overall * familiarity_factor(
                player.positions.get(position, 0)))
        return self._ovr_cache[key]

    def status(self) -> Entry:
        """Everyone's condition and performance so far, for the subs panel and player cards,
        where the engine is."""
        e = self.engine
        players = []
        for i, sp in enumerate(e.players):
            team = int(e.team_of[i])
            line = e.lines[sp.player_id]
            result = (e.score[team] > e.score[1 - team]) - (e.score[team] < e.score[1 - team])
            minutes = (e.left.get(sp.player_id, e.now_played)
                       - e.entered.get(sp.player_id, 0.0)) / 60
            players.append({
                "index": i, "team": team, "player_id": sp.player_id, "name": sp.player.name,
                "short_name": sp.player.short_name, "number": sp.number,
                "position": e.position[i], "slot": e.slot[i], "role": e.role[i].name,
                "active": bool(e.active[i]),
                "ovr": self._ovr(sp.player, e.position[i], e.role[i].key),
                "rating": match_rating(line, e.group[i], result, e.score[1 - team], minutes),
                "energy": round(float(e.stamina[i]) * 100),
                "condition": round(sp.player.condition),
                "yellow": int(e.yellows[i]), "red": line.red > 0,
                "goals": line.goals, "assists": line.assists, "shots": line.shots,
                "on_target": line.shots_on_target, "passes": line.passes,
                "pass_pct": (round(100 * line.passes_completed / line.passes)
                             if line.passes else None),
                "tackles": line.tackles, "interceptions": line.interceptions,
                "fouls": e.player_fouls.get(sp.player_id, 0), "saves": line.saves,
                "xg": round(e.player_xg.get(sp.player_id, 0.0), 2),
                "minutes": round(minutes),
                **({"roles": self.role_options(sp.player, i)}
                   if team == self.user_team and e.active[i] else {}),
            })
        bench = []
        for team in (0, 1):
            on_pitch = [i for i in e.team_indices(team)]
            entries = []
            for sp in e.bench[team]:
                entry: Entry = {
                    "player_id": sp.player_id, "name": sp.player.name,
                    "short_name": sp.player.short_name, "number": sp.number,
                    "position": sp.position, "ovr": round(sp.rating),
                    "condition": round(sp.player.condition), "age": sp.player.age,
                    "positions": [p for p, f in sorted(sp.player.positions.items(),
                                                       key=lambda kv: -kv[1]) if f >= 15],
                }
                if team == self.user_team:  # ability in each slot he could come on in
                    entry["fit"] = {str(e.players[i].player_id): self._ovr(
                        sp.player, e.position[i], e.role[i].key) for i in on_pitch}
                entries.append(entry)
            bench.append(entries)
        held = {e.slot[i] for i in e.team_indices(self.user_team)}
        vacant = [{"id": sl.id, "position": sl.position}
                  for sl in e.formation[self.user_team].slots if sl.id not in held]
        return {"players": players, "bench": bench, "vacant_slots": vacant}


def _shootout(e: MatchEngine) -> Entry | None:
    """The penalties taken so far, for the scoreboard, and whose turn it is."""
    so = e.shootout
    if so is None:
        return None
    taken = [k for k in so.kicks[:len(so.kicks) - (so.stage == "flight")]]
    return {"score": list(e.pens or (0, 0)), "winner": so.winner if so.stage == "over" else -1,
            "first": so.first,
            "kicks": [[k.team, k.outcome == "goal", e.players[k.taker].player.short_name]
                      for k in taken],
            "next": e.players[so.taker].player.short_name if so.stage in ("walk", "flight")
            else None}


def _placed(seen: list[Entry], told: list[Entry], team: int) -> list[Entry]:
    """``seen`` with ``team``'s players in the places that ``told`` gives them. Someone who's in
    one and not the other (he's just gone off, or come on) stays as he is."""
    places = {p["player_id"]: {k: p[k] for k in PLACE if k in p} for p in told
              if p["team"] == team}
    return [{**p, **places.get(p["player_id"], {})} if p["team"] == team else p for p in seen]


def _placed_status(seen: Entry, told: Entry, team: int) -> Entry:
    fits = {p["player_id"]: p["fit"] for p in told["bench"][team]}
    bench = [{**p, "fit": fits.get(p["player_id"], p["fit"])} for p in seen["bench"][team]]
    return {"players": _placed(seen["players"], told["players"], team),
            "bench": [bench if k == team else seen["bench"][k] for k in (0, 1)],
            "vacant_slots": told["vacant_slots"]}
