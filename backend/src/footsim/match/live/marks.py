"""How the man somebody plays is doing, thing by thing (data/config/match/own_man.yaml, `marks`).

Everybody's match rating (match/ratings.py) is a report on ninety minutes: it wants ten passes
before it counts any, so in short halves it would hardly move. His goes up and down with each thing
he does, and says what for. The shorter the halves, the fewer things there are to do, and the more
each counts. It's only told: nothing in the match reads it."""

import math

from footsim.match.engine.engine import MatchEngine
from footsim.match.engine.log import EngineEvent

START, LOWEST, HIGHEST = 6.0, 3.0, 10.0


class Marks:
    def __init__(self, engine: MatchEngine, me: int, minutes: float) -> None:
        self.engine, self.me = engine, me
        self.rules = engine.defs.own_man.marks
        self.scale: float = (45 / minutes) ** self.rules.grows
        self.sum = START
        self.said: tuple[int, str, float] | None = None  # the last: which one it is, what, how much
        self.read = 0
        self.fed: tuple[int, float] | None = None  # who has had it from him, and when
        self.shooter = -1  # who had the last shot

    @property
    def rating(self) -> float:
        return round(min(HIGHEST, max(LOWEST, self.sum)), 1)

    def note(self, until: float = math.inf) -> None:
        """Take in what has happened since, as far as it has been seen (match time ``until``)."""
        log = self.engine.log
        while self.read < len(log) and log[self.read].t <= until:
            self._mark(log[self.read])
            self.read += 1

    def _says(self, text: str, points: float, whole: bool = False) -> None:
        points = points if whole else points * self.scale
        self.sum += points
        if abs(points) >= self.rules.said:
            self.said = (self.read, text, round(points, 1))

    def _mark(self, e: EngineEvent) -> None:
        r, d, his = self.rules, e.data, e.player == self.me
        match e.kind:
            case "pass_result":
                if d["result"] == "complete":
                    if his:
                        self.fed = (d["by"], e.t)
                        self._says("Good pass", r.pass_)
                elif his:
                    self._says("Lost it", -r.lost)
                elif d["result"] == "intercepted" and d["by"] == self.me:
                    self._says("Interception", r.interception)
            case "duel":
                if d["outcome"] == "won":
                    if his:
                        self._says("Tackle won", r.tackle)
                    elif d["carrier"] == self.me:
                        self._says("Tackled", -r.lost)
                elif d["outcome"] == "beaten":
                    if his:
                        self._says("Beaten", -r.missed)
                    elif d["carrier"] == self.me and d.get("kind") != "tackle":
                        self._says("Past him", r.take_on)  # he ran at him, and not only kept it
            case "lunge" if his and d["away"] < r.near:
                self._says("Missed him", -r.missed)
            case "shot":
                self.shooter = -1 if e.player is None else e.player
                fed, self.fed = self.fed, None
                if fed is not None and fed[0] == e.player and e.t - fed[1] < r.led_to:
                    self._says("Chance made", r.chance)
            case "save" if self.shooter == self.me:
                self._says("On target", r.on_target)
                self.shooter = -1
            case "goal":
                if his and not d["own_goal"]:
                    self._says("Goal", r.goal, whole=True)
                elif d["assist"] == self.me:
                    self._says("Assist", r.assist, whole=True)
                elif his:
                    self._says("Own goal", -r.goal, whole=True)
            case "block" if his:
                self._says("Block", r.block)
            case "clearance" if his:
                self._says("Clearance", r.clearance)
            case "offside" if his:
                self._says("Offside", -r.missed)
            case "foul" if his:
                card = {"yellow": r.yellow, "second_yellow": r.red, "red": r.red}.get(d["card"])
                if card is None:
                    self._says("Foul", -r.foul)
                else:
                    self._says("Booked" if d["card"] == "yellow" else "Sent off", -card, whole=True)
            case _:
                pass
