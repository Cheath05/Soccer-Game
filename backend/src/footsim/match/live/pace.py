"""How fast a watched match goes by (docs/plans/match-overhaul.md, V2).

At 1x a half takes about five minutes, nine times faster than life on average, and at nine times
life nobody looks as if he's running. So it goes by unevenly: near real time where there's
something to see, quickly between, and quicker still while the ball is dead.

``Pace`` is how fast it goes at each moment: match seconds a real second at 1x, in straight lines
between points. The session and the viewer (match-viewer/pace.ts) both find the moment on screen
by adding up the same lines, so they can't drift apart.

``PacePlanner`` draws the lines. It is told what the engine plays some seconds before the picture
gets there, so the match has already slowed down when an attack arrives, and even a shot out of
nowhere is seen from the pass before it. What's worth slowing down for depends on what's left of
the half's five minutes: in a busy half only the most dangerous attacks are, in a quiet one the
lesser ones too, and the settled play between goes by a little quicker or slower to fit.

The plan depends on the match alone, never on the clock on the wall, the viewer's speed or how
often anyone asks, and nothing here touches the engine. Numbers: ``pace`` in presentation.yaml.
"""

import math
from bisect import bisect_left, bisect_right

from footsim.defs.presentation import PlaybackPaceDef
from footsim.match.engine.pitch import LENGTH

STEP = 0.5  # match seconds between the points of a plan
TICKS = 5  # the engine's ticks in one
HALF = 2700.0


def _seconds(low: float, high: float, span: float) -> float:
    """Real seconds to cover ``span`` match seconds going evenly from one rate to another."""
    if abs(high - low) < 1e-6 * low:
        return span / low
    return span * math.log(high / low) / (high - low)


class Pace:
    """Match seconds a real second at 1x, as straight lines between (match time, rate) points.
    Before the first point and after the last it stays as it is there."""

    def __init__(self, points: list[tuple[float, float]] | None = None) -> None:
        self.times = [t for t, _ in points or []]
        self.rates = [r for _, r in points or []]

    def add(self, t: float, rate: float) -> None:
        """Go on to ``rate`` at ``t``. A point in the middle of a straight line is dropped."""
        times, rates = self.times, self.rates
        if len(times) >= 2 and t > times[-1] > times[-2]:
            slope = (rates[-1] - rates[-2]) / (times[-1] - times[-2])
            if abs(rates[-1] + slope * (t - times[-1]) - rate) < 1e-9:
                times[-1], rates[-1] = t, rate
                return
        times.append(t)
        rates.append(rate)

    def at(self, t: float) -> float:
        """The rate at match time ``t``."""
        times, rates = self.times, self.rates
        k = bisect_right(times, t)
        if k == 0:
            return rates[0]
        if k == len(times):
            return rates[-1]
        t0, t1 = times[k - 1], times[k]
        return rates[k - 1] + (rates[k] - rates[k - 1]) * (t - t0) / (t1 - t0)

    def after(self, t: float, seconds: float) -> float:
        """The match time on screen ``seconds`` real seconds after ``t``, at 1x."""
        times = self.times
        while seconds > 0:
            k = bisect_right(times, t)
            rate = self.at(t)
            if k == len(times):
                return t + rate * seconds
            end = times[k]
            left = _seconds(rate, self.rates[k], end - t)
            if seconds < left:
                slope = (self.rates[k] - rate) / (end - t)
                if abs(slope) < 1e-9:
                    return t + rate * seconds
                return t + rate * math.expm1(slope * seconds) / slope
            seconds -= left
            t = end
        return t

    def seconds(self, a: float, b: float) -> float:
        """Real seconds from match time ``a`` to ``b`` at 1x."""
        total = 0.0
        while a < b:
            k = bisect_right(self.times, a)
            end = min(b, self.times[k]) if k < len(self.times) else b
            total += _seconds(self.at(a), self.at(end), end - a)
            a = end
        return total

    def between(self, a: float, b: float) -> list[list[float]]:
        """The lines from ``a`` to ``b``, for the viewer."""
        inside = range(bisect_right(self.times, a), bisect_left(self.times, b))
        return [[round(a, 3), round(self.at(a), 3)],
                *([round(self.times[k], 3), round(self.rates[k], 3)] for k in inside),
                [round(b, 3), round(self.at(b), 3)]]

    def capped(self, a: float, b: float, most: float) -> "Pace":
        """The same from ``a`` to ``b``, but never quicker than ``most``."""
        result = Pace()
        points = [[a, self.at(a)], *([self.times[k], self.rates[k]] for k in range(
            bisect_right(self.times, a), bisect_left(self.times, b))), [b, self.at(b)]]
        for k, (t, rate) in enumerate(points):
            if k and (rate - most) * (points[k - 1][1] - most) < 0:  # it crosses over here
                t0, r0 = points[k - 1]
                result.add(t0 + (t - t0) * (most - r0) / (rate - r0), most)
            result.add(t, min(rate, most))
        return result


class PacePlanner:
    """Plans the pace of a match from what it's told of the play, half a second at a time.

    Each ``STEP`` has a rate it would like (``want``). The plan gets from one to the next no
    faster than the easing allows, and starts down early enough to have arrived in time: that's
    what the engine's lead (``rules.ahead``) is for. It's settled up to ``final``."""

    def __init__(self, rules: PlaybackPaceDef, real_seconds_per_half: float) -> None:
        self.rules = rules
        self.per_half = real_seconds_per_half
        self.pace = Pace()
        self.gentle = Pace()  # the same, but without the quick stretches (rules.gentle)
        swing = math.log(rules.quick / rules.action)
        self.down = swing / rules.ease_in  # match seconds a second, a match second
        self.up = swing / rules.ease_out
        self.lead = round(rules.ahead / STEP)
        # No quicker than it could slow down from for a shot nobody saw coming.
        self.most = min(rules.fastest, rules.close + rules.haste * self.down * rules.ahead)
        self.final = 0.0

    # --- what it's told -----------------------------------------------------------------------

    def start(self, t: float, regulation: float, shootout: bool = False) -> None:
        """A period kicks off at match time ``t``, with its share of real time. A shootout has as
        long as it takes."""
        r = self.rules
        self.shootout = shootout
        self.origin = t
        self.expected = regulation + r.added_time * regulation / HALF
        self.budget = self.per_half * regulation / HALF
        self.want: list[float] = []  # the rate each step would like
        self.points = 0  # how many of them are settled
        self.rate = r.action  # the plan's rate at the last of those
        self._draw(t)
        self.spent = 0.0  # real seconds that what's settled takes
        self.extra = 0.0  # ...and how many of them went on having something to see
        self.dead = 0  # steps with the ball dead
        self.ticks = 0
        self.setting = False  # a set piece worth seeing is being set up
        self.taken = t  # when the ball last came into play
        self.slow = False
        self.since = self.hot = 0  # the slow stretch's first step, and its last with any danger
        self.until = 0  # the first step after the last slow stretch
        self.rested = r.shortest_quick  # real seconds since the last slow stretch
        self.moments: list[tuple[float, float, float]] = []  # (from, to, rate)
        self._watch(t, t + r.kickoff, r.action)

    def due(self) -> bool:
        """Counts an engine tick. True when it's time to say how things stand (``look``)."""
        self.ticks += 1
        return self.ticks % TICKS == 0

    def look(self, reach: float, wide: float, left: int | None, dead: bool) -> None:
        """How things stand at the end of a step. ``reach``: how far up the pitch the side with
        the ball has it, in metres from its own goal line; ``wide``: how far from the middle.
        ``left``: how many outfield opponents the man on the ball still has in front of him
        (None: nobody's on it)."""
        r = self.rules
        n = len(self.want)
        a = self.origin + n * STEP
        quick, action, price = self._afford(n)
        danger = 0.0
        if not dead:
            danger = _over(r.danger, reach) * (1 - (1 - r.wide_share) * _over(r.wide, wide))
            if left is not None:
                danger = max(danger, r.breaks * _over(r.breaks_from, reach)
                             * (1 - _over(r.outnumbered, left)))
            if self.slow:  # a long spell round the box wears off unless it comes to something
                danger *= 1 - (1 - r.worn) * _over(r.patience, (n - self.since) * STEP)
        self.moments = [m for m in self.moments if m[1] > a + 1e-6]
        moment = min((rate for x, _, rate in self.moments if x < a + STEP - 1e-6), default=None)
        if (moment is not None or self.slow and danger >= price * r.keep
                or danger >= price and self.rested >= r.shortest_quick):
            self._begin(n, r.run_in)
        elif self.slow:
            lost = dead or reach < LENGTH / 2  # it's out, or back where it can't hurt
            if ((n - self.hot) * STEP >= r.linger[0 if lost else 1]
                    and (n - self.since) * STEP >= r.shortest_action):
                self.slow = False
                self.until = n
                self.rested = 0.0
        want = quick
        if self.slow:
            want = min(action, moment or action)
        else:
            if self.shootout:
                want = r.shootout
            elif dead:
                want = min(r.setup if self.setting else quick * r.dead, self.most)
            self.rested += STEP / want
        self.dead += dead
        self.want.append(want)
        if n >= self.lead:
            self._settle(quick)

    def happened(self, kind: str, t: float, data: dict[str, object]) -> None:
        """An event of the engine's log at ``t``."""
        r = self.rules
        if kind in ("shot", "save", "goal", "pen_kick", "pen_save", "pen_over"):
            if kind == "shot":  # and how it came about
                self._watch(max(t - r.build_up, self.taken), t, r.action, 0.0)
            self._watch(t - r.around[0], t + r.around[1], r.close)
            if kind == "goal":  # the picture has stood still on it: on to the kick-off
                self.moments = [(a, min(b, t + STEP), rate) for a, b, rate in self.moments]
        elif kind == "foul" and (data.get("penalty") or data.get("card") in
                                 ("red", "second_yellow")):
            self._watch(t - r.decision[0], t + r.decision[1], r.action)
        elif kind == "restart":
            self.setting = data.get("variant") in r.set_pieces
        elif kind == "restart_taken":
            self.taken = t
            if self.setting:
                self._watch(t - r.taking[0], t + r.taking[1], r.action)
                self.setting = False
        elif kind == "added_time":  # the whistle waits a little for a quiet moment
            minutes = float(str(data.get("minutes", 0)))
            self.expected = self.budget / self.per_half * HALF + 60 * minutes + 10

    def finish(self, t: float) -> None:
        """The period ended at ``t``, so all of the plan can be settled. It slows down for the
        whistle."""
        self._watch(t - self.rules.whistle, t, self.rules.action)
        while self.points < len(self.want):
            self._settle(self.rules.quick)
        if t > self.final + 1e-6:
            self._draw(t)

    def paused(self, seconds: float) -> None:
        """The picture stands still on a goal for so many real seconds: they count too."""
        self.spent += seconds

    # --- the plan -----------------------------------------------------------------------------

    def _watch(self, a: float, b: float, rate: float, run_in: float | None = None) -> None:
        """Something to see from match time ``a`` to ``b``. What's settled stays as it is."""
        self.moments.append((a, b, rate))
        first = max(self.points, math.floor((a - self.origin) / STEP + 1e-6))
        for n in range(first, len(self.want)):
            if self.origin + n * STEP < b - 1e-6:
                self._begin(n, self.rules.run_in if run_in is None else run_in)
                self.want[n] = min(self.want[n], rate)

    def _begin(self, n: int, run_in: float) -> None:
        """Something to see at step ``n``, and ``run_in`` match seconds before it. If the last of
        it was only just over, it stays slow between: a second at speed would only be a
        flicker."""
        if not self.slow:
            self.slow = True
            first = n - round(run_in / STEP)
            if first - self.until <= self.rules.gap / STEP:
                first = self.until
            else:
                self.since = max(first, self.points)
            for k in range(max(first, self.points), n):
                self.want[k] = min(self.want[k], self.rules.action)
        self.hot = max(self.hot, n)

    def _afford(self, n: int) -> tuple[float, float, float]:
        """What's left of the period's real time: rates for settled play and for the action, and
        how dangerous an attack has to be to slow down for it."""
        r = self.rules
        if self.shootout:
            return r.shootout, r.action, 1.0
        done = self.points * STEP
        left = max(60.0, self.expected - n * STEP)
        # Real seconds that a match second's things to see cost, on top of settled play: as much
        # as there's room for to begin with, then what this period has been like.
        room = self.budget / self.expected - self._even(r.dead_share) / r.quick
        cost = (self.extra + room * r.prior) / (done + r.prior)
        dead = (self.dead * STEP + r.dead_share * r.prior) / (n * STEP + r.prior)
        still = self.budget - self.spent - left * cost
        still -= sum(STEP / w for w in self.want[self.points:])
        flat = left * self._even(dead)
        strain = min(3.0, flat / max(still, 1.0) / r.quick)  # 1: right on budget
        quick = min(max(r.quick * strain, r.quick_range[0]), r.quick_range[1])
        action = min(max(r.action * strain ** 0.5, r.action_range[0]), r.action_range[1])
        price = min(max(r.price * strain ** r.thrift, r.price_range[0]), r.price_range[1])
        return quick, action, price

    def _even(self, dead: float) -> float:
        """Real seconds a match second takes at 1 with nothing to see, that share of it dead."""
        return 1 - dead + dead / self.rules.dead

    def _settle(self, quick: float) -> None:
        """Settle the plan's next point: as quick as it's wanted, as long as there's time to slow
        down for everything in sight."""
        k = self.points
        ahead = self.want[k:k + self.lead + 1]
        rate = min(self.rate + self.up * STEP,
                   *(w + self.down * i * STEP for i, w in enumerate(ahead)))
        rate = max(rate, self.rate - self.rules.haste * self.down * STEP, self.rules.close)
        real = _seconds(self.rate, rate, STEP)
        self.spent += real
        self.extra += real - STEP / quick * self._even(self.dead / len(self.want))
        self.points += 1
        self.rate = rate
        self._draw(self.origin + self.points * STEP)

    def _draw(self, t: float) -> None:
        """The plan is settled up to ``t``, where it goes at ``rate``."""
        self.final = t
        self.pace.add(t, self.rate)
        self.gentle.add(t, min(self.rate, self.rules.gentle))


def _over(span: tuple[float, float], x: float) -> float:
    """0 up to the start of ``span``, 1 from its end, and smoothly between."""
    x = min(1.0, max(0.0, (x - span[0]) / (span[1] - span[0])))
    return x * x * (3 - 2 * x)
